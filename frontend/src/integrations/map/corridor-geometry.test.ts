import { describe, expect, it } from "vitest";
import { RISK_COLORS } from "./colors.ts";
import {
  buildCorridorGeometry,
  colorCorridorHour,
  type CorridorHour,
  type CorridorPaint,
} from "./maplibre.ts";

function hour(risk: string | null): CorridorHour {
  return {
    risk,
    held_from_h: null,
    wind_mph: 10,
    gust_mph: 12,
    rain_in: 0.1,
    showers_in: 0.1,
    snowfall_in: 0,
    temperature_f: 70,
  };
}

describe("colorCorridorHour", () => {
  it("recolors the same coordinates when the hour changes", () => {
    const hours = Array.from({ length: 49 }, (_, index) =>
      hour(index === 0 ? "low" : index === 1 ? "unknown" : null),
    );
    const corridor: CorridorPaint = {
      hour0: "2026-06-01T15:00:00-05:00",
      originOffsetSeconds: -18_000,
      checkpoints: [
        {
          latitude: 41,
          longitude: -87,
          segment: [
            [41, -87],
            [41.05, -87],
          ],
          hours,
        },
      ],
    };

    const geometry = buildCorridorGeometry(corridor);
    const road = geometry.road.features[0];
    const coordinates = road?.geometry.type === "LineString" ? road.geometry.coordinates : null;
    const halo = geometry.halo.features[0];
    const haloCoordinates = halo?.geometry.type === "Point" ? halo.geometry.coordinates : null;

    colorCorridorHour(geometry, 0);

    expect(road?.properties).toEqual({ color: RISK_COLORS.low });
    expect(halo?.properties).toMatchObject({ risk: "low" });

    colorCorridorHour(geometry, 1);

    expect(road?.geometry.type === "LineString" ? road.geometry.coordinates : null).toBe(
      coordinates,
    );
    expect(halo?.geometry.type === "Point" ? halo.geometry.coordinates : null).toBe(haloCoordinates);
    expect(road?.properties).toEqual({ color: "" });
    expect(halo?.properties).toMatchObject({ risk: "" });
  });
});
