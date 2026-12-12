import { useEffect, useRef, useState } from "react";
import type { Corridor, Trip } from "../../integrations/api/trip.ts";
import { RISK_LEGEND } from "../../integrations/map/colors.ts";
import {
  createRouteMap,
  type CorridorPaint,
  type MapRoute,
  type RouteMapHandle,
} from "../../integrations/map/maplibre.ts";
import { maptilerStyleUrl } from "../../integrations/map/maptiler.ts";
import { ForecastSlider } from "../forecast/ForecastSlider.tsx";

type RouteMapProps = {
  trip: Trip | null;
  selectedIndex: number;
  corridor: Corridor | null;
  corridorIndex: number | null;
  corridorPending: boolean;
  onSelect: (index: number) => void;
};

const MAP_FRAME = "relative h-full w-full overflow-hidden bg-white";

export function RouteMap({
  trip,
  selectedIndex,
  corridor,
  corridorIndex,
  corridorPending,
  onSelect,
}: RouteMapProps) {
  const styleUrl = maptilerStyleUrl();
  const containerRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<RouteMapHandle | null>(null);
  const appliedTrip = useRef<Trip | null>(null);
  const onSelectRef = useRef(onSelect);
  const [ready, setReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    onSelectRef.current = onSelect;
  });

  useEffect(() => {
    if (!styleUrl || !containerRef.current) {
      return;
    }
    let cancelled = false;
    createRouteMap(containerRef.current, styleUrl, (index) => onSelectRef.current(index))
      .then((handle) => {
        if (cancelled) {
          handle.destroy();
          return;
        }
        handleRef.current = handle;
        setReady(true);
      })
      .catch(() => {
        if (!cancelled) {
          setMapError("The map could not be loaded.");
        }
      });
    return () => {
      cancelled = true;
      handleRef.current?.destroy();
      handleRef.current = null;
      appliedTrip.current = null;
      setReady(false);
    };
  }, [styleUrl]);

  useEffect(() => {
    const handle = handleRef.current;
    if (!ready || !handle || !trip) {
      return;
    }
    if (appliedTrip.current !== trip) {
      appliedTrip.current = trip;
      handle.setTrip(toMapRoutes(trip), selectedIndex);
    } else {
      handle.setSelected(selectedIndex);
    }
    if (corridor && corridorIndex === selectedIndex) {
      handle.setCorridor(toCorridorPaint(trip, selectedIndex, corridor));
    } else if (!corridor) {
      handle.setCorridor(null);
    }
  }, [corridor, corridorIndex, ready, selectedIndex, trip]);

  return (
    <div className={MAP_FRAME}>
      {styleUrl ? (
        <>
          <div ref={containerRef} className="h-full w-full" aria-label="Route map" role="region" />
          {mapError ? (
            <p className="absolute inset-0 flex items-center justify-center bg-white p-6 text-center" role="alert">
              {mapError}
            </p>
          ) : null}
        </>
      ) : (
        <div className="flex h-full items-center justify-center p-6 text-center">
          <p>MapTiler key is missing.</p>
        </div>
      )}
      {trip ? (
        <>
          <div className="pointer-events-auto absolute bottom-8 right-2 z-10 w-fit rounded-md bg-white/95 p-1.5 text-right text-[11px] leading-tight shadow-sm">
            <p className="font-medium text-slate-600">Dots show weather at the truck's ETA</p>
            <ul className="mt-1 flex flex-col items-end">
              {RISK_LEGEND.map((item) => (
                <li key={item.id} className="flex items-center justify-end gap-1.5 py-px">
                  {item.label}
                  <span
                    className="size-1.5 shrink-0 rounded-full"
                    style={{ backgroundColor: item.color }}
                    aria-hidden="true"
                  />
                </li>
              ))}
            </ul>
          </div>
          <div className="pointer-events-auto absolute bottom-2 left-2 z-10 w-64 lg:left-[26rem] lg:w-72">
            <ForecastSlider
              corridor={corridor}
              pending={corridorPending}
              onHour={(hour) => handleRef.current?.setCorridorHour(hour)}
            />
          </div>
        </>
      ) : null}
    </div>
  );
}

function toMapRoutes(trip: Trip): MapRoute[] {
  return trip.routes.map((route, index) => ({
    recommended: index === trip.recommended_route,
    line: route.geometry,
    checkpoints: route.checkpoints.map((checkpoint) => ({
      latitude: checkpoint.latitude,
      longitude: checkpoint.longitude,
      risk: checkpoint.risk,
      distanceMi: checkpoint.distance_mi,
      arrival: checkpoint.arrival,
    })),
  }));
}

function toCorridorPaint(
  trip: Trip,
  selectedIndex: number,
  corridor: Corridor | null,
): CorridorPaint | null {
  if (!corridor) {
    return null;
  }
  const route = trip.routes[selectedIndex];
  if (!route) {
    return null;
  }
  return {
    hour0: corridor.hour_0,
    originOffsetSeconds: corridor.origin_offset_seconds,
    checkpoints: corridor.checkpoints.map((checkpoint, index) => ({
      latitude: route.checkpoints[index]?.latitude ?? 0,
      longitude: route.checkpoints[index]?.longitude ?? 0,
      segment: route.checkpoints[index]?.segment ?? [],
      hours: checkpoint.hours,
    })),
  };
}
