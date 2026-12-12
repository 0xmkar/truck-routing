import { requestJson } from "./http.ts";

export type PlaceSuggestion = {
  label: string;
  latitude: number;
  longitude: number;
};

export type TripPlace =
  | string
  | {
      label: string;
      latitude: number;
      longitude: number;
    };

export type TripRequest = {
  origin: TripPlace;
  destination: TripPlace;
  departure: string;
  load_weight_lb: number;
};

export type RiskSummary = {
  no_travel_mi: number;
  severe_mi: number;
  high_mi: number;
  moderate_mi: number;
  low_mi: number;
  unknown_mi: number;
  average_risk: number | null;
};

export type TripCheckpoint = {
  latitude: number;
  longitude: number;
  distance_mi: number;
  arrival: string;
  miles: number;
  risk: string;
  wind_mph: number | null;
  rain_in: number | null;
  snow_in: number | null;
  segment: [number, number][];
};

export type TripRoute = {
  distance_mi: number;
  duration_s: number;
  spacing_mi: number;
  geometry: [number, number][];
  summary: RiskSummary;
  checkpoints: TripCheckpoint[];
};

export type Trip = {
  origin: PlaceSuggestion;
  destination: PlaceSuggestion;
  departure: string;
  load_weight_lb: number;
  recommended_route: number;
  routes: TripRoute[];
};

export type CorridorHour = {
  offset_h: number;
  risk: string | null;
  held_from_h: number | null;
  wind_mph: number | null;
  gust_mph: number | null;
  rain_in: number | null;
  showers_in: number | null;
  snowfall_in: number | null;
  temperature_f: number | null;
};

export type Corridor = {
  origin_offset_seconds: number;
  hour_0: string;
  checkpoints: { hours: CorridorHour[] }[];
};

export type CorridorRequest = {
  departure: string;
  load_weight_lb: number;
  checkpoints: { latitude: number; longitude: number }[];
};

export type TripClient = {
  createTrip: (input: TripRequest) => Promise<Trip>;
  suggestPlaces: (query: string, signal?: AbortSignal) => Promise<PlaceSuggestion[]>;
  createCorridor: (
    input: CorridorRequest,
    signal?: AbortSignal,
  ) => Promise<Corridor>;
};

export function createTrip(input: TripRequest): Promise<Trip> {
  return requestJson<Trip>("/api/v1/trips/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function suggestPlaces(
  query: string,
  signal?: AbortSignal,
): Promise<PlaceSuggestion[]> {
  const path = `/api/v1/places/?q=${encodeURIComponent(query)}`;
  return requestJson<PlaceSuggestion[]>(path, { signal });
}

export function createCorridor(
  input: CorridorRequest,
  signal?: AbortSignal,
): Promise<Corridor> {
  return requestJson<Corridor>("/api/v1/corridors/", {
    method: "POST",
    body: JSON.stringify(input),
    signal,
  });
}

export const tripClient: TripClient = { createTrip, suggestPlaces, createCorridor };
