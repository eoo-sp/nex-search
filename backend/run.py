import sys
import asyncio
import uvicorn

if sys.platform == "win32":
    policy = asyncio.WindowsProactorEventLoopPolicy()
    asyncio.set_event_loop_policy(policy)
    
    if __name__ == "__main__":
        uvicorn.run("app.main:app", host="127.0.0.1" , port=8000)
        