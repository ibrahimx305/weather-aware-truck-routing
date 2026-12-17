export const RISK_COLORS = {
  Low: "#22c55e",
  Moderate: "#eab308",
  High: "#f97316",
  Severe: "#ef4444",
  "No Travel": "#7f1d1d",
};

export const ROUTE_COLORS = ["#2563eb", "#9333ea", "#0891b2"];

export function formatDuration(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.round((seconds % 3600) / 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

export function formatDateTime(iso) {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatTime(iso) {
  return new Date(iso).toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
}

/** Default departure: tomorrow at 08:00 local, as a datetime-local value. */
export function defaultDeparture() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(8, 0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}

/**
 * Build a corridor grid for the heatmap: points sampled along every
 * route plus perpendicular offsets, deduplicated and capped so the
 * weather request stays small.
 */
export function corridorPoints(routes, maxPoints = 220) {
  const seen = new Set();
  const points = [];
  const add = (lat, lng) => {
    const key = `${lat.toFixed(2)},${lng.toFixed(2)}`;
    if (!seen.has(key)) {
      seen.add(key);
      points.push([Number(lat.toFixed(4)), Number(lng.toFixed(4))]);
    }
  };

  for (const route of routes) {
    const geometry = route.geometry;
    const step = Math.max(1, Math.floor(geometry.length / 40));
    for (let i = 0; i < geometry.length; i += step) {
      const [lat, lng] = geometry[i];
      const [nextLat, nextLng] = geometry[Math.min(i + step, geometry.length - 1)];
      // Perpendicular direction for corridor offsets (~0.4 and 0.8 degrees).
      const dLat = nextLat - lat;
      const dLng = nextLng - lng;
      const len = Math.hypot(dLat, dLng) || 1;
      const pLat = -dLng / len;
      const pLng = dLat / len;
      add(lat, lng);
      for (const offset of [0.4, -0.4, 0.8, -0.8]) {
        add(lat + pLat * offset, lng + pLng * offset);
      }
    }
  }
  return points.slice(0, maxPoints);
}
