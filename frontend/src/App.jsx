import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import TripForm from "./components/TripForm";
import RouteCards from "./components/RouteCards";
import MapView from "./components/MapView";
import HeatmapControls from "./components/HeatmapControls";
import { analyzeRoutes, fetchHeatmap } from "./api";
import { corridorPoints, defaultDeparture } from "./utils";

export default function App() {
  const [form, setForm] = useState({
    origin: "Chicago, IL",
    destination: "St. Louis, MO",
    departure: defaultDeparture(),
    loadWeight: 35000,
    interval: 25,
  });
  const [result, setResult] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [showHeatmap, setShowHeatmap] = useState(false);
  const [hourOffset, setHourOffset] = useState(0);
  const [heatmap, setHeatmap] = useState(null);
  const [heatmapLoading, setHeatmapLoading] = useState(false);
  const heatmapTimer = useRef(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await analyzeRoutes({
        origin: form.origin,
        destination: form.destination,
        departure_time: new Date(form.departure).toISOString(),
        load_weight_lb: Number(form.loadWeight),
        checkpoint_interval_miles: Number(form.interval),
      });
      setResult(data);
      setSelectedRouteId(data.recommended_route_id);
      setHeatmap(null);
      setHourOffset(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const points = useMemo(
    () => (result ? corridorPoints(result.routes) : []),
    [result]
  );

  const loadHeatmap = useCallback(
    async (offset) => {
      if (!result || !points.length) return;
      setHeatmapLoading(true);
      try {
        const data = await fetchHeatmap({
          points,
          departure: result.departure_time,
          hourOffset: offset,
          loadWeightLb: result.load_weight_lb,
        });
        setHeatmap(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setHeatmapLoading(false);
      }
    },
    [result, points]
  );

  // Fetch heatmap data when enabled or when the slider moves (debounced
  // so dragging the slider does not spam the weather API; the backend
  // also caches forecasts per coordinate).
  useEffect(() => {
    if (!showHeatmap || !result) return;
    clearTimeout(heatmapTimer.current);
    heatmapTimer.current = setTimeout(() => loadHeatmap(hourOffset), 300);
    return () => clearTimeout(heatmapTimer.current);
  }, [showHeatmap, hourOffset, result, loadHeatmap]);

  return (
    <div className="app">
      <header className="app-header">
        <h1>Weather-Aware Truck Routing</h1>
        <p>
          Compare routes by forecast weather risk at the truck&apos;s
          estimated arrival time at every checkpoint.
        </p>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <TripForm
            form={form}
            onChange={setForm}
            onSubmit={handleSubmit}
            loading={loading}
          />
          {error && <div className="error-banner">{error}</div>}
          {result && (
            <RouteCards
              routes={result.routes}
              selectedId={selectedRouteId}
              onSelect={setSelectedRouteId}
            />
          )}
          {!result && !error && (
            <div className="empty-state">
              Enter a trip and press <strong>Analyze routes</strong> to see
              three route options with checkpoint weather risk, a
              recommendation, and a 0–48 hour corridor heatmap.
            </div>
          )}
        </aside>

        <main className="map-wrap">
          <MapView
            result={result}
            selectedRouteId={selectedRouteId}
            heatmapCells={heatmap?.cells}
            showHeatmap={showHeatmap}
          />
          <HeatmapControls
            enabled={showHeatmap}
            onToggle={setShowHeatmap}
            hourOffset={hourOffset}
            onHourChange={setHourOffset}
            validAt={heatmap?.valid_at}
            loading={heatmapLoading}
            disabled={!result}
          />
        </main>
      </div>
    </div>
  );
}
