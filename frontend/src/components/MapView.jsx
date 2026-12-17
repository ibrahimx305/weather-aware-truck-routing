import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
import { RISK_COLORS, ROUTE_COLORS, formatDateTime } from "../utils";

L.Icon.Default.mergeOptions({
  iconUrl: markerIcon,
  iconRetinaUrl: markerIcon2x,
  shadowUrl: markerShadow,
});

const HEAT_GRADIENT = {
  0.0: "#22c55e",
  0.35: "#eab308",
  0.55: "#f97316",
  0.75: "#ef4444",
  1.0: "#7f1d1d",
};

/**
 * Leaflet map: route polylines (recommended emphasised), checkpoint
 * markers coloured by risk with detail popups, and an optional weather
 * heatmap layer driven by the forecast slider.
 */
export default function MapView({
  result,
  selectedRouteId,
  heatmapCells,
  showHeatmap,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layersRef = useRef({ routes: null, checkpoints: null, heat: null });

  // Create the map once.
  useEffect(() => {
    if (mapRef.current) return;
    const map = L.map(containerRef.current, { zoomControl: true }).setView(
      [39.5, -98.35],
      4
    );
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Draw routes + checkpoints whenever a new analysis arrives.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !result) return;

    for (const key of ["routes", "checkpoints"]) {
      if (layersRef.current[key]) {
        layersRef.current[key].remove();
        layersRef.current[key] = null;
      }
    }

    const routeGroup = L.layerGroup();
    const checkpointGroup = L.layerGroup();
    const bounds = L.latLngBounds([]);

    for (const route of result.routes) {
      const isRecommended = route.recommended;
      const isSelected = route.id === selectedRouteId;
      const line = L.polyline(route.geometry, {
        color: ROUTE_COLORS[route.id % ROUTE_COLORS.length],
        weight: isRecommended ? 6 : 4,
        opacity: isSelected || isRecommended ? 0.95 : 0.45,
      }).bindTooltip(
        `Route ${route.id + 1}${isRecommended ? " (recommended)" : ""} — ` +
          `${route.distance_miles} mi, worst risk ${route.summary.worst_risk}`
      );
      line.addTo(routeGroup);
      bounds.extend(line.getBounds());

      if (isSelected) {
        for (const cp of route.checkpoints) {
          L.circleMarker([cp.lat, cp.lng], {
            radius: 7,
            color: "#ffffff",
            weight: 2,
            fillColor: RISK_COLORS[cp.risk],
            fillOpacity: 0.95,
          })
            .bindPopup(
              `<strong>${cp.risk} risk</strong> at mile ${cp.distance_miles}<br/>` +
                `ETA ${formatDateTime(cp.eta)}<br/>` +
                `Wind ${cp.wind_mph} mph (gusts ${cp.gust_mph})<br/>` +
                `Rain ${cp.rain_in_hr} in/hr · Snow ${cp.snow_in_hr} in/hr`
            )
            .addTo(checkpointGroup);
        }
      }
    }

    // Origin / destination markers.
    for (const [place, label] of [
      [result.origin, "Origin"],
      [result.destination, "Destination"],
    ]) {
      L.marker([place.lat, place.lng])
        .bindPopup(`<strong>${label}</strong><br/>${place.name}`)
        .addTo(checkpointGroup);
    }

    routeGroup.addTo(map);
    checkpointGroup.addTo(map);
    layersRef.current.routes = routeGroup;
    layersRef.current.checkpoints = checkpointGroup;
    map.fitBounds(bounds.pad(0.08));
  }, [result, selectedRouteId]);

  // Heatmap layer follows the slider data / toggle.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (layersRef.current.heat) {
      layersRef.current.heat.remove();
      layersRef.current.heat = null;
    }
    if (showHeatmap && heatmapCells?.length) {
      const points = heatmapCells.map((c) => [c.lat, c.lng, Math.max(c.intensity, 0.08)]);
      layersRef.current.heat = L.heatLayer(points, {
        radius: 45,
        blur: 35,
        maxZoom: 10,
        gradient: HEAT_GRADIENT,
      }).addTo(map);
    }
  }, [heatmapCells, showHeatmap]);

  return <div ref={containerRef} className="map" />;
}
