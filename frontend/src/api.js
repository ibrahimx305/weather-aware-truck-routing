// API client. In production the Django service serves this build, so
// same-origin relative URLs work; VITE_API_BASE_URL can point the
// frontend at a separately hosted API instead.
const BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function request(path, options = {}) {
  const resp = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data;
}

export function analyzeRoutes(payload) {
  return request("/api/routes/analyze/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchHeatmap({ points, departure, hourOffset, loadWeightLb }) {
  const params = new URLSearchParams({
    points: points.map(([lat, lng]) => `${lat},${lng}`).join(";"),
    departure,
    hour_offset: hourOffset,
    load_weight_lb: loadWeightLb,
  });
  return request(`/api/weather/heatmap/?${params}`);
}

export function fetchSuggestions(query) {
  return request(`/api/geocode/?q=${encodeURIComponent(query)}`);
}
