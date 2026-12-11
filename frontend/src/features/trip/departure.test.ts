import { describe, expect, it } from "vitest";
import { toAwareIso } from "./departure.ts";

describe("toAwareIso", () => {
  it("keeps the local departure instant and adds the browser offset", () => {
    const local = "2026-06-02T09:30";
    const iso = toAwareIso(local);

    expect(iso.startsWith("2026-06-02T09:30:00")).toBe(true);
    expect(new Date(iso).getTime()).toBe(new Date(`${local}:00`).getTime());
  });
});
