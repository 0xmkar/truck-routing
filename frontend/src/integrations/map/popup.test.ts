import { describe, expect, it } from "vitest";
import { checkpointPopupLines, sampleStride, type MapCheckpoint } from "./maplibre.ts";

const checkpoint: MapCheckpoint = {
  latitude: 41.88,
  longitude: -87.63,
  risk: "severe",
  distanceMi: 25,
  arrival: "2026-06-02T18:00:00-05:00",
};

describe("checkpointPopupLines", () => {
  it("shows the arrival without claiming the hour is missing", () => {
    const lines = checkpointPopupLines(checkpoint, null, undefined);

    expect(lines).toContain("Along route 25 mi");
    expect(lines.some((line) => line.startsWith("ETA "))).toBe(true);
    expect(lines).toContain("At arrival: Severe");
    expect(lines).not.toContain("No forecast for this hour.");
  });

  it("adds the slider hour and the combined liquid", () => {
    const lines = checkpointPopupLines(checkpoint, "+2h · Tue 5:00 PM", {
      risk: "high",
      held_from_h: null,
      wind_mph: 30,
      gust_mph: 40,
      rain_in: 0.2,
      showers_in: 0.2,
      snowfall_in: 0,
      temperature_f: 70,
    });

    expect(lines).toContain("At arrival: Severe");
    expect(lines).toContain("+2h · Tue 5:00 PM");
    expect(lines).toContain("This hour: High");
    expect(lines).toContain("Liquid 0.4 in/hr");
    expect(lines).toContain("Rain 0.2 in/hr");
    expect(lines).toContain("Showers 0.2 in/hr");
  });

  it("keeps the arrival when this hour has no forecast", () => {
    const lines = checkpointPopupLines(checkpoint, "+3h · Tue 6:00 PM", {
      risk: null,
      held_from_h: null,
      wind_mph: null,
      gust_mph: null,
      rain_in: null,
      showers_in: null,
      snowfall_in: null,
      temperature_f: null,
    });

    expect(lines).toContain("At arrival: Severe");
    expect(lines).toContain("No forecast for this hour.");
  });
});

describe("sampleStride", () => {
  it("keeps endpoints and ignores extra vertices", () => {
    const points: [number, number][] = [];
    for (let step = 0; step <= 40; step += 1) {
      points.push([40 + (step / 40) * (4 / 69), -88]);
    }

    const samples = sampleStride(points, 2);

    expect(points).toHaveLength(41);
    expect(samples.length).toBeGreaterThanOrEqual(3);
    expect(samples.length).toBeLessThanOrEqual(4);
    expect(samples[0]).toEqual(points[0]);
    expect(samples[samples.length - 1]).toEqual(points[40]);
  });
});
