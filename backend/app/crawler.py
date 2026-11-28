import asyncio
from collections import deque
import re
import time
from urllib.parse import urldefrag,urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup

from app.database import get_db_states, init_db, save_page_and_links

SKIP_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg",".png", ".gif",".svg", ".webp",
    ".mp4",".mp3",".zip",".tar",".gz",".css", ".js",".ico",
    
    
)
HEADERS = {
    "User-Agent" : "NexSearchBot/1.0 (ar07082012@gmail.com)"
    
}
def normalize_url(raw_url: str, base_url: str) -> str | None:
    joined = urljoin(base_url, raw_url)
    clean_url, _ = urldefrag(joined)
    parsed = urlparse(clean_url)
    
    if parsed.scheme not in("http", "https"):
        return None
    
    path = parsed.path or "/"
    if path.lower().endswith(SKIP_EXTENSIONS):
        return None
    
    normalized = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"
    return normalized.rstrip("/") if path != "/" else normalized

def is_valid_domain_url(url:str, allowed_domains:set[str]) -> bool:
    parsed =urlparse(url)
    if parsed.netloc not in allowed_domains:
        return False
    if parsed.netloc.endswith("wikipedia.org"):
        if not parsed.path.startswith("/wiki/"):
            return False
        
    return True

def parse_html(html: str,page_url:str, allowed_domains:set[str]) -> tuple[str, str, set[str]]:
    soup = BeautifulSoup(html, "html.parser")
    
    title_tag = soup.find("title")
    title = title_tag.get_text("", strip=True) if title_tag else page-url 
    title = title.replace(" -Wikipedia", "").strip()
    
    container = (
        soup.find("div", id="mw-content-text")
        or soup.find("main")
        or soup.find("article")
        or soup.body
    ) 
    
    if not container:
        return title,"", set()
    
    for tag in container.find_all(
        ["script", "style", "nonscript", "nav", "footer", "header", "aside", "sup", "table"]
    ):
        tag.decompose()
        
    outgoing_links: set[str] = set()
    for a_tag in container.find_all("a", href=True):
        norm = normalize_url(a_tag["href"], page_url)
        if norm and is_valid_domain_url(norm, allowed_domains):
            outgoing_links.add(norm)
            
    raw_text = container.get_text("", strip=True)
    clean_text= re.sub(r"\s+", " ", raw_text).strip()
    
    return title, clean_text, outgoing_links

class AsyncWebCrawler:
    def __init__(
        self,
        seed_urls: list[str],
        max_pages: int = 100,
        concurrency:int = 10,
        delay: float = 0.15,
        
    )   -> None:
        self.seed_urls  =seed_urls
        self.max_pages = max_pages
        self.semaphore = asyncio.Semaphore(concurrency)
        self.delay = delay
        self.allowed_domains = {urlparse(u).netloc.lower() for u in seed_urls}
        
    async def fetch(self, session: aiohttp.ClientSession, url: str) -> tuple[str, str |None]:
        async with self.semaphore:
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    content_type = resp.headers.get("Content-Type" ,"")
                    if resp.status != 200 or "text/html" not in content_type:
                        return url,None
                    html = await resp.text(errors="ignore")
                    await asyncio.sleep(self.delay)
                    return url, html
            except Exception as e:
                print(f"Error {url}: {e}")
                return url, None
    async def run(self) -> None:
            init_db()
            frontier: deque[str] = deque()
            seen: set[str] = set()
            for seed in self.seed_urls:
                norm = normalize_url(seed, seed)
                if norm and norm not in seen:
                    frontier.append(norm)
                    seen.add(norm)
            crawled_count = 0
            start_time = time.perf_counter()
            
            connector = aiohttp.TCPConnector(limit=20)
            async with aiohttp.ClientSession(headers=HEADERS, connector=connector) as session:
                while frontier and crawled_count < self.max_pages:
                    remaining = self.max_pages - crawled_count
                    batch_size = min(15, len(frontier), remaining)
                    batch = [frontier.popleft() for _ in range(batch_size)]
                    
                    results = await asyncio.gather(*(self.fetch(session, url) for url in batch))
                    
                    for url, html in results:
                        if not html:
                            print(f"No HTML: {url}")
                            continue
                        title, content, links = parse_html(html, url, self.allowed_domains)
                        if len(content.split()) < 40:
                            print(f"Too short ({len(content.split())} words): {url}")
                            continue
                        
                        save_page_and_links(url, title, content, links)
                        crawled_count += 1
                        
                        for link in links:
                            if link not in seen and len(seen) < self.max_pages * 5:
                                seen.add(link)
                                frontier.append(link)
                    elapsed = time.perf_counter() - start_time
                    rate = crawled_count / elapsed if elapsed > 0 else 0
                    print(
                        f" Crawled: {crawled_count}/ {self.max_pages} pages | "
                        f" Queue: {len(frontier)} | Speed: {rate:.1f} pages/sec"
                        
                    )      
            total_pages, total_links = get_db_states()
            elapsed = time.perf_counter() - start_time
            print(
                f"\nDone in{elapsed:.2f}s -> Total DB Pages: {total_pages} | "
                f"Total Graph Edges (Links): {total_links}"
            )            
if __name__ == "__main__":
    SEEDS = [
        "https://en.wikipedia.org/wiki/Python_(programming_language)",
        "https://en.wikipedia.org/wiki/Machine_learning",
        "https://en.wikipedia.org/wiki/PageRank",
        "https://en.wikipedia.org/wiki/FastAPI",
        "https://en.wikipedia.org/wiki/React_(software)",
    ]                                                    
    crawler = AsyncWebCrawler(seed_urls=SEEDS, max_pages=100, concurrency=10)
    asyncio.run(crawler.run())
           