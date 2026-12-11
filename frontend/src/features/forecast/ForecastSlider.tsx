import { useState } from "react";
import type { Corridor } from "../../integrations/api/trip.ts";
import { forecastClock } from "../../integrations/map/clock.ts";

type ForecastSliderProps = {
  corridor: Corridor | null;
  pending: boolean;
  onHour: (hour: number) => void;
};

export function ForecastSlider({ corridor, pending, onHour }: ForecastSliderProps) {
  const [hour, setHour] = useState(0);
  const [source, setSource] = useState(corridor);
  if (source !== corridor) {
    setSource(corridor);
    setHour(0);
  }

  const label = corridor
    ? forecastClock(corridor.hour_0, corridor.origin_offset_seconds, hour)
    : pending
      ? "Loading forecast"
      : "Forecast unavailable";

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <label className="block text-sm font-medium" htmlFor="forecast-hour">
        Forecast hour
      </label>
      <p className="mt-1 text-sm" id="forecast-hour-value">
        {label}
      </p>
      <input
        id="forecast-hour"
        className="mt-2 w-full cursor-pointer disabled:cursor-not-allowed"
        type="range"
        min={0}
        max={48}
        step={1}
        value={hour}
        disabled={!corridor}
        aria-label="Forecast hour"
        aria-valuetext={label}
        onChange={(event) => {
          const next = Number(event.target.value);
          setHour(next);
          onHour(next);
        }}
      />
    </div>
  );
}
