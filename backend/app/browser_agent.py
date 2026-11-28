import os
import re
import json
import uuid
import time
import base64
import asyncio
from pathlib import Path
import aiohttp
from dotenv import load_dotenv
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import httpx
from playwright.async_api import async_playwright

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

router = APIRouter(prefix="/api/agent", tags=["Autonomous Browser"])

GEMINI_API_KEY =os.getenv("GEMINI_API_KEY","").strip()
CONFIGURED_MODEL = os.getenv("GEMINI_MODEL", "").strip()

SENSITIVE_KEYWORDS = {
    "buy", "pay", "checkout", "purchase", "order", "delete", "remove", "submit", "password", "sign in", "login", "transfer"
    
}
HITL_SESSIONS: dict[str, dict] = {}
_CACHED_WORKING_MODEL: str | None = None
class HitApproval(BaseModel):
    session_id: str
    approved: bool
async def _model_works(session: aiohttp.ClientSession, name: str) -> bool:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent"
    body = {
        "contents": [{"parts": [{"text": "hi"}]}],
        "generationConfig": {"maxOutputTokens": 5},
        
    }  
    try:
        async with session.post(
            url,
            params={"key": GEMINI_API_KEY},
            json=body,
            timeout=aiohttp.ClientTimeout(total=15),
            
        )  as r:
            if r.status != 200:
                print("MODEL TEST:", name, r.status, (await r.text())[:300])
            return r.status == 200
    except Exception as e:
        print("MODEL TEST EXC:", name, e )
        return False    
async def resolve_working_model(session: aiohttp.ClientSession) -> str:
    global _CACHED_WORKING_MODEL
    if _CACHED_WORKING_MODEL:
        return _CACHED_WORKING_MODEL
    
    candidates = []
    if CONFIGURED_MODEL:
        candidates.append(CONFIGURED_MODEL)
        
    try:
        list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}&pageSize=200"
        async with session.get(list_url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 200:
                data = await resp.json()
                bad = ("lite", "tts", "image", "embedding", "live", "audio", "exp", "thinking")
                flash= []
                for m in data.get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    methods = m.get("supportGenerationMethods", [])
                    if "generateContent" in methods and "flash" in name and not any(b in name for b in bad):
                        flash.append(name)
                candidates += sorted(flash, reverse=True)
            else:
                print("MODEL LIST FAILED:", resp.status, (await resp.text())[:300])
    except Exception as e:
        print("Model list fetch failed:", e)
        
    candidates += ["gemini-3.5-flash", "gemini-flash-latest"]
    
    seen = set()
    for name in candidates:
        if name in seen:
            continue
        seen.add(name)
        if await _model_works(session, name):
           _CACHED_WORKING_MODEL = name
           print("Using Gemini model:", name)
           return name
        print("Model failed, skipping:", name)
    raise RuntimeError("Koi bhi Gemini model kaam nahi kar raha. Api key check karo.") 

_MODEL_LIST: list[str] = []
_BAD_UNTIL: dict[str, float] = {}
async def _load_models(session) -> list[str]:
    global _MODEL_LIST
    if _MODEL_LIST:
        return _MODEL_LIST
    names = []
    if CONFIGURED_MODEL:
        names.append(CONFIGURED_MODEL)
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}&pageSize=200"
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 200:
                data = await resp.json()
                bad = ("tts", "image", "embedding", "live", "audio", "exp", "thinking")
                flash = []
                for m in data.get("models", []):
                    n = m.get("name", "").replace("models/", "")
                    if "generateContent" in m.get("supportedGenerationMethods", []) \
                        and "flash" in n and not any(b in n for b in bad):
                            flash.append(n)
                            
                flash.sort(key=lambda n: ("lite" in n, n), reverse=False)
                names += sorted([n for n in flash if "lite" not in n], reverse=True)
                names += [n for n in flash if "lite" in n]
    except Exception as e:
        print("Model list fetch failed:", e)
    names += ["gemini- flash-latest"]
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n); out.append(n)
    _MODEL_LIST = out
    return out     
async def gemini_generate(session, body: dict) -> tuple[int, str, str]:
    """MODELS ek ke baad ek try karta hai. Returns (status, text, model_used)."""
    import time
    models = await _load_models(session)
    last = (503, "Koi model kaam nahi kar raha", "")
    for name in models:
        if _BAD_UNTIL.get(name, 0) > time.time():
            continue
        for attempt in range(2):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent"
            try:
                async with session.post(url, params={"key": GEMINI_API_KEY}, json=body,
                                        timeout=aiohttp.ClientTimeout(total=60)) as r:
                    text = await r.text()
                    if r.status == 200:
                        return 200, text, name
                    last = (r.status, text, name)
                    if r.status in (503, 500):
                        await asyncio.sleep(2)
                        continue
                    break
            except Exception as e:
                last = (0, str(e), name)
                break
        _BAD_UNTIL[name] = time.time() + 300
        print("Model skipped:", name, last[0])            
                                           
                           
                        

SOM_GRAPH_PRUNER_JS = r"""
() => {
  document.querySelectorAll('.nex-som-badge, .nex-som-box').forEach(el => el.remove());
  const totalDomCount= document.querySelectorAll('*').length;
  const selectors = 'a[href], button, input:not([type="hidden"]), textarea, select, [role="button"], [role="link"], [onclick]';
  const rawElements = Array.from(document.querySelectorAll(selectors));
  const nodes = [];
  let idx = 1;
  
  for (const el of rawElements) {
      const rect = el.getBoundingClientRect();
      const style = window.getComputedStyle(el);
      if (
        rect.width < 10 || rect.height < 10 ||
        rect.bottom < 0 || rect.top > window.innerHeight ||
        rect.right < 0 || rect.left > window.innerWidth ||
        style.visibility === 'hidden' || style.display === 'none' || parseFloat(style.opacity) < 0.1
      ) continue;
      el.setAttribute('data-nex-id', String(idx));
      
      const box = document.createElement('div');
      box.className = 'nex-som-box';
      Object.assign(box.style, {
          position: 'fixed',
          left: `${rect.left}px`,
          top:  `${rect.top}px`,
        width:  `${rect.width}px`,
        height: `${rect.height}px`,
        border: '1.5px solid rgba(16, 185, 129, 0.8)',
        borderRadius: '4px',
        zIndex: 2147483646,
        pointerEvents: 'none'
      });
      document.body.appendChild(box);
      
      const badge = document.createElement('div');
      badge.className = 'nex-som-badge';
      badge.textContent = String(idx);
      Object.assign(badge.style, {
        position: 'fixed',
        left: `${Math.max(0, rect.left)}px`,
        top: `${Math.max(0, rect.top - 14)}px`,
        background: '#10b981',
        color: '#030712',
        fontFamily: 'monospace',
        fontSize: '10px',
        fontWeight: '800',
        padding: '0px 4px',
        borderRadius: '3px' ,
        boxShadow:'0 2px 6px rgba(0,0,0,0.6)',
        zIndex: 2147483647,
        pointerEvents: 'none'
         
      });
      document.body.appendChild(badge);
      
      const label = (
        el.innerText ||
        el.value ||
        el.getAttribute('placeholder') ||
        el.getAttribute('aria-label') ||
        el.getAttribute('title') ||
        ''
      ).replace(/\s+/g, ' ').trim().slice(0, 90);
      nodes.push({
          id:idx,
          tag: el.tagName.toLowerCase(),
          type: el.getAttribute('type') || '',
          text: label,
          href: (el.getAttribute('href') || '').slice(0, 100)
          
      });
      
      idx++;
      if (idx > 65) break;
    }
  const visibleText = document.body.innerText.replace(/\s+/g, ' ').trim().slice(0, 2200);
  return { totalDomCount, nodes, visibleText }; 
}                            
"""                    

def _extract_json(raw_text:str) -> dict:
    cleaned  = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise
async def plan_next_step(
    session: aiohttp.ClientSession,
    goal: str,
    url: str,
    title:str,
    dom_nodes: list,
    visible_text: str,
    history: list,
    screenshot_b64: str,
) -> tuple[dict, str, float]:
    global _CACHED_WORKING_MODEL
    model = _CACHED_WORKING_MODEL or CONFIGURED_MODEL or "gemini-flash-latest"
    
    prompt = f"""You are NexSearch Autonomous Browser Engine. Execute the user's goal using the Set-of-Mark screenshot and pruned interactive DOM graph.   
USER GOAL: {goal}
CURRENT URL: {url}
PAGE TITLE: {title}
RECENT STEPS & ERRORS:
{json.dumps(history[-5:], indent=2)}

VISIBLE PAGE EXCERT:
{visible_text[:1200]}

PRUNED INTERACTIVE DPM NODES (IDs match green tags on screenshot):
{json.dumps(dom_nodes, indent=2)}
Return ONLY ONE valid JSON object:
- Click element: {{"action": "click", "id": <int>, "thought": "<why>", "label": "<element name>"}}
- Type into input: {{"action": "type", "id" <int>, "text": "<query>", "press_enter":true, "thought": "<why>", "label": "<input name>"}}
- Scroll page: {{"action": "scroll", "direction": "down", "thought" : "<why>"}}
- If a type action fails twice, use the goto action with a direct search URL for the site instead of retrying type.
- Navigate URL: {{"action": "goto", "url": "<https://...>", "thought": "<why>"}}
- Goal achieved: {{"action": "done", "answer": "<well-structured final answer with concrete facts/data from page>", "thought": "Task complete"}}
"""

    payload= {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": screenshot_b64}}
                
            ]
        }],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 900}
        
        
    }        
    
    t0 = time.perf_counter()
    fallback_pool = list(dict.fromkeys([model] + await _load_models(session)))
    last_err = ""
    for _round in range(3):
        for candidate in fallback_pool:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{candidate}:generateContent?key={GEMINI_API_KEY}"
            try:
                async with session.post(endpoint, json=payload, timeout=aiohttp.ClientTimeout(total=90)) as resp:
                    if resp.status == 200:
                         _CACHED_WORKING_MODEL = candidate
                         data = await resp.json()
                         raw = data["candidates"][0]["content"]["parts"][0]["text"]
                         latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                         return _extract_json(raw), candidate, latency_ms
                    
                    last_err = f"{resp.status}: {(await resp.text())[:180]}"
                    if resp.status in (404, 429, 500, 503):
                         if resp.status in (429, 500, 503):
                             await asyncio.sleep(1.5)
                         continue
                    break
            except (asyncio.TimeoutError, aiohttp.ClientError) as e:
                last_err = f"{type(e).__name__} on {candidate}"
                continue    
        await asyncio.sleep(3)       
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "action": "done",
        "answer": f"VLM Planner Error ({last_err}). Check API key or network.",
        "thought": "API failure"
        
    }, model, latency_ms
            
async def run_autonomous_browser_stream(goal: str, start_url: str = "", max_steps: int = 12):
    def sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data)}\n\n"
    session_id = str(uuid.uuid4())[:8]
    target_url = start_url.strip() if start_url.strip() else "https://html.bing.com/html/"
    if not target_url.startswith(("http://", "https://")):
        target_url = "https://" + target_url
        
    yield sse("init", {
        "session_id": session_id,
        "goal": goal,
        "start_url": target_url,
        "message": "Booting stealth Chromium + Set-of-Mark DOM Pruner..."
        
    })  
    
    history = []
    
    async with aiohttp.ClientSession() as http_session:
        async with async_playwright() as p:
            browser = await p .chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
                
            )
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                    
                )
            )
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                
            ) 
            page = await context.new_page()
            page.set_default_timeout(60000)
            page.set_default_navigation_timeout(60000)
            
            try:
                await page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
                await asyncio.sleep(1.0)
                
                for step in range(1, max_steps + 1):
                    t_dom = time.perf_counter()
                    pruned = await page.evaluate(SOM_GRAPH_PRUNER_JS)
                    dom_ms = round((time.perf_counter() - t_dom) * 1000, 1)
                    
                    dom_nodes = pruned["nodes"]
                    total_dom = pruned["totalDomCount"]
                    visible_text = pruned["visibleText"]
                    
                    shot_bytes = await page.screenshot(type="jpeg", quality=68)
                    shot_64 = base64.b64encode(shot_bytes).decode("utf-8")
                    compression_pct = round((1 - (len(dom_nodes) / max(total_dom, 1))) * 100, 1)
                    
                    yield sse("frame", {
                        "step": step,
                        "url": page.url,
                        "title": await page.title(),
                        "total_dom": total_dom,
                        "pruned_nodes": len(dom_nodes),
                        "compression_pct": compression_pct,
                        "dom_ms": dom_ms,
                        "image": f"data:image/jpeg;base64,{shot_64}"
                        
                    })             
                    decision, active_model, vlm_ms = await plan_next_step(
                        http_session, goal, page.url, await page.title(),
                        dom_nodes, visible_text, history, shot_64  
                        
                    )      
                    
                    action = decision.get("action", "done")
                    thought = decision.get("thought", "")
                    target_id = decision.get("id")
                    target_node = next((n for n in dom_nodes if n.get("id") == target_id), {})
                    node_label = decision.get("label") or target_node.get("text") or f"Node #{target_id}"
                    
                    combined_intent = f"{node_label} {thought} {target_node.get('href', '')}".lower()
                    if action in ("click", "type") and any(k in combined_intent for k in SENSITIVE_KEYWORDS):
                        gate_event = asyncio.Event()
                        HITL_SESSIONS[session_id] = {"event": gate_event, "approved": False}
                        
                        yield sse("hitl_pause", {
                            "session_id": session_id,
                            "step": step,
                            "action": action,
                            "node_id": node_label,
                            "thought": thought,
                            "message": f"Sensitive action detected on [{target_id}] '{node_label}'. Awaiting approval."
                            
                        })   
                        try: 
                            await asyncio.wait_for(gate_event.wait(), timeout=120)
                        except asyncio.TimeoutError:
                            HITL_SESSIONS.pop(session_id, None)
                            yield sse("error", {"message": "HITL approval timed out (120s). Aborted."})
                            break
                        approved = HITL_SESSIONS.pop(session_id, {}).get("approved", False)
                        if not approved:
                            yield sse("done", {"answer": f"Execution safely aborted before '{node_label}'."})
                            break
                    yield sse("step", {
                        "step": step,
                        "action": action,
                        "node_id": target_id,
                        "label": node_label,
                        "text": decision.get("text", ""),
                        "thought": thought,
                        "model": active_model,
                        "vlm_ms": vlm_ms
                        
                    })       
                    
                    if action == "done":
                        yield sse("done", {"answer": decision.get("answer", "Task completed.")})
                        break
                    try: 
                        if action == "click":
                            await page.locator(f'[data-nex-id="{target_id}"]').first.click(timeout=5000)
                        elif action == "type":
                            text = decision.get("text", "")
                            
                            loc = page.locator(f'[dta-nex-id="{target_id}"]').first
                            try:
                                await loc.click(timeout=5000)
                                await loc.fill(text, time=8000)
                            except Exception:
                                await loc.click(timeout=5000, force=True)
                                await page.keyboard.press("Control+A")
                                await page.keyboard.type(text, delay=40)
                            if decision.get("press_enter", True):
                                await page.keyboard.press("Enter")
                                try:
                                    await page.wait_for_load_state("domcontentloaded", timeout=20000)
                                except Exception:
                                    pass
                                await page.wait_for_timeout(2000)    
                                
                        elif action == "scroll":
                            delta = 650 if decision.get("direction", "down") == "down" else -650
                            await page.mouse.wheel(0, delta)
                            
                        elif action == "goto":
                            await page.goto(decision.get("url", target_url), wait_until="domcontentloaded", timeout=15000)
                            
                        history.append({"step": step, "action": action, "id": target_id, "status": "ok"})
                        await asyncio.sleep(1.5)
                        
                    except Exception as act_err:
                        history.append({
                            "step": step,
                            "action": action,
                            "id": target_id,
                            "status": "failed",
                            "error": str(act_err)[:140]
                            
                        })
                        await asyncio.sleep(0.5)
                else:
                    yield sse("done", {"answer": "Reached max autonomous steps ({max_steps}). Inspect frames for results."})
            except Exception as fatal_err:
                import traceback
                traceback.print_exc()
                yield sse("error", {"message": f"Browser Engine Error: {type(fatal_err).__name__}: {fatal_err}"}) 
            finally:
                HITL_SESSIONS.pop(session_id, None)
                await browser.close()
                
@router.get("/stream")
async def agent_stream(q: str, url: str = ""):
    return StreamingResponse(
        run_autonomous_browser_stream(goal=q, start_url=url),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        
    )
    
@router.post("/approve")
async def agent_approve(payload: HitApproval):
    gate = HITL_SESSIONS.get(payload.session_id)
    if not gate:
        return {"ok": False}
    gate["approved"] = payload.approved
    gate["event"].set()
    return {"ok" :True}    
                                               