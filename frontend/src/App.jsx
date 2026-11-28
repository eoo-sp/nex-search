import { useEffect, useState } from "react";
import BrowserAgentPanel from "./BrowserAgentPanel";
import {
  Bookmark,
  Clock,
  Cpu,
  Database,
  ExternalLink,
  Globe,
  Loader2,
  LogIn,
  LogOut,
  Plus,
  Search,
  Sparkles,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import {
  addBookmark,
  authRequest,
  fetchBookmarks,
  fetchHistory,
  fetchStats,
  indexNewUrl,
  removeBookmark,
  
  streamSearch,
} from "./api";
const SAMPLE_QUERIES = [
  "How does PageRank rank web pages?",
  "How does a compiler translate code?",
  "What is machine learning?",
  "Explain objected-oriented programming",
];
function renderAnswerWithCitations(text, results){
  const parts = text.split(/(\[\d+\]|\*\*.*?\*\*)/g);
  return parts.map((part, idx) => {
    const citeMatch = part.match(/^\[(\d+)\]$/);
    if (citeMatch) {
      const num = parseInt(citeMatch[1], 10);
      const source = results[num - 1];
      if (source) {
        return (
          <a
            key={idx}
            href={source.url}
            target="_blank"
            rel="noreferrer"
            title={source.title}
            className="mx-0.5 inline-flex items-center rounded bg-emerald-500/20 px-1.5 py-0.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30"
          >
            [{num}]
          </a>  
         );
       }
      }
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
         <strong key={idx} className="font-semibold text-zinc-100">
           {part.slice(2, -2)}
        </strong>

        );
      }
      return <span key={idx}>{part}</span>;
    });
}
export default function App(){
  const[query, setQuery] = useState("");
  const [activeQuery, setActiveQuery] = useState("");
  const [stats, setStats] = useState(null);
  const [showAgent, setShowAgent] = useState(false);
  const [indexLoading, setIndexLoading] = useState(false);

  const [results, setResults] = useState([]);
  const[metrics, setMetrics] = useState(null);
  const [newUrl, setNewUrl] = useState("");
  const[aiAnswer, setAiAnswer] = useState("");
  const [indexStatus, setIndexStatus] = useState(null);
  
  const [isSearching, setIsSearching] = useState(false);
  const[isStreaming, setIsStreaming] = useState(false);
  
  const[error, setError] = useState("");
  const[token, setToken] = useState(() => localStorage.getItem("nexsearch_token") || "");
  const[user, setUser] = useState(() =>{
    const saved = localStorage.getItem("nexsearch_user");
    return saved ? JSON.parse(saved) : null;
  });
  const[showAuthModal, setShowAuthModal] = useState(false);
  const[authMode, setAuthMode] = useState("login");
  const[authForm, setAuthForm] = useState({ name: "", email:"", password: ""});
  const[authError, setAuthError] = useState("");
  const[authLoading, setAuthLoading] = useState(false);
  const[showWorkspace, setShowWorkspace] = useState(false);
  const[history, setHistory] = useState([]);
  const [showIndexModal, setShowIndexModal] = useState(false);
  const[bookmarks, setBookmarks] = useState([]);
  const loadStats = async () => {
    try {
      const data = await fetchStats();
      setStats(data);
    } catch{
      setStats(null);
    }
  };
  const loadUserData = async (activeToken) => {
    if (!activeToken){
      setHistory([]);
      setBookmarks([]);
      return;
    }
    const [h, b] = await Promise.all([
      fetchHistory(activeToken),
      fetchBookmarks(activeToken),
    ]);
    setHistory(h);
    setBookmarks(b);
  };
  useEffect(()  => {
    loadStats();
  }, []);
  useEffect(() => {
    loadUserData(token);
  },  [token]);
  const handleLogout = () => {
    localStorage.removeItem("nexsearch_token");
    localStorage.removeItem("nexsearch_user");
    setToken("");
    setUser(null);
    setShowWorkspace(false);
    setHistory([]);
  }
 
  const runSearch = async (searchText) => {
    const q = (searchText ?? query).trim();
    if (!q) return;

    setQuery(q);
    setActiveQuery(q);
    setError("");
    setResults([]);
    setMetrics(null);
    setAiAnswer("");
    setIsSearching(true);
    setIsStreaming(true);
    try{
      await streamSearch({
        query: q,
        topk:5,
        token,
        onSources: (data) => {
          setResults(data.results || []);
          setMetrics({
            latency_ms:data.latency_ms,
            bm25_ms:data.bm25_ms,
            vector_ms: data.vector_ms,
          });
          setIsSearching(false);
         },
         onToken: (chunk) => {
           setAiAnswer((prev) => prev + chunk);
         },
         onDone: () => {
           setIsStreaming(false);
           if(token) loadUserData(token);        
         },
       });
      } catch (err) {
        setError(err.message);
        setIsSearching(false);
        setIsStreaming(false);
      }
    };
  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setAuthLoading(true);
    try {
      const data = await authRequest(authMode, authForm);
      localStorage.setItem("nexsearch_token", data.access_token);
      localStorage.setItem("nexsearch_user", JSON.stringify(data.user));
      setToken(data.access_token);
      setUser(data.user);
      setShowAuthModal(false);
      setAuthForm({ name: "", email:"", password:""});
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleIndexUrl = async (e) => {
    e.preventDefault();
    if (!newUrl.trim()) return;
    setIndexLoading(true);
    setIndexStatus(null);
    try {
      const res = await indexNewUrl(newUrl.trim(), token);
      setIndexStatus({ type: "success", data:res });
      setNewUrl("");
      loadStats();

    } catch (err) {
      setIndexStatus ({ type: "error", message: err.message });

    } finally {
      setIndexLoading(false);
    }
  };
  const toggleBookmark = async (item) => {
    if (!token){
      setShowAuthModal(true);
      return;
    }
    const existing = bookmarks.find((b) => b.url === item.url);
    if (existing){
      await removeBookmark(token, existing.id);
    } else{
      await addBookmark(token, item.url, item.title);
    }
    loadUserData(token);
  };
  const hasSearched = Boolean(activeQuery);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-zinc-800/80 bg-zinc-950/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <button
            onClick={()  => {
              setActiveQuery("");
              setQuery("");
              setResults([]);
              setAiAnswer("");
            }}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-emerald-400 to-cyan-500 text-zinc-950 font-bold">
              N
            </div>
            <div>
              <div className="text-base font-bold tracking-tight">NexSearch</div>
              <div className="text-[11px] text-zinc-400">Hybrid AI Web Engine</div>
            </div>
          </button>
       
          {/* Engine Live Stats Pill */}
          {stats ? (
            <div className="hidden md:flex items-center gap-4 rounded-full border border-zinc-800 bg-zinc-900/70 px-4 py-1.5 text-xs text-zinc-300">
             <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
              {stats.indexed_pages} Pages
             </span>
             <span className="text-zinc-600">|</span>
             <span className="flex items-center gap-1">
              <Globe className="h-3.5 w-3.5 text-cyan-400"/>
              {stats.graph_edges.toLocaleString()} Edges
             </span>
             <span className="text-zinc-600">|</span>
             <span className="flex items-center gap-1">
               <Database className="h-3.5 w-3.5 text-violet-400" />
               {stats.unique_bm25_terms.toLocaleString()} Terms
             </span>
            </div>
          )  : (
             <div className="hidden md:flex items-center gap-2 rounded-full border-red-500/30 bg-red-500/10 px-3 py-1 text-xs text-red-300">
               Backend Offline (Run uvicorn)
             </div>
          )}
          {/* Action Buttons */}
          <div className="flex items-center gap-2">
            <button
              onClick={()  => {
                setIndexStatus(null);
                setShowIndexModal(true);

              }}   
              className="flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-emerald-500/50 hover:text-emerald-300 transition"
            >
              <Plus className="h-3.5 w-3.5" />
              Index URL    
            </button>
            <button
              type="button"
              onClick={() => setShowAgent((v) => !v)}
              className="flex itms-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs ont-medium text-cyan-300 hover:bg-cyan-500/20"
            >
                🤖{showAgent ? "Hide Agent" :  "Autopilot"}
            </button>
            {user ? (
              <>
                <button
                  onClick={() => setShowWorkspace(true)}
                  className="flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800 transition"
                 >
                  <Bookmark className="h-3.5 w-3.5 text-amber-400" />
                  <span className="hidden sm:inline">{user.name}</span>
                  </button>
                  <button
                    onClick={handleLogout}
                    title="Logout"
                    className="rounded-lg border border-zinc-800 p-1.5 text-zinc-400 hover:text-red-400 transition"
                  >
                    <LogOut className="h-4 w-4" />
                  </button>   
                </>
              ) : (
                <button
                  onClick={() => {
                    setAuthMode("login");
                    setShowAuthModal(true);
                  }}
                  className="flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 transition"
                >
                  <LogIn className="h-3.5 w-3.5" />
                  Login
                </button>       
               )}
             </div>
           </div>

         </header>
         {showAgent && <BrowserAgentPanel onClose={() => setShowAgent(false)} />}
         {/* Main Content */}
         <main className="mx-auto max-w-4xl px-4 py-8">
           {/* Search Bar Section */}
           <div className={hasSearched ? "mb-8" : "mt-16 mb-10 text-center"}>
             {!hasSearched && (
               <div className="mb-8">
                <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                  <Cpu className="h-3.5 w-3.5" />
                  BM25 + PageRank + Dense Vector RRF + Streaming AI
                </div>
                <h1 className="text-4xl sm:text-5xl font-bold tracking-tight bg-gradient-to-r from-white via-zinc-200 to-zinc-400 bg-clip-text text-transparent">
                 Search the Indexed Web
                </h1>
                <p className="mt-3 text-sm  text-zinc-400">
                 Transparent hybrid ranking with real PageRank graph authority & cited AI synthesis.
                </p>
              </div>      
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                runSearch();
              }}
              className="relative flex items-center"
            >
              <Search className="pointer-events-none absolute left-4 h-5 w-5 text-zinc-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ask anything from the crawled web..."
                className="w-full rounded-2x1 border border-zinc-800 bg-zinc-900 py-3.5 pl-12 pr-28 text-sm sm:text-base text-zinc-100 placeholder-zinc-500 shadow-lg focus:border-emerald-500/60 focus:outline-none focus:ring-emerald-500/20 focus:ring-2"
              />
              <button
                type="submit"
                disabled={isSearching}
                className="absolute right-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs sm:text-sm font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50 transition"
              >
                {isSearching ? "Searching..." :  "Search"}
              </button>
            </form>
          
            {!hasSearched && (
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {SAMPLE_QUERIES.map((q) => (
                  <button
                    key={q}
                    onClick={() => runSearch(q)}
                    className="rounded-full border border-zinc-800 bg-zinc-900/60 px-3.5 py-1.5 text-xs text-zinc-300 hover:border-emerald-500/40 hover:text-emerald-300 transition"
                  >
                    {q}
                  </button>
                ))}  
              </div>
            )}
        </div>
        {/* Error Message */}
        {error && (
          <div className="mb-6 rounded-xl border-red-500/40 bg-red-500/10 p-4 text-sm text-red-300">
            {error}
          </div>
        )}
          {/* Results Section */}
          {hasSearched && (
            <div className="space-y-6">
              {/* Latency & Pipeline Telemetry Bar */}
              {metrics && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-800/80bg-zinc-900/40 px-4 py-2.5 text-xs text-zinc-400">
                  <div className="flex items-center gap-2">
                    <Zap className="h-3.5 w-3.5 text-emerald-400" />
                    <span>
                      Hybrid Retrieval in{" "}
                      <strong className="text-zinc-100">{metrics.latency_ms} ms</strong>
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span>BM25: {metrics.bm25_ms} ms</span>
                    <span>.</span>
                    <span>Top {results.length} Sources</span>
                  </div>
                </div>
              )}   
            
              {/* Streaming AI Answer Card */}
              <section className="rounded-2xl border border-emerald-500/25 bg-gradient-to-b from-zinc-900/90 to-zinc-900/50 p-5 shadow-xl">
                <div className="mb-3 flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300">
                    <Sparkles className="h-4 w-4" />
                    NexSearch AI Synthesis
                  </div>
                  {isStreaming && (
                    <span className="flex items-center gap-1.5 text-xs text-zinc-400">
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />
                      Streaming...
                    </span>
                  )}
                </div>
                <div className="whitespace-pre-line text-sm leading-relaxed text-zinc-200">
                  {aiAnswer ? (
                    renderAnswerWithCitations(aiAnswer, results)
                 )  : (
                    <span className="text-zinc-500">Retrieving sources and synthesizing answer...</span>
                 )}
                 {isStreaming && (
                   <span className="ml-1 inline-block h-4 w-1.5 animate-pulse bg-emerald-400 align-middle" />
                 )}
                </div>
              </section>
              {/* Ranked Web Results with Score Breakdown */}
              <section className="space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Ranked Web Sources & Algorithm Breakdown
              </h2>
              {results.map((item, idx) =>{
                const isSaved = bookmarks.some((b)  => b.url === item.url);
                return (
                  <article
                    key={item.id}
                    className="rounded-2xl border border-zinc-800/90 bg-zinc-900/50 p-4 hover:border-zinc-700 transition"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded bg-zinc-800 text-[11px] font-bold text-emerald-300">
                            {idx + 1}
                          </span>
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noreferrer"
                            className="truncate text-base font-semibold text-zinc-100 hover:text-emerald-300 transition flex items-center gap-1.5"
                          >
                            {item.title}
                            <ExternalLink className="h-3.5 w-3.5 shrink-0 opacity-60" />
                          </a> 
                        </div>
                        <div className="mt-0.5 truncate text-xs text-zinc-500">{item.url}</div>

                      </div>

                      <button
                        onClick={() => toggleBookmark(item)}
                        title={isSaved ? "Remove bookmark" : "Bookmark link"}
                        className={`shrink-0 rounded-lg border p-1.5 transition ${
                          isSaved
                            ? "border-amber-500/40 bg-amber-500/15 text-amber-300"
                            : "border-zinc-800 text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        <Bookmark className="h-4 w-4" fill={isSaved ? "currentColor" : "none"} />
                      </button>
                    </div>
               
                    <p className="mt-2.5 text-sm leading-relaxed text-zinc-300">
                      {item.snippet}
                    </p>
                    {/* Transparent Score Badges */}
                    <div className="mt-3.5 flex flex-wrap items-center gap-2 text-[11px] font-mono">
                      <span className="rounded-md border border-cyan-500/25 bg-cyan-500/10 px-2 py-0.5 text-cyan-300">
                        BM25: {item.bm25_score}
                      </span>
                      <span className="rounded-md border border-violet-500/25 bg-violet-500/10 px-2 py-0.5 text-violet-300">
                        Vector: {item.vector_score}
                      </span>
                      <span className="rounded-md border border-amber-500/25 bg-amber-500/10 px-2 py-0.5 text-amber-300">
                        PageRank: {item.pagerank}
                      </span>
                      <span className="rounded-md border border-emerald-500/30 bg-emerald-500/15 px-2 py-0.5 font-semibold text-emerald-300">
                        Hybrid RRF: {item.hybrid_score}

                      </span>
                    </div>
                  </article>
                );
              })}
              {!isSearching && results.length === 0 && (
                 <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-6 text-center text-sm text-zinc-400">
                   Is query ke liye koi matching page nahi mila.Upar{" "}
                   <strong> Index URL</strong> se nayi website add karo!
             
                 </div>
              )}
            </section>  
          </div>
       
        )}
      </main>
      {/* Index Any URL Modal */}
      {showIndexModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-zinc-800 bg-zinc-900 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-semibold">Live Crawl & Index URL</h3>
              <button onClick={()  => setShowIndexModal(false)} className="text-zinc-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <p className="mb-4 text-xs text-zinc-400">
              Koi bhi article, docs, ya Wikipedia URL daalo - backend usko crawl karke PageRank aur Vector Index live update karega.
            </p>
            <form onSubmit={handleIndexUrl} className="space-y-3">
               <input
                 type="url"
                 required
                 value={newUrl}
                 onChange={(e) => setNewUrl(e.target.value)}
                 placeholder="https://en.wikipedia.org/wiki/Docker_(software)"
                 className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3.5 py-2.5 text-zinc-100 focus:border-emerald-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={indexLoading || !newUrl.trim()}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 py-2.5 text-sm font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
                >
                  {indexLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                  {indexLoading ? "Crawling & Updating Index..." : "Crawl & Index Now"}
                </button>

              </form>
              {indexStatus?.type === "success" && (
                <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
                  <div className="font-semibold">{indexStatus.data.title}</div>
                  <div className="mt-1 text-emerald-200/80">
                     {indexStatus.data.word_count} words . {indexStatus.data.outgoing_links} graph links indexed!
                  </div>
                </div>
              )}
              {indexStatus?.type === "error" && (
                <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                   {indexStatus.message}
                </div>
              )}
          </div>
        </div>
          
      )}
      {/* Login / Signup Modal */}
      {showAuthModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-zinc-800 bg-zinc-900  p-6 shadow-2xl">
            <h3 className="text-base font-semibold">
              {authMode === "login" ? "Login to NexSearch" : "Create Account"}
            </h3>
            <button onClick={() => setShowAuthModal(false)} className="text-zinc-400 hover:text-white">
               <X className="h-5 w-5" />
            </button>
          </div>


          <form onSubmit={handleAuthSubmit} className="space-y-3">
            {authMode === "signup" && (
              <input
               type="text"
               required
               placeholder="full Name"
               value={authForm.name}
               onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
               className="w-full rounded-xl  border border-zinc-700 bg-zinc-950 px-3.5 py-2.5 text-sm focus:border-emerald-500 focus:outline-none"
              /> 
            )}
            <input
              type="email"
              required placeholder="Email"
              value={authForm.email}
              onChange={(e)  => setAuthForm({ ...authForm, email: e.target.value })}
              className="w-full rounded-xl  border border-zinc-700 bg-zinc-950 px-3.5 py-2.5 text-sm focus:border-emerald-500 focus:outline-none"

            /> 
            <input
              type="password"
              required
              minLength={6}
              placeholder="Password (min 6 chars)"
              value={authForm.password}
              onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              className="w-full rounded-xl  border border-zinc-700 bg-zinc-950 px-3.5 py-2.5 text-sm focus:border-emerald-500 focus:outline-none"
            /> 
            {authError && <div className="text-xs text-red-400">{authError}</div>}
            <button
              type="submit"
              disabled={authLoading}
              className="w-full rounded-xl  bg-emerald-500 py-2.5 text-sm font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              {authLoading ? "Please wait..." : authMode === "login" ? "Login" : "Sign Up"}
            </button>
          </form> 
          <div className="mt-4 text-center text-xs text-zinc-400">
            {authMode === "login" ? "Account nahi hai? " : "Already have an account? "}
            <button
              onClick={() => {
                setAuthMode(authMode === "login" ? "signup" : "login");
                setAuthError("");
              }}
              className="font-semibold text-emerald-400 hover:underline"
            >
              {authMode === "login" ? "Sign Up" : "login"};
            </button>   
          </div>
        </div>

      )}
      {/* User Workspace Drawer (History & Bookmarks) */}
      {showWorkspace && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
          <div className="h-full w-full max-w-md overflow-y-auto border-l border-zinc-800 bg-zinc-950 p-6">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold">{user?.name}'s Workspace</h3>
                <p className="text-xs text-zinc-400">{user?.email}</p>

              </div>
              <button onClick={() => setShowWorkspace(false)} className="text-zinc-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            {/*Bookmarks */}
            <div className="mb-8">
              <h4 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-400">
                <Bookmark className="h-3.5 w-3.5" />
                Saved Bookmarks ({ bookmarks.length})
              </h4>     
              {bookmarks.length === 0 ? (
                <p className="text-xs text-zinc-500">Koi bookmark save nahi kiya abhi.</p>
              ) :   (
                <div className="space-y-2">
                  {bookmarks.map((b) => (
                    <div
                      key={b.id}
                      className="flex items-center justify-between gap-2 rounded-xl border border-zinc-800 bg-zinc-900/60 p-3"
                    >
                      <a
                        href={b.url}
                        target="_blank"
                        rel="noreferrer"
                        className="truncate text-xs font-medium text-zinc-200 hover:text-emerald-300"
                      >
                        {b.title}
                      </a>
                      <button
                        onClick={async () => {
                          await removeBookmark(token, b.id);
                          loadUserData(token);
                        }}
                        className="text-zinc-500 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                     
                    </div>
                  ))}
                </div>
              )}
            </div>
            {/* Search History */}
            <div>
              <h4 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-400">
                <Clock className="h-3.5 w-3.5" />
                Recent Searches ({history.length})
              </h4>
              {history.length === 0 ? (
                <p className="text-xs text-zinc-500">Login ke baad josearch karoge wo yahan dikhega.</p>
              ) :  (
                 <div className="space-y-2">
                   {history.map((h) => (
                     <button
                       key={h.id}
                       onClick={() => {
                         setShowWorkspace(false);
                         runSearch(h.query);
                       }}
                       className="flex w-full items-center justify-between rounded-xl border border-zinc-800 bg-zinc-900/60 px-3 py-2.5 text-left hover:border-zinc-700"
                      >
                       <span className="truncate text-xs text-zinc-200">{h.query}</span>
                       <span className="shrink-0 text-[10px] font-mono text-zinc-500">
                         {h.latency_ms} ms
                       </span>
                    </button>  
                  ))}    
                </div>
              )}
            </div> 
          </div>   
        </div>
      )}
    </div>
  );

}
       
       
