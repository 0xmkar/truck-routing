import type { FeatureCollection } from "geojson";
import type { GeoJSONSource, Map, MapLayerMouseEvent, Marker } from "maplibre-gl";
import { forecastClock } from "./clock.ts";
import {
  QUIET_LINE,
  RECOMMENDED_CASING,
  RISK_COLORS,
  SELECTED_LINE,
} from "./colors.ts";

export type MapCheckpoint = {
  latitude: number;
  longitude: number;
  risk: string;
  distanceMi: number;
  arrival: string;
};

/** `line` pairs are `[latitude, longitude]`, matching the trip API. */
export type MapRoute = {
  recommended: boolean;
  line: [number, number][];
  checkpoints: MapCheckpoint[];
};

export type CorridorHour = {
  risk: string | null;
  held_from_h: number | null;
  wind_mph: number | null;
  gust_mph: number | null;
  rain_in: number | null;
  showers_in: number | null;
  snowfall_in: number | null;
  temperature_f: number | null;
};

/** Segments stay `[latitude, longitude]`. The map swaps them when it draws. */
export type CorridorPaint = {
  hour0: string;
  originOffsetSeconds: number;
  checkpoints: {
    latitude: number;
    longitude: number;
    segment: [number, number][];
    hours: CorridorHour[];
  }[];
};

export type RouteMapHandle = {
  setTrip: (routes: MapRoute[], selectedIndex: number) => void;
  setSelected: (selectedIndex: number) => void;
  setCorridor: (corridor: CorridorPaint | null) => void;
  setCorridorHour: (hour: number) => void;
  destroy: () => void;
};

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const WINDOW = 49;
const STRIDE_MI = 2;
const EARTH_RADIUS_MI = 3958.7613;
const HALO_RISKS = ["low", "moderate", "high", "severe", "no-travel"] as const;
type HaloRisk = (typeof HALO_RISKS)[number];
const HALO_WEIGHT: Record<HaloRisk, number> = {
  low: 0.35,
  moderate: 0.55,
  high: 0.75,
  severe: 0.9,
  "no-travel": 1,
};

type CorridorGeometry = {
  halo: FeatureCollection;
  road: FeatureCollection;
  haloRisks: string[][];
  roadRisks: string[][];
};
type LngLat = [number, number];

export async function createRouteMap(
  container: HTMLElement,
  styleUrl: string,
  onSelectRoute: (index: number) => void = () => {},
): Promise<RouteMapHandle> {
  const maplibre = await import("maplibre-gl");
  const workerUrl = (await import("maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url")).default;
  maplibre.setWorkerUrl(workerUrl);
  await import("maplibre-gl/dist/maplibre-gl.css");
  const map = new maplibre.Map({
    container,
    style: styleUrl,
    center: [-98.5, 39.5],
    zoom: 3,
  });
  const popup = new maplibre.Popup({
    closeButton: false,
    closeOnClick: false,
    offset: 12,
    className: "forecast-popup",
  });

  let ready = false;
  let routes: MapRoute[] = [];
  let selectedIndex = 0;
  let hasTrip = false;
  let frames: CorridorGeometry | null = null;
  let corridor: CorridorPaint | null = null;
  let corridorHour = 0;
  let openCheckpoint: number | null = null;
  const focusMarkers: Marker[] = [];

  const paintRoutes = (fit: boolean) => {
    setCollection(map, "routes", routeCollection(routes, selectedIndex));
    setCollection(map, "checkpoints", checkpointCollection(routes, selectedIndex));
    if (fit) {
      fitRoutes(map, maplibre.LngLatBounds, routes);
    }
  };

  const paintCorridor = () => {
    if (frames) {
      colorCorridorHour(frames, corridorHour);
    }
    setCollection(map, "corridor-halo", frames?.halo ?? EMPTY);
    setCollection(map, "corridor-road", frames?.road ?? EMPTY);
    refreshPopup();
  };

  const showPopup = (routeIndex: number, checkpointIndex: number, lngLat: LngLat) => {
    if (routeIndex !== selectedIndex) {
      hidePopup();
      return;
    }
    openCheckpoint = checkpointIndex;
    popup.setLngLat(lngLat).setDOMContent(popupContent()).addTo(map);
  };

  const hidePopup = () => {
    openCheckpoint = null;
    popup.remove();
  };

  const refreshPopup = () => {
    if (openCheckpoint === null) {
      return;
    }
    const checkpoint = routes[selectedIndex]?.checkpoints[openCheckpoint];
    if (!checkpoint) {
      hidePopup();
      return;
    }
    popup
      .setLngLat([checkpoint.longitude, checkpoint.latitude])
      .setDOMContent(popupContent())
      .addTo(map);
  };

  const popupContent = () => {
    const root = document.createElement("div");
    const checkpoint = routes[selectedIndex]?.checkpoints[openCheckpoint ?? -1];
    const hourLabel = corridor
      ? forecastClock(corridor.hour0, corridor.originOffsetSeconds, corridorHour)
      : null;
    const hour = corridor
      ? corridor.checkpoints[openCheckpoint ?? -1]?.hours[corridorHour]
      : undefined;
    for (const line of checkpointPopupLines(checkpoint, hourLabel, hour)) {
      const row = document.createElement("p");
      row.textContent = line;
      root.append(row);
    }
    return root;
  };

  const syncMarkers = () => {
    for (const marker of focusMarkers) {
      marker.remove();
    }
    focusMarkers.length = 0;
    const route = routes[selectedIndex];
    if (!route) {
      return;
    }
    route.checkpoints.forEach((checkpoint, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "checkpoint-focus";
      button.setAttribute("aria-label", `Checkpoint ${index + 1} forecast`);
      const lngLat: LngLat = [checkpoint.longitude, checkpoint.latitude];
      button.addEventListener("focus", () => showPopup(selectedIndex, index, lngLat));
      button.addEventListener("blur", hidePopup);
      button.addEventListener("mouseenter", () => showPopup(selectedIndex, index, lngLat));
      button.addEventListener("mouseleave", hidePopup);
      focusMarkers.push(
        new maplibre.Marker({ element: button, anchor: "center" }).setLngLat(lngLat).addTo(map),
      );
    });
  };

  const storeCorridor = (next: CorridorPaint | null) => {
    corridor = next;
    corridorHour = 0;
    frames = next ? buildCorridorGeometry(next) : null;
    if (ready) {
      paintCorridor();
    }
  };

  map.on("load", () => {
    map.addSource("routes", { type: "geojson", data: EMPTY });
    map.addLayer({
      id: "route-casing",
      type: "line",
      source: "routes",
      filter: ["==", ["get", "recommended"], true],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": RECOMMENDED_CASING, "line-width": 12 },
    });
    map.addLayer({
      id: "route-unselected",
      type: "line",
      source: "routes",
      filter: ["!=", ["get", "selected"], true],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": QUIET_LINE, "line-width": 2.5 },
    });
    map.addSource("corridor-halo", { type: "geojson", data: EMPTY });
    for (const risk of HALO_RISKS) {
      map.addLayer({
        id: `corridor-halo-${risk}`,
        type: "heatmap",
        source: "corridor-halo",
        filter: ["==", ["get", "risk"], risk],
        paint: {
          "heatmap-weight": ["get", "weight"],
          "heatmap-intensity": 1,
          "heatmap-radius": [
            "interpolate",
            ["linear"],
            ["zoom"],
            4,
            12,
            8,
            24,
            12,
            40,
          ],
          "heatmap-opacity": 0.9,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            riskRgba(risk, 0),
            1,
            riskRgba(risk, 0.85),
          ],
        },
      });
    }
    map.addLayer({
      id: "route-selected",
      type: "line",
      source: "routes",
      filter: ["==", ["get", "selected"], true],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": SELECTED_LINE, "line-width": 5 },
    });
    map.addSource("corridor-road", { type: "geojson", data: EMPTY });
    map.addLayer({
      id: "corridor-road",
      type: "line",
      source: "corridor-road",
      filter: ["!=", ["get", "color"], ""],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": ["get", "color"], "line-width": 6 },
    });
    map.addLayer({
      id: "route-selected-edge",
      type: "line",
      source: "routes",
      filter: ["==", ["get", "selected"], true],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": SELECTED_LINE,
        "line-gap-width": 6,
        "line-width": 3,
      },
    });
    map.addSource("checkpoints", { type: "geojson", data: EMPTY });
    map.addLayer({
      id: "checkpoint-circles",
      type: "circle",
      source: "checkpoints",
      paint: {
        "circle-radius": 6,
        "circle-color": [
          "match",
          ["get", "risk"],
          "low",
          RISK_COLORS.low,
          "moderate",
          RISK_COLORS.moderate,
          "high",
          RISK_COLORS.high,
          "severe",
          RISK_COLORS.severe,
          "no-travel",
          RISK_COLORS["no-travel"],
          RISK_COLORS.unknown,
        ],
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2,
      },
    });
    const selectRoute = (event: MapLayerMouseEvent) => {
      const index = Number(event.features?.[0]?.properties?.routeIndex);
      if (!Number.isInteger(index) || index === selectedIndex) {
        return;
      }
      onSelectRoute(index);
    };
    map.on("click", "route-unselected", selectRoute);
    map.on("click", "route-casing", selectRoute);
    for (const layer of ["route-unselected", "route-casing"] as const) {
      map.on("mouseenter", layer, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", layer, () => {
        map.getCanvas().style.cursor = "";
      });
    }
    map.on("mousemove", "checkpoint-circles", (event) => {
      const feature = event.features?.[0];
      if (!feature || feature.geometry.type !== "Point") {
        return;
      }
      const routeIndex = Number(feature.properties?.routeIndex);
      const checkpointIndex = Number(feature.properties?.checkpointIndex);
      showPopup(routeIndex, checkpointIndex, feature.geometry.coordinates as LngLat);
    });
    map.on("mouseleave", "checkpoint-circles", hidePopup);
    map.on("mouseenter", "checkpoint-circles", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "checkpoint-circles", () => {
      map.getCanvas().style.cursor = "";
    });
    ready = true;
    map.resize();
    if (hasTrip) {
      paintRoutes(true);
      syncMarkers();
      paintCorridor();
    }
  });

  return {
    setTrip(nextRoutes, index) {
      routes = nextRoutes;
      selectedIndex = index;
      hasTrip = true;
      hidePopup();
      if (ready) {
        paintRoutes(true);
        syncMarkers();
      }
    },
    setSelected(index) {
      selectedIndex = index;
      hidePopup();
      if (ready && hasTrip) {
        paintRoutes(false);
        syncMarkers();
      }
    },
    setCorridor(next) {
      storeCorridor(next);
    },
    setCorridorHour(hour) {
      const next = Math.max(0, Math.min(WINDOW - 1, hour));
      if (next === corridorHour) {
        return;
      }
      corridorHour = next;
      if (ready) {
        paintCorridor();
      }
    },
    destroy() {
      hidePopup();
      for (const marker of focusMarkers) {
        marker.remove();
      }
      map.remove();
    },
  };
}

function setCollection(map: Map, id: string, data: FeatureCollection) {
  const source = map.getSource(id);
  if (source?.type === "geojson") {
    (source as GeoJSONSource).setData(data);
  }
}

function routeCollection(routes: MapRoute[], selectedIndex: number): FeatureCollection {
  return {
    type: "FeatureCollection",
    features: routes.flatMap((route, index) => {
      if (route.line.length < 2) {
        return [];
      }
      return [
        {
          type: "Feature" as const,
          properties: {
            recommended: route.recommended,
            selected: index === selectedIndex,
            routeIndex: index,
          },
          geometry: {
            type: "LineString" as const,
            coordinates: route.line.map(latitudeLongitude),
          },
        },
      ];
    }),
  };
}

function checkpointCollection(routes: MapRoute[], selectedIndex: number): FeatureCollection {
  const route = routes[selectedIndex];
  if (!route) {
    return EMPTY;
  }
  return {
    type: "FeatureCollection",
    features: route.checkpoints.map((checkpoint, checkpointIndex) => ({
      type: "Feature" as const,
      properties: {
        risk: checkpoint.risk,
        routeIndex: selectedIndex,
        checkpointIndex,
      },
      geometry: {
        type: "Point" as const,
        coordinates: [checkpoint.longitude, checkpoint.latitude] as [number, number],
      },
    })),
  };
}

export function buildCorridorGeometry(corridor: CorridorPaint): CorridorGeometry {
  const halo: FeatureCollection = { type: "FeatureCollection", features: [] };
  const road: FeatureCollection = { type: "FeatureCollection", features: [] };
  const haloRisks: string[][] = [];
  const roadRisks: string[][] = [];
  for (const checkpoint of corridor.checkpoints) {
    const risks = Array.from(
      { length: WINDOW },
      (_, hour) => checkpoint.hours[hour]?.risk ?? "",
    );
    for (const coordinates of haloCoordinates(checkpoint)) {
      halo.features.push({
        type: "Feature",
        properties: { risk: "", weight: 0 },
        geometry: { type: "Point", coordinates },
      });
      haloRisks.push(risks);
    }
    if (checkpoint.segment.length >= 2) {
      road.features.push({
        type: "Feature",
        properties: { color: "" },
        geometry: {
          type: "LineString",
          coordinates: checkpoint.segment.map(latitudeLongitude),
        },
      });
      roadRisks.push(risks);
    }
  }
  return { halo, road, haloRisks, roadRisks };
}

export function colorCorridorHour(geometry: CorridorGeometry, hour: number): void {
  geometry.halo.features.forEach((feature, index) => {
    const risk = geometry.haloRisks[index]?.[hour] ?? "";
    const halo = isHaloRisk(risk);
    feature.properties = { risk: halo ? risk : "", weight: halo ? HALO_WEIGHT[risk] : 0 };
  });
  geometry.road.features.forEach((feature, index) => {
    const risk = geometry.roadRisks[index]?.[hour] ?? "";
    const color = RISK_COLORS[risk as keyof typeof RISK_COLORS];
    feature.properties = { color: color && color !== RISK_COLORS.unknown ? color : "" };
  });
}

function isHaloRisk(risk: string): risk is HaloRisk {
  return (HALO_RISKS as readonly string[]).includes(risk);
}

function riskRgba(risk: HaloRisk, alpha: number): string {
  const hex = RISK_COLORS[risk];
  const red = Number.parseInt(hex.slice(1, 3), 16);
  const green = Number.parseInt(hex.slice(3, 5), 16);
  const blue = Number.parseInt(hex.slice(5, 7), 16);
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

function haloCoordinates(checkpoint: CorridorPaint["checkpoints"][number]): LngLat[] {
  if (checkpoint.segment.length >= 2) {
    return sampleStride(checkpoint.segment, STRIDE_MI).map(latitudeLongitude);
  }
  return [[checkpoint.longitude, checkpoint.latitude]];
}

export function sampleStride(points: [number, number][], strideMi: number): [number, number][] {
  const samples: [number, number][] = [points[0]];
  const cumulative = [0];
  for (let index = 1; index < points.length; index += 1) {
    cumulative.push(cumulative[index - 1] + haversineMi(points[index - 1], points[index]));
  }
  const total = cumulative[cumulative.length - 1];
  if (total > 0) {
    for (let marker = strideMi; marker < total; marker += strideMi) {
      samples.push(pointAtMiles(points, cumulative, marker));
    }
  }
  const end = points[points.length - 1];
  const last = samples[samples.length - 1];
  if (last[0] !== end[0] || last[1] !== end[1]) {
    samples.push(end);
  }
  return samples;
}

function pointAtMiles(
  points: [number, number][],
  cumulative: number[],
  miles: number,
): [number, number] {
  for (let index = 1; index < cumulative.length; index += 1) {
    if (cumulative[index] + 1e-9 < miles) {
      continue;
    }
    const span = cumulative[index] - cumulative[index - 1];
    const fraction = span <= 0 ? 0 : (miles - cumulative[index - 1]) / span;
    return interpolate(points[index - 1], points[index], fraction);
  }
  return points[points.length - 1];
}

function interpolate(
  start: [number, number],
  end: [number, number],
  fraction: number,
): [number, number] {
  return [start[0] + (end[0] - start[0]) * fraction, start[1] + (end[1] - start[1]) * fraction];
}

function haversineMi(start: [number, number], end: [number, number]): number {
  const lat1 = (start[0] * Math.PI) / 180;
  const lat2 = (end[0] * Math.PI) / 180;
  const dLat = lat2 - lat1;
  const dLon = ((end[1] - start[1]) * Math.PI) / 180;
  const half =
    Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_MI * Math.asin(Math.min(1, Math.sqrt(half)));
}

function latitudeLongitude(pair: [number, number]): [number, number] {
  return [pair[1], pair[0]];
}

function fitRoutes(
  map: Map,
  Bounds: typeof import("maplibre-gl").LngLatBounds,
  routes: MapRoute[],
) {
  const bounds = new Bounds();
  for (const route of routes) {
    for (const pair of route.line) {
      bounds.extend(latitudeLongitude(pair));
    }
  }
  if (bounds.isEmpty()) {
    return;
  }
  map.fitBounds(bounds, { padding: 48, maxZoom: 11, animate: false });
}

export function checkpointPopupLines(
  checkpoint: MapCheckpoint | undefined,
  hourLabel: string | null,
  hour: CorridorHour | undefined,
): string[] {
  const lines: string[] = [];
  if (checkpoint) {
    lines.push(`Along route ${formatPopupMiles(checkpoint.distanceMi)}`);
    lines.push(`ETA ${formatPopupArrival(checkpoint.arrival)}`);
    lines.push(`At arrival: ${riskName(checkpoint.risk)}`);
  }
  if (hourLabel === null) {
    return lines;
  }
  lines.push(hourLabel);
  if (!hour || (hour.risk === null && hour.held_from_h === null)) {
    lines.push("No forecast for this hour.");
    return lines;
  }
  if (hour.held_from_h !== null) {
    lines.push(`Carried forward from +${hour.held_from_h}h`);
  }
  lines.push(`This hour: ${riskName(hour.risk)}`);
  lines.push(...readingLines(hour));
  return lines;
}

function riskName(risk: string | null): string {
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
      return "Risk —";
  }
}

function readingLines(hour: CorridorHour): string[] {
  return [
    `Sustained wind ${measure(hour.wind_mph, "mph")}`,
    `Gust ${measure(hour.gust_mph, "mph")}`,
    `Liquid ${measure(combinedLiquid(hour), "in/hr")}`,
    `Rain ${measure(hour.rain_in, "in/hr")}`,
    `Showers ${measure(hour.showers_in, "in/hr")}`,
    `Snow ${measure(hour.snowfall_in, "in/hr")}`,
    `Temperature ${measure(hour.temperature_f, "°F")}`,
  ];
}

function combinedLiquid(hour: CorridorHour): number | null {
  if (hour.rain_in === null && hour.showers_in === null) {
    return null;
  }
  return (hour.rain_in ?? 0) + (hour.showers_in ?? 0);
}

function formatPopupMiles(miles: number): string {
  return `${miles.toLocaleString(undefined, { maximumFractionDigits: 1 })} mi`;
}

function formatPopupArrival(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function measure(value: number | null, unit: string): string {
  if (value === null || Number.isNaN(value)) {
    return "—";
  }
  const rounded = Math.round(value * 100) / 100;
  return `${rounded} ${unit}`;
}
