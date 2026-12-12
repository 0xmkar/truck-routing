import { describe, expect, it } from "vitest";
import { currentLocalDeparture, toAwareIso } from "./departure.ts";

describe("currentLocalDeparture", () => {
  it("formats the browser's local clock for the departure field", () => {
    const now = new Date(2026, 5, 2, 9, 30);
    expect(currentLocalDeparture(now)).toBe("2026-06-02T09:30");
  });
});

describe("toAwareIso", () => {
  it("keeps the local departure instant and adds the browser offset", () => {
    const local = "2026-06-02T09:30";
    const iso = toAwareIso(local);

    expect(iso.startsWith("2026-06-02T09:30:00")).toBe(true);
    expect(new Date(iso).getTime()).toBe(new Date(`${local}:00`).getTime());
  });
});
