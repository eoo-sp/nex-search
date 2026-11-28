import time
import numpy as np
from scipy.sparse import csr_matrix

from app.database import get_connection

def compute_pagerank(
    damping:float = 0.85,
    tol: float = 1e-8,
    max_iter: int = 100,
) -> list[tuple[str, str , float]]:
    start = time.perf_counter()
    
    conn =get_connection() 
    try:
        pages = conn.execute("SELECT id, url, title FROM pages ORDER BY id").fetchall()
        links = conn.execute("SELECT source_url, target_url FROM links"). fetchall()
    finally:
        conn.close()    
        
    n= len(pages)
    if n == 0:
        print("Database khali hai!Pehle crawler run karo.")
        return []
    
    url_to_idx = {row["url"]: idx for idx, row in enumerate(pages)}
    rows: list[int] = []
    cols: list[int] = []
    out_degree = np.zeros(n, dtype=np.float64)
    
    for link in links:
        src = url_to_idx.get(link["source_url"])
        dst = url_to_idx.get(link["target_url"]) 
        if src is not None and dst is not None and src != dst:
            rows.append(dst)
            cols.append(src)
            out_degree[src] += 1.0
            
    if rows:
        data =np.array([1.0 / out_degree[c] for c in cols], dtype=np.float64)
        transition_matrix =csr_matrix((data, (rows,cols)), shape=(n,n))
    else:
        transition_matrix= csr_matrix((n,n), dtype=np.float64)
        
    dangling_mask = out_degree == 0
    ranks = np.full(n, 1.0 /n, dtype=np.float64)
    teleport = (1.0 - damping)/ n   
    
    iterations = 0
    for iterations in range(1, max_iter + 1):
        dangling_mass = ranks[dangling_mask].sum()
        new_ranks = (
            damping * (transition_matrix @ ranks + dangling_mass / n)
            + teleport
        )    
        
        diff = np.abs(new_ranks - ranks).sum()
        ranks = new_ranks 
        if diff < tol:
            break
        
    ranks /= ranks.sum()
    
    conn= get_connection()
    try:
        conn.executemany(
            "UPDATE pages SET pagerank = ? WHERE id = ?",
            [(float(ranks[idx]), pages[idx]["id"]) for idx in range(n)],
    
            
        )   
        conn.commit()
    finally:
        conn.close()
            
    elapsed_ms = (time.perf_counter() - start) * 1000
    print(
        f" PageRank converged in {iterations} iterations ({elapsed_ms:.1f} ms) | "
        f" Nodes:{n} | Internal Edges: {len(rows)} | Sum: {ranks.sum():.6f}"
    )      
    ranked_pages = sorted(
        [(pages[i]["title"], pages[i]["url"], float(ranks[i])) for i in range(n)] ,
        key=lambda x: x[2],
        reverse=True,
        
    ) 
    return ranked_pages

if __name__ == "__main__":
    top_pages = compute_pagerank()
    print("\nTop 10 Authority Page (PageRank):")
    for rank, (title, url, score) in enumerate(top_pages[:10], start=1):
        print(f" {rank:2d}. [{score:.5f}] {title} -> {url}")
                
            
            