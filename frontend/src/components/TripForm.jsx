import { useEffect, useRef, useState } from "react";
import { fetchSuggestions } from "../api";

/** Text input with debounced place suggestions from the geocode API. */
function PlaceInput({ label, value, onChange, placeholder }) {
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const handleChange = (e) => {
    const text = e.target.value;
    onChange(text);
    clearTimeout(timer.current);
    if (text.trim().length < 3) {
      setSuggestions([]);
      return;
    }
    timer.current = setTimeout(async () => {
      try {
        const { results } = await fetchSuggestions(text);
        setSuggestions(results);
        setOpen(true);
      } catch {
        setSuggestions([]);
      }
    }, 350);
  };

  return (
    <label className="field">
      <span>{label}</span>
      <div className="place-input">
        <input
          value={value}
          onChange={handleChange}
          onFocus={() => suggestions.length && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          placeholder={placeholder}
          required
        />
        {open && suggestions.length > 0 && (
          <ul className="suggestions">
            {suggestions.map((s) => (
              <li
                key={`${s.lat}-${s.lng}`}
                onMouseDown={() => {
                  onChange(s.name.split(",").slice(0, 2).join(","));
                  setOpen(false);
                }}
              >
                {s.name}
              </li>
            ))}
          </ul>
        )}
      </div>
    </label>
  );
}

export default function TripForm({ form, onChange, onSubmit, loading }) {
  const set = (key) => (e) =>
    onChange({ ...form, [key]: e.target ? e.target.value : e });

  return (
    <form className="trip-form" onSubmit={onSubmit}>
      <PlaceInput
        label="Origin"
        value={form.origin}
        onChange={(v) => onChange({ ...form, origin: v })}
        placeholder="e.g. Chicago, IL"
      />
      <PlaceInput
        label="Destination"
        value={form.destination}
        onChange={(v) => onChange({ ...form, destination: v })}
        placeholder="e.g. St. Louis, MO"
      />
      <label className="field">
        <span>Departure date &amp; time</span>
        <input
          type="datetime-local"
          value={form.departure}
          onChange={set("departure")}
          required
        />
      </label>
      <div className="field-row">
        <label className="field">
          <span>Load weight (lb)</span>
          <input
            type="number"
            min="0"
            max="200000"
            step="500"
            value={form.loadWeight}
            onChange={set("loadWeight")}
            required
          />
        </label>
        <label className="field">
          <span>Checkpoint every</span>
          <select value={form.interval} onChange={set("interval")}>
            <option value={10}>10 miles</option>
            <option value={25}>25 miles</option>
            <option value={50}>50 miles</option>
          </select>
        </label>
      </div>
      <button type="submit" className="analyze-btn" disabled={loading}>
        {loading ? "Analyzing routes…" : "Analyze routes"}
      </button>
      <p className="form-note">
        Weather is sampled at each checkpoint at the truck&apos;s estimated
        arrival time. Risk accounts for wind, rain, snow and load weight.
      </p>
    </form>
  );
}
