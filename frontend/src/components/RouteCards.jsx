import { RISK_COLORS, ROUTE_COLORS, formatDateTime, formatDuration } from "../utils";

const RISK_ORDER = ["Low", "Moderate", "High", "Severe", "No Travel"];

function RiskBar({ milesByRisk, totalMiles }) {
  return (
    <div className="risk-bar" title="Miles by risk level">
      {RISK_ORDER.map((level) => {
        const miles = milesByRisk[level] || 0;
        if (!miles) return null;
        return (
          <div
            key={level}
            className="risk-bar-segment"
            style={{
              width: `${(miles / totalMiles) * 100}%`,
              background: RISK_COLORS[level],
            }}
            title={`${level}: ${miles} mi`}
          />
        );
      })}
    </div>
  );
}

export default function RouteCards({ routes, selectedId, onSelect }) {
  return (
    <div className="route-cards">
      {routes.map((route) => (
        <button
          key={route.id}
          type="button"
          className={`route-card ${route.id === selectedId ? "selected" : ""}`}
          onClick={() => onSelect(route.id)}
        >
          <div className="route-card-head">
            <span
              className="route-swatch"
              style={{ background: ROUTE_COLORS[route.id % ROUTE_COLORS.length] }}
            />
            <strong>Route {route.id + 1}</strong>
            {route.recommended && <span className="badge">Recommended</span>}
            <span
              className="worst-risk"
              style={{ color: RISK_COLORS[route.summary.worst_risk] }}
            >
              Worst: {route.summary.worst_risk}
            </span>
          </div>
          <div className="route-stats">
            <span>{route.distance_miles} mi</span>
            <span>{formatDuration(route.duration_seconds)}</span>
            <span>ETA {formatDateTime(route.eta)}</span>
            <span>Avg risk {route.summary.average_risk.toFixed(2)}</span>
          </div>
          <RiskBar
            milesByRisk={route.summary.miles_by_risk}
            totalMiles={route.distance_miles}
          />
          <div className="risk-miles">
            {RISK_ORDER.filter((l) => route.summary.miles_by_risk[l] > 0).map(
              (level) => (
                <span key={level}>
                  <i style={{ background: RISK_COLORS[level] }} />
                  {level} {route.summary.miles_by_risk[level]} mi
                </span>
              )
            )}
          </div>
        </button>
      ))}
      <p className="recommendation-note">
        Recommendation prefers fewest No Travel miles, then Severe, then
        High, then lowest average risk, then shortest travel time.
      </p>
    </div>
  );
}
