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
  const ordered = trip.routes
    .map((route, index) => ({ route, index }))
    .sort((left, right) => {
      if (left.index === trip.recommended_route) {
        return -1;
      }
      if (right.index === trip.recommended_route) {
        return 1;
      }
      return left.index - right.index;
    });

  return (
    <section aria-label="Route options" className="flex flex-col gap-3">
      {ordered.map(({ route, index }) => {
        const recommended = index === trip.recommended_route;
        const selected = index === selectedIndex;
        const arrival = route.checkpoints.at(-1)?.arrival;
        const name = recommended ? `Route ${index + 1}, recommended` : `Route ${index + 1}`;
        const bands = BANDS.filter(([key]) => route.summary[key] > 0);
        const onlyLow = bands.length === 1 && bands[0][0] === "low_mi";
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
            <span className="mt-3 grid grid-cols-2 gap-3 text-base">
              <span>
                <span className="block text-xs font-medium text-slate-600">Distance</span>
                {formatMiles(route.distance_mi)}
              </span>
              <span>
                <span className="block text-xs font-medium text-slate-600">Drive time</span>
                {formatDuration(route.duration_s)}
              </span>
              <span>
                <span className="block text-xs font-medium text-slate-600">Average risk</span>
                {formatAverage(route.summary.average_risk)}
              </span>
              <span>
                <span className="block text-xs font-medium text-slate-600">Sampled</span>
                Every {route.spacing_mi} mi
              </span>
              {arrival ? (
                <span className="col-span-2">
                  <span className="block text-xs font-medium text-slate-600">Arrives</span>
                  <time dateTime={arrival}>{formatArrival(arrival)}</time>
                </span>
              ) : null}
            </span>
            <span className="mt-3 block text-sm text-slate-600">
              Gusts are shown in the popup and do not change the rating.
            </span>
            {selected ? (
              <span className="mt-3 flex flex-col gap-1 text-sm text-slate-700">
                {route.checkpoints.map((checkpoint) => (
                  <span key={`${checkpoint.distance_mi}-${checkpoint.arrival}`}>
                    {formatMiles(checkpoint.distance_mi)} · {formatArrival(checkpoint.arrival)} ·{" "}
                    {riskLabel(checkpoint.risk)}
                  </span>
                ))}
              </span>
            ) : null}
            {onlyLow ? (
              <span className="mt-3 block text-sm text-slate-700">Low the whole way</span>
            ) : (
              <span className="mt-3 flex flex-wrap gap-2 text-sm text-slate-700">
                {bands.map(([key, label]) => (
                  <span key={key} className="rounded-full bg-slate-100 px-2 py-1">
                    {label} {formatMiles(route.summary[key])}
                  </span>
                ))}
              </span>
            )}
          </button>
        );
      })}
    </section>
  );
}

function formatAverage(value: number | null): string {
  if (value === null) {
    return "Unknown";
  }
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 });
}

function riskLabel(risk: string): string {
  switch (risk) {
    case "low":
      return "Low";
    case "moderate":
      return "Moderate";
    case "high":
      return "High";
    case "severe":
      return "Severe";
    case "no-travel":
      return "No travel";
    case "unknown":
      return "Unknown";
    default:
      return risk;
  }
}
