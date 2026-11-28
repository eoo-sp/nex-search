from pathlib import Path
import time
import numpy as np
from fastembed import TextEmbedding

from app.database import get_connection
EMBEDDINGS_PATH = Path("data/embeddings.npz")
MODEL_NAME = "BAAI/bge-small-en-v1.5"

class VectorEngine:
    def __init__(self, index_path: Path = EMBEDDINGS_PATH) -> None:
        self.index_path = index_path
        self.model = TextEmbedding(model_name=MODEL_NAME)
        self.doc_ids: np.ndarray = np.array([],dtype=np.int64)
        self.embeddings:np.ndarray = np.empty((0, 384), dtype=np.float32)
        
    @staticmethod
    def _normalize(matrix: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (matrix / norms).astype(np.float32)
    def build_index(self) -> None:
        start = time.perf_counter()
        
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, title, content FROM pages ORDER BY id"
            ).fetchall()
            
        if not rows:
            print("Database khali hai! Pehle crawler run karo.")
            return
        doc_ids = np.array([row["id"] for row in rows], dtype=np.int64)
        texts = [f"{row['title']}. {row['content'][:1500]}" for row in rows]
        
        raw_vectors = np.array(list(self.model.embed(texts)), dtype=np.float32)
        self.doc_ids = doc_ids
        self.embeddings =self._normalize(raw_vectors)
        
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            self.index_path,
            doc_ids=self.doc_ids,
            embeddings=self.embeddings,
        )        
        elapsed = time.perf_counter() - start
        print(
            f"Vector Index built in {elapsed:.2f}s | "
            f"Docs: {len(self.doc_ids)} |Dim: {self.embeddings.shape[1]} | "
            f"Saved to: {self.index_path}"
        )
    def laod_index(self) -> bool:
        if not self.index_path.exists():
            return False
        with np.load(self.index_path) as data:
            self.doc_ids = data["doc_ids"]
            self.embeddings = data["embeddings"]
        return len(self.doc_ids) > 0
    
    def search(self, query: str, top_k:int =20 ) -> tuple[list[tuple[int, float]], float]:
        start = time.perf_counter()
        if len(self.doc_ids) == 0:
            return [], 0.0
        
        query_vec = np.array(list(self.model.embed([query])), dtype=np.float32)
        query_vec =self._normalize(query_vec)[0]
        
        similarities = self.embeddings @ query_vec
        k = min(top_k, len(self.doc_ids))
        top_indices = np.argpartition(similarities, -k)[-k:]
        top_indices = top_indices[np.argsort(similarities[top_indices])[::-1]]
        results = [
            (int(self.doc_ids[idx]), float(similarities[idx]))
            for idx in top_indices
        ]        
        latency_ms = (time.perf_counter() - start) * 1000
        return results, latency_ms
    
if __name__ == "__ms__":
    v_engine = VectorEngine()
    v_engine.build_index()    