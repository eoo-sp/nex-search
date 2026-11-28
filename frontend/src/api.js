const BASE = "http://127.0.0.1:8000"; 
export const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function authHeaders(token) {
    const headers = { "Content-Type": "application/json" };
    if (token) headers["Authorization"] = `Bearer ${token}`;
    return headers;

}
export async function fetchStats(){
    const res = await fetch(`${API_BASE}/api/stats`);
    if (!res.ok) throw new Error("Backend offline hai");
    return res.json();

}
export async function authRequest(mode, payload) {
    const endpoint = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
    const res = await fetch(`${API_BASE}${endpoint}` , {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),

    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Auth failed");
    return data;

}
export async function indexNewUrl(url, token){
  const res = await fetch(`${API_BASE}/api/index-url`, {
    method:  "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) ,
  },
    body: JSON.stringify({ url }),
    
  })  ;
  if (!res.ok) throw new Error("Indexing failed");
  return res.json();
}
export async function fetchHistory(token) {
    const res = await fetch(`${API_BASE}/api/bookmarks`,{
        headers: authHeaders(token),

    });
    if (!res.ok) return [];
    return res.json();
}
export async function addBookmark(token, url, title) {
    const res = await fetch(`${API_BASE}/api/bookmarks`, {
        method:  "POST",
        headers: authHeaders(token),
        body: JSON.stringify ({ url, title}),
    });
    if (!res.ok) throw new Error("Bookmark save failed");
    return res.json();
}
export async function removeBookmark(token, bookmarkId) {
    await fetch(`${API_BASE}/api/bookmarks/${bookmarkId}`, {
        method: "DELETE",
        headers: authHeaders(token), 
           
        
    });
}
export async function streamSearch({ query, topK = 5, token, onSources, onToken, onDone }) {
    const url = `${API_BASE}/api/search/stream?q=${encodeURIComponent(query)}&top_k=${topK}`;
    const res = await fetch(url, {
        headers:token ? { Authorization: `Bearer ${token}` } :{},
    });
    if(!res.ok || !res.body) {
        throw new Error("Search request failed - check karo ki FastAPI chalu hai ");
    } 
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const block of events) {
            let eventType = "message";
            let dataStr = "";

            for (const line of block.split("\n")) {
                if(line.startsWith("event:")) eventType= line.slice(6).trim();
                else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
            }
            if (!dataStr) continue;
            const parsed = JSON.parse(dataStr);
            if (eventType === "sources") onSources?.(parsed);
            else if (eventType === "token") onToken?.(parsed.text || "");
            else if (eventType === "done") onDone?.();
        }
    }
}
export async function fetchBookmarks(token) {
    const res = await fetch("/api/bookmarks", {
        headers: { Authorization: `Bearer ${token}` },

    });
    if (!res.ok) throw new Error("Failed to fetch bookmarks");
    return res.json();
}







