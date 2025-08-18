import React, { useEffect, useState } from "react";

// Table showing price hikes
function HikeTable({ data }) {
  const rows = Object.keys(data || {});
  const fmt = v => v === null || v === undefined ? "-" : (v > 0 ? ("+" + v + "%") : ("" + v + "%"));
  
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr>
          <th style={{ borderBottom: "1px solid #ddd", textAlign: "left" }}>Coin</th>
          <th>1m</th><th>10m</th><th>20m</th><th>30m</th><th>60m</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(sym => {
          const r = data[sym] || {};
          return (
            <tr key={sym}>
              <td style={{ padding: "8px 4px", borderBottom: "1px solid #f0f0f0" }}>{sym.toUpperCase()}</td>
              <td style={{ textAlign: "right" }}>{fmt(r["1m"])}</td>
              <td style={{ textAlign: "right" }}>{fmt(r["10m"])}</td>
              <td style={{ textAlign: "right" }}>{fmt(r["20m"])}</td>
              <td style={{ textAlign: "right" }}>{fmt(r["30m"])}</td>
              <td style={{ textAlign: "right" }}>{fmt(r["60m"])}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  );
}

// Whale alerts display
function WhaleAlerts({ alerts }) {
  const symbols = Object.keys(alerts || {});
  return (
    <div>
      <h3>Whale Alerts</h3>
      {symbols.length === 0 && <div>No alerts</div>}
      {symbols.map(sym => (
        <div key={sym} style={{ marginBottom: 8, padding: 8, border: "1px solid #eee", borderRadius: 6 }}>
          <strong>{sym.toUpperCase()}</strong>
          {(alerts[sym] || []).slice(-3).reverse().map((a, idx) => (
            <div key={idx} style={{ fontSize: 12 }}>
              • {new Date((a.time || a.time_unix || Date.now()) * 1000).toLocaleTimeString()} — {a.price_change || a.price_change_pct}% — vol {a.last_vol || a.last_volume}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

// Main App component
function App() {
  const [hikes, setHikes] = useState({});
  const [whales, setWhales] = useState({});

  const fetchAll = async () => {
    try {
      const h = await fetch("/api/hikes").then(r => r.json());
      setHikes(h);
      const w = await fetch("/api/whales").then(r => r.json());
      setWhales(w);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchAll();
    const id = setInterval(fetchAll, 5000);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ display: "flex", gap: 20, padding: 20, fontFamily: "system-ui,Arial" }}>
      <div style={{ flex: 1 }}>
        <h2>Crypto Scout V2 — Low-cost coins (₹0-₹5)</h2>
        <HikeTable data={hikes} />
      </div>
      <div style={{ width: 360 }}>
        <WhaleAlerts alerts={whales} />
      </div>
    </div>
  );
}

// ✅ Export the component
export default App;
