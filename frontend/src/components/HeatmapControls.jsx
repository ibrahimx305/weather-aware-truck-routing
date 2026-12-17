import { RISK_COLORS, formatDateTime } from "../utils";

/** Heatmap toggle + 0-48h forecast slider, overlaid on the map. */
export default function HeatmapControls({
  enabled,
  onToggle,
  hourOffset,
  onHourChange,
  validAt,
  loading,
  disabled,
}) {
  return (
    <div className="heatmap-controls">
      <label className="heatmap-toggle">
        <input
          type="checkbox"
          checked={enabled}
          disabled={disabled}
          onChange={(e) => onToggle(e.target.checked)}
        />
        Weather heatmap
      </label>
      {enabled && (
        <>
          <input
            type="range"
            min="0"
            max="48"
            step="1"
            value={hourOffset}
            onChange={(e) => onHourChange(Number(e.target.value))}
            aria-label="Forecast hour offset"
          />
          <div className="heatmap-meta">
            <span>+{hourOffset}h from departure</span>
            <span>
              {loading
                ? "Updating…"
                : validAt
                  ? formatDateTime(validAt)
                  : ""}
            </span>
          </div>
          <div className="heatmap-legend">
            {Object.entries(RISK_COLORS).map(([level, color]) => (
              <span key={level}>
                <i style={{ background: color }} />
                {level}
              </span>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
