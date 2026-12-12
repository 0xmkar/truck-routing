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

  const label = pending
    ? "Loading forecast"
    : corridor
      ? forecastClock(corridor.hour_0, corridor.origin_offset_seconds, hour)
      : "Forecast unavailable";

  return (
    <div className="rounded-md border border-slate-200 bg-white/95 px-2 py-1.5 shadow-sm">
      <div className="flex items-baseline justify-between gap-2">
        <label className="text-xs font-medium" htmlFor="forecast-hour">
          Weather on this route
        </label>
        <p className="text-xs text-slate-600" id="forecast-hour-value">
          {label}
        </p>
      </div>
      <div className="mt-1 flex items-center gap-2">
        <span className="text-[11px] font-medium text-slate-600">Departure</span>
        <input
          id="forecast-hour"
          className="h-6 w-full cursor-pointer disabled:cursor-not-allowed"
          type="range"
          min={0}
          max={48}
          step={1}
          value={hour}
          disabled={pending || !corridor}
          aria-label="Weather on this route"
          aria-valuetext={label}
          onChange={(event) => {
            const next = Number(event.target.value);
            setHour(next);
            onHour(next);
          }}
        />
        <span className="text-[11px] font-medium text-slate-600">+48h</span>
      </div>
    </div>
  );
}
