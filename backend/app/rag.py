import asyncio
from collections.abc import AsyncGenerator
import json
import os

import aiohttp
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()


def build_rag_prompt(query: str, sources: list[dict]) -> str:
    context_blocks = []
    for idx, src in enumerate(sources, start=1):
        excerpt = src["content"][:1400]
        context_blocks.append(f"[{idx}] Title: { src['title']} \nURL : {src['url']} \nContent: {excerpt}")
        
    context_text = "\n\n".join(context_blocks)
    return(
        "You are NexSearch ai, a precision web search answer engine.\n"
        "Rules:\n"
        "1. Answer ONLY using the provided web sources below.\n"
        "2. Cite facts inline using [1], [2], etc. matching the source numbers.\n"
        "3. If the sources do not contain enough information, clearly say that the indexed pages do not cover this topic.\n"
        "4. Keep the answer concise, structured, and easy to scan (3-5 crisp sentences or short bullets).\n\n"
        f"User Query:{query}\n\n"
        f"Web Sources:\n{context_text}\n\n"
        "Answer:"
        
    )    
async def _fallback_extractive_stream(query: str, sources: list[dict]) -> AsyncGenerator[str, None]:
    lines = [
        f"Based on the top indexed web pages for **\"{query}\"**:\n\n"
    ]    
    for idx, src in enumerate(sources[:3], start=1):
        lines.append(f" - **{src['title']}** [{idx}]: {src['snippet']}\n")
    lines.append("\n*(Live LLM synthesis active karne ke liye `backend/.env` mein `GEMINI_API_KEY` add karein.)*")
    full_text = "".join(lines)
        
    for word in full_text.split(" "):
            yield word + " "
            await asyncio.sleep(0.015)
            
def get_api_key():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    print("KEY LOADED:", bool(key))
    return key
               
async def stream_ai_answer(query: str, sources: list[dict]) -> AsyncGenerator[str, None]:
    api_key = get_api_key()
    if not api_key:
        async for chunk in _fallback_extractive_stream(query, sources):
            yield chunk
            
                
        return
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:streamGenerateContent?alt=sse&key={api_key}"
        
    )
    payload = {
        "contents": [{"parts": [{"text": build_rag_prompt(query, sources)}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 450},
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=90, sock_read=60),
                
            ) as resp:
                if resp.status != 200:
                    err = await resp.text()
                    print("GEMINI ERROR:", resp.status, err[:300])
                    async for chunk in _fallback_extractive_stream(query, sources):
                        yield chunk
                    return
                async for raw_line in resp.content:
                    line = raw_line.decode("utf-8", errors="ignore"). strip()
                    if not line.startwith("data"):
                        continue
                    data_str = line[5:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    try:
                        parsed = json.loads(data_str)
                        parts = parsed["candidates"][0]["content"]["parts"]
                        for part in parts:
                            text = part.get("text")
                            if text:
                               yield text
                            
                    except (KeyError, IndexError, json.JSONDecodeError):
                        continue
                    
    except Exception as e:
        print("GEMINI EXCEPTION:", repr(e))
        async for chunk in _fallback_extractive_stream(query, sources):
            yield chunk                        