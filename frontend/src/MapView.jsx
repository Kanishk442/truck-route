import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { COLORS, NAMES, when } from "./risk.js";

export default function MapView({ plan, selected, onSelect }) {
  const el = useRef(null);
  const map = useRef(null);
  const routeLayer = useRef(null);
  const heat = useRef([]);
  const [hour, setHour] = useState(0);

  useEffect(() => {
    map.current = L.map(el.current, { preferCanvas: true }).setView([39, -97], 4);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap contributors",
    }).addTo(map.current);
    map.current.createPane("heat").style.cssText = "z-index:350;filter:blur(14px);pointer-events:none";
    routeLayer.current = L.layerGroup().addTo(map.current);
    return () => map.current.remove();
  }, []);

  // Heat circles are created once per plan; the slider only restyles them.
  useEffect(() => {
    if (!plan) return;
    setHour(0);
    const renderer = L.canvas({ pane: "heat", padding: 0.5 });
    heat.current = plan.heat.map((cell) => ({
      levels: cell.levels,
      shape: L.circle([cell.lat, cell.lon], { radius: cell.radius, stroke: false, renderer }).addTo(map.current),
    }));
    map.current.fitBounds(L.latLngBounds(plan.routes.flatMap((r) => r.line)), { padding: [30, 30] });
    return () => {
      heat.current.forEach((h) => h.shape.remove());
      renderer.remove();
    };
  }, [plan]);

  useEffect(() => {
    heat.current.forEach(({ shape, levels }) =>
      shape.setStyle({ fillColor: COLORS[levels[hour]], fillOpacity: 0.2 + levels[hour] * 0.12 }));
  }, [plan, hour]);

  useEffect(() => {
    const layer = routeLayer.current.clearLayers();
    if (!plan) return;
    const ordered = [...plan.routes].sort((a, b) => (a.id === selected) - (b.id === selected));
    ordered.forEach((r) => {
      const active = r.id === selected;
      L.polyline(r.line, { color: active ? "#10231c" : "#6d7a75", weight: active ? 6 : 4 })
        .on("click", () => onSelect(r.id))
        .bindTooltip(`Route ${r.id + 1}: ${r.miles} mi, ${r.hours.toFixed(1)} h`, { sticky: true })
        .addTo(layer);
      r.checkpoints.forEach((c) =>
        L.circleMarker([c.lat, c.lon], {
          radius: active ? 7 : 4, color: "#fff", weight: 1.5,
          fillColor: COLORS[c.level], fillOpacity: 1,
        })
          .bindPopup(`<b>${NAMES[c.level]}</b>, mile ${Math.round(c.mile)}<br>ETA ${when(c.eta)}<br>
            Wind ${c.wind} mph<br>Rain ${c.rain.toFixed(2)} in/h<br>Snow ${c.snow.toFixed(2)} in/h`)
          .addTo(layer));
    });
  }, [plan, selected, onSelect]);

  return (
    <section className="map">
      <div ref={el} className="canvas" />
      <div className="legend">
        {NAMES.map((n, i) => <span key={n}><i style={{ background: COLORS[i] }} />{n}</span>)}
      </div>
      {plan && (
        <label className="slider">
          Forecast +{hour} h ({when(Date.parse(plan.heatStart) + hour * 3600e3)})
          <input type="range" min="0" max="48" value={hour} onChange={(e) => setHour(+e.target.value)} />
        </label>
      )}
    </section>
  );
}
