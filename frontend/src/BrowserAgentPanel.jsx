import React, { useState, useRef, useEffect } from "react";
const API_BASE = "http://127.0.0.1:8000";

const PANEL_CSS = `
  .nx-agent-wrap  {
    margin: 18px auto 24px;
    max-width:1280px;
    padding: 18px;
    border-radius:14px;
    background: #0b1116;
    border: 1px solid rgba(6, 182, 212, 0.35);
    box-shadow: 0 18px 45px rgba(0, 0, 0, 0.55);
    color: #f1f5f9;
  }
  .nx-agent-bar {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  } 
  .nx-agent-badge {
  padding: 5px 10px; border-radius: 7px; font-size: 11px; font-weight:800;
  background: rgba(6, 182, 212, 0.15); color: #22d3ee; border: 1px solid rgba(6, 182, 212, 0.35);
  letter-spacing: 0.04em;
  }
  .nx-agent-input{
  flex: 1; min-width:240px; padding:9px 13px; border-radius: 9px;
  background: #06090c; border:1px solid rgba(255,255,255,0.1);
  color: #f8fafc; font-size: 13.5px; outline: none;
  }
  .nx-agent-input:focus { border-color: #06b6d4; }
  .nx-agent-url {
     width: 230px; padding: 9px 11px; border-radius: 9px;
     background: #06090c; border: 1px solid rgba(255,255,255,0.1);
     color: #94a3b8; font-size: 12px; font-family: monospace; outline: none;
   }
   .nx-agent-run {
     padding: 9px 18px; border-radius: 9px; border: none;
     background: #06b6d4; color: #030712; font-weight: 800; font-size: 13px; cursor: pointer;
    }
    .nx-agent-run:disabled { opacity: 0.45; cursor: not-allowed; }
    .nx-agent-close {
      padding: 8px 12px; border-radius: 8px; background: transparent;
      border: 1px solid rgba(255,255,255,0.12); color: #94a3b8; font-size: 12px; cursor: pointer;
    }
    .nx-agent-grid {
      margin-top: 16px; display: grid; grid-template-columns: 1fr 1.25fr; gap: 16px;
    }
    @media (max-width: 920px) {.nx-agent-grid { grid-template-columns: 1fr; }}
    .nx-box {
      background: #070b0e; border: 1px solid rgba(255,255,255,0.08);
      border-radius: 11px; overflow: hidden;
    }
    .nx-box-head {
      padding: 9px 14px; backgroun: flex; flex-direction: column; gap:9px; max-height:430px; overflow-y: auto;
      align-items: center; font-size: 12px;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    } 
    .nx-step {
      padding: 10px 12px; border-radius: 9px; background: #0d1318;
      border: 1px solid rgba(255,255,255,0.07); font-size: 12.5px;
    }
    .nx-steps {
       padding: 12px; display: flex; flex-direction:column; gap:9px;
       max-height: 430px; overflow-y: auto;}  
    .nx-hitl{
      margin: 10px 12px; padding: 12px; border-radius: 9px;
      background: rgba(245, 158. 11, 0.12); border: 1px solid rgba(254, 158, 11, 0.5);
    }
    .nx-frame-img { width: 100%; display: block; min-height: 320px; object-fit: contain; background: #030712; }
    .nx-chips {
      padding: 8px 12px; border-top: 1px solid rgba(255,255,255,0.08);
      display: flex; gap: 6px; overflow-x: auto;
    }
    .nx-chip {
      padding:4px 9px; border-radius: 6px; font-size: 11px; font-family: monospace;
      background: #0d1318; border: 1px solid rgba(255,255,255,0.1); color: #94a3b8; cursor: pointer;
    }
    .nx-chip.active { border-color: #06b6d4; color: #22d3ee; }

   `;

export default function BrowserAgentPanel({ onClose }) {
  const [goal, setGoal] = useState("");
  const [startUrl, setStartUrl] = useState("");
  const[running, setRunning] = useState(false);
  const[steps, setSteps] = useState([]);
  const[frames, setFrames] = useState([]);
  const[frameIdx, setFrameIdx] = useState(0);
  const[hitl, setHitl] = useState(null);
  const[finalAnswer, setFinalAnswer] =  useState("");
  const esRef = useRef(null);

  useEffect(()  => () => esRef.current?.close(),[]);

  const executeMission = (e) => {
    e.preventDefault();
    if (!goal.trim()) return;

    setRunning(true);
    setSteps([]);
    setFrames([]);
    setFrameIdx(0);
    setHitl(null);
    setFinalAnswer("");

    esRef.current?.close();
    const u = startUrl.trim() ? `&url=${encodeURIComponent(startUrl.trim())}` : "";
    const es = new EventSource(`${API_BASE}/api/agent/stream?q=${encodeURIComponent(goal.trim())}${u}`);
    esRef.current = es;

    es.addEventListener("init", (ev) => {
      const d =JSON.parse(ev.data);
      setSteps([{ step: 0, action: "boot", label: d.start_url, thought: d.message }]);

    });
    es.addEventListener("frame", (ev) => {
      const f = JSON.parse(ev.data);
      setFrames((prev) => {
        const next = [...prev, f];
        setFrameIdx(next.length - 1);
        return next;
      });
    });

    es.addEventListener("step", (ev) => {
        setSteps((prev) => [...prev, JSON.parse(ev.data)]);
    });

    es.addEventListener("hitl_pause", (ev) => {
        setHitl(JSON.parse(ev.data));
    });
    es.addEventListener("done", (ev) => {
        const d = JSON.parse(ev.data);
        setFinalAnswer(d.answer || "Completed.");
        setHitl(null);
        setRunning(false);
        es.close();
    });

    es.addEventListener("error", (ev) => {
      try {
         const d= JSON.parse(ev.data);
         setFinalAnswer(d.message || "Stream disconnected.");


      } catch (_) {}
      setRunning(false);
      es.close();
    });
}; 
  const sendApproval = async (approved) => {
    if (!hitl) return;
    const sid = hitl.session_id;
    setHitl(null);
    await fetch(`${API_BASE}/api/agent/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sid, approved }),

    });
  };
  const activeFrame = frames[frameIdx];
  return (
    <section className="nx-agent-wrap">
      <style>{PANEL_CSS}</style>
       <form className="nx-agent-bar" onSubmit={executeMission}>
          <span className="nx-agent-badge">AUTONOMOUS BROWSER</span>
          <input
            className="nx-agent-input"
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="Live web task dein (e.g., Search Python 3.13 release highlights)..."
          />
          <input
            className="nx-agent-url"
            value={startUrl}
            onChange={(e) => setStartUrl(e.target.value)}
            placeholder="Start URL (optional)"
          />
          <button type="submit" className="nx-agent-run" disabled={running}>
            {running ? "Executing..." : "Run Agent"}
          </button>
          <button type="button" className="nx-agent-close" onClick={onClose}>
             X
          </button>
         </form>
         {(steps.length > 0 || frames.length > 0)  && (
            <div className="nx-agent-grid">
              <div className="nx-box">
                <div className="nx-box-head">
                   <span>ReAct Action Graph</span>
                   <span style={{ color: "#22d3ee", fontFamily: "monospace" }}>{steps.length} steps</span>
                   
                </div>
                {hitl && (
                   <div className="nx-hitl">
                     <div style={{ fontSize:12, fontWeight: 700, color: "#fbbf24" }}>
                         HTML Safety Gate
                     </div>
                     <div style={{ display: "flex", gap: 8 }}>
                        <button
                          type="button"
                          onClick={() => sendApproval(true)}
                          style={{ padding: "5px 12px", borderRadius: 6, border: "none", background: "#10b981", color: "#030712", fontWeight: 700, fontSize: 12, cursor: "pointer" }}
                        >
                        </button>
                          Abort
                       
                        
                        
                     </div>
                    </div>
                )}

                   <div className="nx-steps">
                   {steps.map((s, i)  => (
                     <div key={i} className="nx-step">
                       <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                          <span style={{ fontFamily: "monospace", fontSize: 11, fontWeight: 700, color: "#22d3ee" }}>
                            STEP {s.step}: {s.action?.toUpperCase()} {s.node_id ? `[#${s.node_id}]` : ""}
                          </span>
                          {s.vlm_ms && (
                              <span style={{ fontSize: 11, fontFamily: "monospace", color: "#64748b" }}>
                                {s.model} {s.vlm_ms}ms
                              </span>
                           )}   
                         </div>
                         {s.label && (
                            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 2 }}>
                              {s.label} {s.text ? `-> "${s.text}"` : ""}
                         
                            </div>
                         )}
                         <div style={{ color: "#94a3b8", fontSize:12 }}>{s.thought}</div>
                       </div>
                    ))}
                    {finalAnswer && (
                    <div className="nx-step" style={{ borderColor: "rgba(16,185,129,0.45)", background: "rgba(16,185,129,0.08)" }}>
                      <div style={{ fontSize: 11, fontWeight: 700, color: "#34d399", marginBottom: 5 }}>
                        SYNTHESIZED BROWSER OUTPUT
                      </div>
                      <div style={{ fontSize: 13, lineHeight: 1.6, whiteSpace: "pre-wrap" }}>{finalAnswer}</div>
                    </div>
                  )}
                </div>
              </div>
              
              <div className="nx-box">
                 <div className="nx-box-head">
                   <span style={{ fontFamily: "monospace", color: "#94a3b8", maxWidth: "65%", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                     {activeFrame ? activeFrame.url : "Starting Chromium..."}
                   </span>
                   {activeFrame && (
                     <span style={{ color: "#34d399", fontFamily: "monospace", fontSize: 11 }}>
                        DOM: {activeFrame.total_dom} → {activeFrame.pruned_nodes} ({activeFrame.compression_pct}%)
                     </span>
                    )}
                  </div>
                  {activeFrame ? (
                     <img src={activeFrame.image} alt="Set-of-Mark Viewport" className="nx-frame-img" />
                  )  :  (
                     <div style={{ height: 320, display: "flex", alignItems: "center", justifyContent: "center", color: "#64748b", fontSize: 13 }}>
                       Capturing Set-of-Mark frame...

                     
                     </div>
                   )} 
                   {frames.length > 0 && ( 
                      <div className="nx-chips">
                        {frames.map((f, idx) => (
                          <button
                             key={idx}
                             type="button"
                             className={`nx-chip ${idx === frameIdx ? "active" : ""}`}
                             onClick={() => setFrameIdx(idx)}
                           >
                             Frame #{f.step} ({f.dom_ms}ms)
                           </button>
                        ))}
                    </div>
                   )}
                </div>
            </div>
        )}
   </section>
  );
}
    
                            
      