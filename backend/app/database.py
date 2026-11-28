from pathlib import Path
import sqlite3
from contextlib import contextmanager
import sqlite3
@contextmanager
def get_connection():
    conn = sqlite3.connect("your_db_path.db")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()    

DB_PATH = Path("data/nexsearch.db")

def get_connection(db_path:Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: Path = DB_PATH) ->None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                word_count INTEGER DEFAULT 0,
                pagerank REAL DEFAULT 0.0,
                crawled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS links(
                source_url TEXT NOT NULL,
                target_url TEXT NOT NULL,
                PRIMARY KEY (source_url, target_url)
            );
            
            CREATE INDEX IF NOT EXISTS idx_pages_url ON pages(url);
            CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_url);
            CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_url);
            """
        )
def save_page_and_links(
    url:str,
    title:str,
    content: str,
    outgoing_links: set[str],
    db_path:Path = DB_PATH,
) -> None:
    word_count = len(content.split())
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO pages (url, title, content, word_count)
            VALUES (?,?,?, ?)
            ON CONFLICT(url) DO UPDATE SET
               title = excluded.title,
               content = excluded.content,
               word_count = excluded.word_count,
               crawled_at = CURRENT_TIMESTAMP
            """,
            (url, title, content, word_count),   
        ) 
        if outgoing_links:
            conn.executemany(
                "INSERT OR IGNORE INTO links (source_url, target_url) VALUES (?, ?)",
                [(url, target) for target in outgoing_links if target !=url],
                
            
            )
def get_db_states(db_path:Path = DB_PATH) -> tuple[int, int]:
    with get_connection(db_path) as conn:
        pages_count = conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        links_count = conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
    return pages_count, links_count                
                   