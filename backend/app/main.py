from contextlib import asynccontextmanager
import json
import sqlite3
from urllib.parse import urlparse

import aiohttp
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.auth import(
    create_access_token,
    get_current_user,
    get_optional_user,
    hash_password,
    init_user_tables,
    verify_password,
)
from app.crawler import HEADERS, normalize_url, parse_html
from app.database import get_connection, init_db, save_page_and_links

from app.hybrid import HybridSearchEngine
from app.pagerank import compute_pagerank
from app.rag import stream_ai_answer

engine = HybridSearchEngine()

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    init_user_tables()
    engine.initialize()
    yield
    
app = FastAPI(title="NexSearch AI Web Search Engine", version="1.0.0", lifespan=lifespan)
from app.browser_agent import router as agent_router
app.include_router(agent_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)
class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    
class LoginRequest(BaseModel):
    email: str
    password: str
    
class IndexURLRequest(BaseModel):
    url: str
    title: str | None = None
    
class BookmarkRequest(BaseModel):
    url: str
    title: str
          
def _log_history(user: dict | None, query: str, result_count: int, latency_ms: float) -> None:
    if not user:
        return
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO search_history (user_id, query, result_count, latency_ms) VALUES (?, ?, ?, ?)",
            (user["id"], query, result_count, latency_ms),
        ) 
@app.get("/api/stats")
def get_stats() -> dict:
    with get_connection() as conn:
        pages_count = conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        links_count = conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]                       
        users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        
    return {
        "status": "online",
        "indexed_pages": pages_count,
        "graph_edges": links_count,
        "unique_bm25_terms" : len(engine.bm25.inverted_index),
        "vector_docs":int(len(engine.vector.doc_ids)),
        "registered_users": users_count,
    }    
@app.post("/api/auth/signup")
def signup(req: SignupRequest) -> dict:
    try:
         email = req.email.strip().lower()
       
         if len(req.password) <6:
            raise HTTPException(status_code=400, detail="Password kam se kam 6 characters ka hona chaiye")
         pw_hash = hash_password(req.password)
         try:
             with get_connection() as conn:
                  cursor = conn.execute(
                      "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                       (req.name.strip(), email, pw_hash),
                  )   
                  user_id = cursor.lastrowid
         except sqlite3.IntegrityError:
              raise HTTPException(status_code=409, detail="Ye email pehle se registered hai")
         token = create_access_token(user_id, email, req.name.strip())
         return {
           "access_token": token,
           "user": {"id": user_id, "name": req.name.strip(), "email": email},
         }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")   
@app.post("/api/auth/login")
def login(req: LoginRequest) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (req.email,)
            
        ).fetchone()
    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token({"sub": str(row["id"])})
    return {"token": token, "user": {"id": row["id"], "name": row["name"], "email": row["email"]}}               
    
@app.get("/api/search/stream")
async def search_stream(
    q: str = Query(..., min_length=1),
    top_k: int = Query(5, ge=1, le=10),
    user: dict | None = Depends(get_optional_user),
    
):
    query = q.strip()
    search_data = engine.search(query, top_k=top_k)
    _log_history(user, query, len(search_data["results"]), search_data["latency_ms"])
    
    sources_for_rag = []
    for item in search_data["results"]:
        full_doc = engine.docs_by_id.get(item["id"], {})
        sources_for_rag.append({**item, "content": full_doc.get("content", item["snippet"])})
    async def event_generator():
        yield f"event: sources\ndata: {json.dumps(search_data)}\n\n"
        
        async for token in stream_ai_answer(query, sources_for_rag):
            yield f"event: token\ndata: {json.dumps({'text': token})}\n\n"
            
        yield "event: done\ndata: {}\n\n"
        
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.post("/api/index-url")
async def index_new_url(req: IndexURLRequest) -> dict:
    norm = normalize_url(req.url.strip(), req.url.strip())
    if not norm:
        raise HTTPException(status_code=400, detail="Valid http/https URL enter karo") 
    domain = urlparse(norm).netloc.lower()
    try:
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            async with session.get(norm, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                if resp.status != 200:
                    raise HTTPException(status_code=400, detail=f"URL fetch failed (HTTP {resp.status})")
                html = await resp.text(errors="ignore") 
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"URL fetch error: {type(e).__name__}: {e!r}")
    title, content, links = parse_html(html, norm, {domain})
    if len(content.split()) < 30:
        raise HTTPException(status_code=400, detail="Is page par enough readable text nahi mil mila")
    save_page_and_links(norm, title, content, links)
    compute_pagerank()
    engine.initialize(rebuild_vectors=True)
    
    return{
        "message": "Website successfully crawled and indexed!",
        "title": title,
        "url": norm,
        "word_count": len(content.split()),
        "outgoing_links": len(links),
    }
@app.get("/api/history")
def get_history(user: dict = Depends(get_current_user)) -> list[dict]:
    try:
        with get_connection() as conn:
            rows = conn.execute(
              """
              SELECT id, query, result_count, latency_ms, created_at
              FROM search_history
              WHERE user_id = ?
              ORDER BY created_at DESC
              LIMIT 25
              """,
            (user["id"],),            
            
        ).fetchall()
        return [dict(r) for r in rows]
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc() 
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")

@app.get("/api/bookmarks")
def get_bookmarks(user: dict = Depends(get_current_user)) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, url, title, created_at FROM bookmarks WHERE user_id = ? ORDER BY created_at DESC",
            (user["id"],),
            
        ).fetchall()
    return [dict(r) for r in rows]

@app.post("/api/bookmarks")
def add_bookmark(req: BookmarkRequest, user: dict = Depends(get_current_user)) -> dict:
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO bookmarks (user_id, url, title) VALUES (?, ?, ?)",
            (user["id"], req.url, req.title),
            
        )        
    return {"message": "Bookmarked!"}
@app.delete("/api/bookmarks/{bookmark-id}")
def delete_bookmark(bookmark_id: int, user: dict = Depends(get_current_user)) -> dict:
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM bookmarks WHERE id = ? AND user_id = ?",
            (bookmark_id, user["id"]),
        )
    return {"message": "Bookmark removed"}    
                      
            
        
    