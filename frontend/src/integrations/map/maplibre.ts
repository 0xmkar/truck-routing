import type { FeatureCollection } from "geojson";
import type { GeoJSONSource, Map, Marker } from "maplibre-gl";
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
const HEAT_WEIGHT: Record<string, number> = {
  low: 0.25,
  moderate: 0.45,
  high: 0.65,
  severe: 0.85,
  "no-travel": 1,
};

type Frame = { halo: FeatureCollection; road: FeatureCollection };
type LngLat = [number, number];

export async function createRouteMap(
  container: HTMLElement,
  styleUrl: string,
): Promise<RouteMapHandle> {
  const maplibre = await import("maplibre-gl");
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
  let frames: Frame[] | null = null;
  let corridor: CorridorPaint | null = null;
  let corridorHour = 0;
  let openCheckpoint: number | null = null;
  const focusMarkers: Marker[] = [];

  const paintRoutes = (fit: boolean) => {
    setCollection(map, "routes", routeCollection(routes, selectedIndex));
    setCollection(map, "checkpoints", checkpointCollection(routes));
    if (fit) {
      fitRoutes(map, maplibre.LngLatBounds, routes);
    }
  };

  const paintCorridor = () => {
    const frame = frames?.[corridorHour];
    setCollection(map, "corridor-halo", frame?.halo ?? EMPTY);
    setCollection(map, "corridor-road", frame?.road ?? EMPTY);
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
    const title = document.createElement("p");
    title.textContent = corridor
      ? forecastClock(corridor.hour0, corridor.originOffsetSeconds, corridorHour)
      : "Forecast";
    root.append(title);
    const hour = corridor?.checkpoints[openCheckpoint ?? -1]?.hours[corridorHour];
    if (!hour || (hour.risk === null && hour.held_from_h === null)) {
      const empty = document.createElement("p");
      empty.textContent = "No forecast for this hour.";
      root.append(empty);
      return root;
    }
    if (hour.held_from_h !== null) {
      const carried = document.createElement("p");
      carried.textContent = `Carried forward from +${hour.held_from_h}h`;
      root.append(carried);
    }
    const risk = document.createElement("p");
    risk.textContent = riskName(hour.risk);
    root.append(risk);
    for (const line of readingLines(hour)) {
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
    frames = next ? buildFrames(next) : null;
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
    map.addLayer({
      id: "corridor-halo",
      type: "heatmap",
      source: "corridor-halo",
      paint: {
        "heatmap-weight": ["get", "weight"],
        "heatmap-intensity": 1,
        "heatmap-radius": 36,
        "heatmap-opacity": 0.7,
        "heatmap-color": [
          "interpolate",
          ["linear"],
          ["heatmap-density"],
          0,
          "rgba(15, 118, 110, 0)",
          0.2,
          RISK_COLORS.low,
          0.45,
          RISK_COLORS.moderate,
          0.65,
          RISK_COLORS.high,
          0.85,
          RISK_COLORS.severe,
          1,
          RISK_COLORS["no-travel"],
        ],
      },
    });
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
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": ["get", "color"], "line-width": 6 },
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
      corridorHour = Math.max(0, Math.min(WINDOW - 1, hour));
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

function checkpointCollection(routes: MapRoute[]): FeatureCollection {
  return {
    type: "FeatureCollection",
    features: routes.flatMap((route, routeIndex) =>
      route.checkpoints.map((checkpoint, checkpointIndex) => ({
        type: "Feature" as const,
        properties: {
          risk: checkpoint.risk,
          routeIndex,
          checkpointIndex,
        },
        geometry: {
          type: "Point" as const,
          coordinates: [checkpoint.longitude, checkpoint.latitude] as [number, number],
        },
      })),
    ),
  };
}

function buildFrames(corridor: CorridorPaint): Frame[] {
  return Array.from({ length: WINDOW }, (_, hour) => ({
    halo: {
      type: "FeatureCollection",
      features: corridor.checkpoints.flatMap((checkpoint) => {
        const weight = HEAT_WEIGHT[checkpoint.hours[hour]?.risk ?? ""];
        if (weight === undefined) {
          return [];
        }
        return [
          {
            type: "Feature" as const,
            properties: { weight },
            geometry: {
              type: "Point" as const,
              coordinates: [checkpoint.longitude, checkpoint.latitude] as [number, number],
            },
          },
        ];
      }),
    },
    road: {
      type: "FeatureCollection",
      features: corridor.checkpoints.flatMap((checkpoint) => {
        const risk = checkpoint.hours[hour]?.risk;
        const color = risk ? RISK_COLORS[risk as keyof typeof RISK_COLORS] : undefined;
        if (!color || color === RISK_COLORS.unknown || checkpoint.segment.length < 2) {
          return [];
        }
        return [
          {
            type: "Feature" as const,
            properties: { color },
            geometry: {
              type: "LineString" as const,
              coordinates: checkpoint.segment.map(latitudeLongitude),
            },
          },
        ];
      }),
    },
  }));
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
    default:
      return "Risk —";
  }
}

function readingLines(hour: CorridorHour): string[] {
  return [
    `Sustained wind ${measure(hour.wind_mph, "mph")}`,
    `Gust ${measure(hour.gust_mph, "mph")}`,
    `Rain ${measure(hour.rain_in, "in/hr")}`,
    `Showers ${measure(hour.showers_in, "in/hr")}`,
    `Snow ${measure(hour.snowfall_in, "in/hr")}`,
    `Temperature ${measure(hour.temperature_f, "°F")}`,
  ];
}

function measure(value: number | null, unit: string): string {
  if (value === null || Number.isNaN(value)) {
    return "—";
  }
  const rounded = Math.round(value * 100) / 100;
  return `${rounded} ${unit}`;
}
