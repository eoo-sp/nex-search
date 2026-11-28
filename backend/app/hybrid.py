import time
from app.bm25 import BM25Engine, extract_snippet, tokenize
from app.vector_store import VectorEngine

class HybridSearchEngine:
    def __init__(self, rrf_k: int = 60) :
        self.rrf_k = rrf_k
        self.bm25 = BM25Engine()
        self.vector = VectorEngine()
        self.docs_by_id: dict[int, dict] = {}
        
    def initialize(self, rebuild_vectors: bool = False) -> None:
        self.bm25.build_index()
        self.docs_by_id = {doc["id"]: doc for doc in self.bm25.docs}
        
        if rebuild_vectors or not self.vector.laod_index():
            self.vector.build_index()
            
        else:
            print(f"Loaded cached Vector Index ({len(self.vector.doc_ids)} docs)")
    def search(self, query:str, top_k:int =5) ->dict:
        start = time.perf_counter()
        candidate_k = max(25, top_k * 5)
        
        bm25_hits, bm25_ms = self.bm25.search(query, top_k=candidate_k)
        vec_hits, vec_ms = self.vector.search(query, top_k=candidate_k)
        
        bm25_rank: dict[int, int] = {}
        bm25_score: dict[int, float] ={}
        for rank, hit in enumerate(bm25_hits, start=1):
            bm25_rank[hit["id"]] =rank
            bm25_score[hit["id"]] = hit["bm25_score"]
            
        vec_rank: dict[int, int] = {}
        vec_score: dict[int, float] ={}
        for rank, (doc_id, sim) in enumerate(vec_hits, start=1):
            vec_rank[doc_id] = rank 
            vec_score[doc_id] = sim
            
        candidate_ids = set(bm25_rank.keys()) | set(vec_rank.keys())
        if not candidate_ids:
            return {"query": query, "latency_ms": 0.0, "results": []}
        
        pr_sorted = sorted(
            candidate_ids,
            key=lambda doc_id: self.docs_by_id[doc_id]["pagerank"],
            reverse=True,
        )     
        pr_rank = {doc_id:rank for rank, doc_id in enumerate(pr_sorted, start=1)}
        
        fused: list[tuple[int, float]] = []
        for doc_id in candidate_ids:
            score = 0.0
            if doc_id in bm25_rank:
                score += 0.45 / (self.rrf_k + bm25_rank[doc_id])
            if doc_id in vec_rank:
                score += 0.45 / (self.rrf_k + vec_rank[doc_id])
            score += 0.10 / (self.rrf_k + pr_rank[doc_id])
            fused.append((doc_id, score))
        fused.sort(key=lambda x: x[1], reverse=True)
        query_terms = tokenize(query)
        
        results = []
        for doc_id, hybrid_score in fused[:top_k]:
            doc = self.docs_by_id[doc_id]
            results.append(
                {
                    "id": doc_id,
                    "title": doc["title"],
                    "url": doc["url"],
                    "snippet": extract_snippet(doc["content"], query_terms),
                    "bm25_score": round(bm25_score.get(doc_id, 0.0), 4),
                    "vector_score": round(vec_score.get(doc_id, 0.0), 4),
                    "pagerank" : round(doc["pagerank"], 6),
                    "hybrid_score": round(hybrid_score, 6),
                }
            )      
        total_ms = (time.perf_counter() - start) * 1000
        return {
            "query": query,
            "latency_ms": round(total_ms, 2),
            "bm25_ms": round(bm25_ms, 2),
            "vector_ms": round(vec_ms, 2),
            "results": results,
        }    
        
if __name__ == "__main__":
    engine = HybridSearchEngine()
    engine.initialize()
    
    print("\nNexSearch Hybrid Engine Ready ('exist' likho band karne ke liye)")
    while True:
        q = input("\nHybrid Search > ").strip()
        if q.lower() in ("exit", "quit", ""):
            break
        response = engine.search(q, top_k=5)
        print(
            f"Top { len(response['results'])} in {response['latency_ms']} ms "
            f"(BM25: {response['bm25_ms']} ms | vector: {response['vector_ms']} ms)"
        )  
        for i, r in enumerate(response["results"], start=1):
            print(
                f"\n {i}. {r['title']}\n"
                f" BM25: {r['bm25_score']} | vector: {r['vector_score']} | "
                f"PageRank: {r['pagerank']} | Hybrid: {r['hybrid_score']} \n"
                f"        {r['url']}\n"
                f"         {r['snippet']}"
            )         
                                 
