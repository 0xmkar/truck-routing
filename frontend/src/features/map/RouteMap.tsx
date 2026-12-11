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
  trip: Trip;
  selectedIndex: number;
  corridor: Corridor | null;
  corridorPending: boolean;
};

export function RouteMap({ trip, selectedIndex, corridor, corridorPending }: RouteMapProps) {
  const styleUrl = maptilerStyleUrl();
  const containerRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<RouteMapHandle | null>(null);
  const appliedTrip = useRef<Trip | null>(null);
  const [ready, setReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    if (!styleUrl || !containerRef.current) {
      return;
    }
    let cancelled = false;
    createRouteMap(containerRef.current, styleUrl)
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
    if (!ready || !handle) {
      return;
    }
    if (appliedTrip.current !== trip) {
      appliedTrip.current = trip;
      handle.setTrip(toMapRoutes(trip), selectedIndex);
    } else {
      handle.setSelected(selectedIndex);
    }
    handle.setCorridor(toCorridorPaint(trip, selectedIndex, corridor));
  }, [corridor, ready, selectedIndex, trip]);

  return (
    <div className="flex flex-col gap-3">
      {styleUrl ? (
        <div className="relative h-[50vh] min-h-80 overflow-hidden rounded-lg border border-slate-200 bg-white lg:h-[420px]">
          <div ref={containerRef} className="absolute inset-0" aria-label="Route map" role="region" />
          {mapError ? (
            <p className="absolute inset-0 flex items-center justify-center bg-white p-6 text-center" role="alert">
              {mapError}
            </p>
          ) : null}
          <ul className="absolute bottom-3 left-3 z-10 max-w-[calc(100%-1.5rem)] rounded-md bg-white/95 p-2 text-xs shadow-sm">
            {RISK_LEGEND.map((item) => (
              <li key={item.id} className="flex items-center gap-2 py-0.5">
                <span
                  className="size-2.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                  aria-hidden="true"
                />
                {item.label}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="flex h-[50vh] min-h-80 items-center justify-center rounded-lg border border-slate-200 bg-white p-6 text-center lg:h-[420px]">
          <p>MapTiler key is missing.</p>
        </div>
      )}
      <ForecastSlider
        corridor={corridor}
        pending={corridorPending}
        onHour={(hour) => handleRef.current?.setCorridorHour(hour)}
      />
      <p className="text-xs text-slate-600">
        The road and the halo follow the slider. The dots are the arrival risk that ranked the
        route.
      </p>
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
