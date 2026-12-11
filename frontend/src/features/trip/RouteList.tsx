import type { Trip } from "../../integrations/api/trip.ts";
import { formatArrival, formatDuration, formatMiles } from "./format.ts";

const BANDS = [
  ["no_travel_mi", "No travel"],
  ["severe_mi", "Severe"],
  ["high_mi", "High"],
  ["moderate_mi", "Moderate"],
  ["low_mi", "Low"],
  ["unknown_mi", "Unknown"],
] as const;

type RouteListProps = {
  trip: Trip;
  selectedIndex: number;
  onSelect: (index: number) => void;
};

export function RouteList({ trip, selectedIndex, onSelect }: RouteListProps) {
  return (
    <section aria-label="Route options" className="flex flex-col gap-3">
      {trip.routes.map((route, index) => {
        const recommended = index === trip.recommended_route;
        const selected = index === selectedIndex;
        const arrival = route.checkpoints.at(-1)?.arrival;
        const name = recommended ? `Route ${index + 1}, recommended` : `Route ${index + 1}`;
        return (
          <button
            key={name}
            type="button"
            aria-pressed={selected}
            aria-label={name}
            onClick={() => onSelect(index)}
            className={`cursor-pointer rounded-lg border bg-white p-4 text-left transition-colors duration-200 ${
              selected ? "border-primary ring-2 ring-primary" : "border-slate-200 hover:border-slate-400"
            }`}
          >
            <span className="flex flex-wrap items-center gap-2">
              <span className="text-base font-semibold">Route {index + 1}</span>
              {recommended ? (
                <span className="rounded-full bg-primary px-2 py-0.5 text-xs font-semibold text-white">
                  Recommended
                </span>
              ) : null}
            </span>
            <span className="mt-3 grid grid-cols-2 gap-2 text-sm">
              <span>{formatMiles(route.distance_mi)}</span>
              <span>{formatDuration(route.duration_s)}</span>
              {arrival ? (
                <span className="col-span-2">
                  Arrives <time dateTime={arrival}>{formatArrival(arrival)}</time>
                </span>
              ) : null}
            </span>
            <span className="mt-3 flex flex-wrap gap-2 text-xs text-slate-700">
              {BANDS.map(([key, label]) => (
                <span key={key} className="rounded-full bg-slate-100 px-2 py-1">
                  {label} {formatMiles(route.summary[key])}
                </span>
              ))}
            </span>
          </button>
        );
      })}
    </section>
  );
}
