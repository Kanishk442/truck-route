import { useState } from "react";
import MapView from "./MapView.jsx";
import { COLORS, NAMES, when } from "./risk.js";

const localNow = () => {
  const d = new Date(Date.now() + 3600e3);
  return new Date(d - d.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);
};

export default function App() {
  const [form, setForm] = useState({
    origin: "Denver, CO", destination: "Kansas City, MO",
    departure: localNow(), load: 35000, spacing: 25,
  });
  const [plan, setPlan] = useState(null);
  const [selected, setSelected] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const field = (name) => ({
    value: form[name],
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
    required: true,
  });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, departure: new Date(form.departure).toISOString() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      setPlan(data);
      setSelected(data.best);
    } catch (err) {
      setError(err.message || "Could not reach the server.");
    } finally {
      setBusy(false);
    }
  }

  const route = plan?.routes[selected];
  return (
    <main>
      <aside>
        <h1>Weather-aware truck routing</h1>
        <form onSubmit={submit}>
          <label>Origin<input {...field("origin")} /></label>
          <label>Destination<input {...field("destination")} /></label>
          <label>Departure<input type="datetime-local" {...field("departure")} /></label>
          <label>Load (lb)<input type="number" min="0" max="100000" {...field("load")} /></label>
          <label>Check weather every
            <select {...field("spacing")}>
              {[10, 25, 50].map((n) => <option key={n} value={n}>{n} miles</option>)}
            </select>
          </label>
          <button disabled={busy}>{busy ? "Checking routes…" : "Find safest route"}</button>
        </form>
        {error && <p className="alert" role="alert">{error}</p>}
        {plan?.routes[plan.best].summary.maxLevel === 4 && (
          <p className="alert">Every option has No Travel conditions, or the best one still does. Delay departure.</p>
        )}
        {plan && plan.routes.length < 3 && <p>Only {plan.routes.length} distinct route(s) found.</p>}
        {plan?.routes.map((r) => (
          <button key={r.id} className="route" aria-pressed={r.id === selected} onClick={() => setSelected(r.id)}>
            <strong>Route {r.id + 1}{r.id === plan.best && " (recommended)"}</strong>
            <span>{r.miles} mi, {r.hours.toFixed(1)} h, worst: {NAMES[r.summary.maxLevel]}</span>
            <span className="bar">
              {r.summary.milesByLevel.map((m, i) => m > 0 && <i key={i} style={{ flex: m, background: COLORS[i] }} />)}
            </span>
            <small>
              Severe {r.summary.milesByLevel[3]} mi, High {r.summary.milesByLevel[2]} mi,
              No Travel {r.summary.milesByLevel[4]} mi, average {r.summary.avgRisk}
            </small>
          </button>
        ))}
        {route && (
          <table>
            <thead><tr><th>Mile</th><th>ETA</th><th>Wind</th><th>Risk</th></tr></thead>
            <tbody>
              {route.checkpoints.map((c) => (
                <tr key={c.mile}>
                  <td>{Math.round(c.mile)}</td><td>{when(c.eta)}</td><td>{Math.round(c.wind)} mph</td>
                  <td style={{ color: COLORS[c.level] }}><b>{NAMES[c.level]}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </aside>
      <MapView plan={plan} selected={selected} onSelect={setSelected} />
    </main>
  );
}
