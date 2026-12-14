export const NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const COLORS = ["#1f8a5b", "#e3ad00", "#ec6b12", "#c92a2a", "#6a1b7a"];
export const when = (iso) =>
  new Date(iso).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });
