import { describe, expect, it } from "vitest";
import { forecastClock } from "./clock.ts";

describe("forecastClock", () => {
  it("labels the hour in the departure offset", () => {
    const hour0 = "2026-06-02T10:00:00-05:00";

    expect(forecastClock(hour0, -18_000, 0)).toBe("+0h · Tue 10:00 AM");
    expect(forecastClock(hour0, -18_000, 12)).toBe("+12h · Tue 10:00 PM");
  });
});
