from collections import Counter, defaultdict
import math
import re
import time
from app.database import get_connection

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    
    "in", "on", "at", "to", "for", "of", "with", "by", "from", "as",
    "and", "or", "not", "this", "that", "it", "its", "into", "about",
    "how", "what", "why", "when", "where", "which", "who", "does", "do"
}
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

def tokenize(text: str) -> list[str]:
    return[t for t in TOKEN_PATTERN.findall(text.lower()) if len(t) > 1 and t not in STOPWORDS]
def extract_snippet(content: str, query_terms: list[str], window: int = 220 ) -> str:
    lower_content = content.lower()
    best_pos = 0
    for term in query_terms:
        pos = lower_content.find(term)
        if pos!= -1:
            best_pos= max(0, pos - 60)
            break
    snippet = content[best_pos : best_pos + window].strip()
    if best_pos > 0:
        snippet = "..." + snippet
    if best_pos + window < len(content):
        snippet = snippet + "..."
        
    return snippet
class BM25Engine:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b=b
        self.docs: list[dict] = []
        self.doc_lengths: list[int] = []
        self.avgdl:float = 1.0
        self.inverted_index: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.idf: dict[str, float] = {}
        
    def build_index(self) -> None:
        start = time.perf_counter()
        
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, url, title, content, pagerank FROM pages ORDER BY id"
            ).fetchall()
                             
        self.docs = [dict(row) for row in  rows]
        self.doc_lengths = []
        self.inverted_index = defaultdict(list)
        
        n = len(self.docs)
        if n == 0:
            return
        
        for doc_idx, doc in enumerate(self.docs):
            
            weighted_text = f"{doc['title']} {doc['title']} {doc['title']} {doc['content']}"
            tokens = tokenize(weighted_text)
            self.doc_lengths.append(len(tokens))
            
            term_freqs = Counter(tokens)
            for term, freq in term_freqs.items():
                self.inverted_index[term].append((doc_idx, freq))
        avg = sum(self.doc_lengths) /n   
        self.avgdl = avg if avg > 0 else 1.0
        
        self.idf = {
            term: math.log(((n- len(postings) + 0.5) / (len(postings) + 0.5)) + 1.0)
            for term, postings in self.inverted_index.items()
        } 
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(
            f"BM25 Index built in {elapsed_ms:.1f} ms | "
            f"Docs:{n} | Unique Terms:{len(self.inverted_index)}"
            
        )   
    def search(self, query: str, top_k: int = 5) -> tuple[list[dict], float]:
        start = time.perf_counter()
        query_terms = tokenize(query)
        if not query_terms  or not self.docs:
            return [], 0.0
        
        scores: dict[int, float] = defaultdict(float)
        for term in query_terms:
            postings = self.inverted_index.get(term)
            if not postings:
                continue
            
            term_idf = self.idf[term]
            for doc_idx, tf in postings:
                dl = self.doc_lengths[doc_idx]
                denom = tf + self.k1 * (1.0 -self.b + self.b * (dl / self.avgdl))       
                scores[doc_idx] += term_idf * (tf * (self.k1 + 1.0) / denom)
        rank_indices = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        
        results = []
        for doc_idx, bm25_score in rank_indices:
            doc = self.docs[doc_idx]
            results.append(
                {
                    "id": doc["id"],
                    "title": doc["title"],
                    "url": doc["url"],
                    "bm25_score": round(bm25_score, 4),
                    "pagerank": round(doc["pagerank"], 6),
                    "snippet": extract_snippet(doc["content"], query_terms),
                    
                }   
            )
        latency_ms = (time.perf_counter() - start) * 1000
        return results, latency_ms
    
if __name__ == "__main__":
    engine = BM25Engine()
    engine.build_index()
    
    print("\nInteractive BM25 Test ('exist' likho band karne ke liye)")
    while True:
        q = input("\nSearch > ").strip()
        if q.lower() in ("exist", "quit", ""):
            break
        
        hits, latency = engine.search(q, top_k=5)
        print(f"Found {len(hits)} results in {latency:.2f} ms:")
        for i, hit in enumerate(hits, start=1):
            print(f"\n {i}. {hit['title']} (BM25: {hit['bm25_score']} | PR: {hit['pagerank']})")
            print(f"    {hit['url']}")
            print(f"     {hit['snippet']}")        
                      