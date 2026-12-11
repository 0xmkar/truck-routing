import { afterEach, describe, expect, it, vi } from "vitest";
import { createCorridor, createTrip } from "./trip.ts";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("createTrip", () => {
  it("posts JSON to the trip URL", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ recommended_route: 0, routes: [] }));
    vi.stubGlobal("fetch", fetchMock);

    await createTrip({
      origin: "Chicago, IL",
      destination: "Denver, CO",
      departure: "2026-06-02T09:30:00-05:00",
      load_weight_lb: 0,
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/trips/",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          origin: "Chicago, IL",
          destination: "Denver, CO",
          departure: "2026-06-02T09:30:00-05:00",
          load_weight_lb: 0,
        }),
      }),
    );
  });

  it("reads the API detail when the request fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "Origin could not be resolved." }, 400)),
    );

    await expect(
      createTrip({
        origin: "Nowhere",
        destination: "Denver, CO",
        departure: "2026-06-02T09:30:00-05:00",
        load_weight_lb: 0,
      }),
    ).rejects.toThrow("Origin could not be resolved.");
  });
});

describe("createCorridor", () => {
  it("posts the selected checkpoints", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        origin_offset_seconds: -18_000,
        hour_0: "2026-06-02T10:00:00-05:00",
        checkpoints: [],
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await createCorridor({
      departure: "2026-06-02T09:30:00-05:00",
      load_weight_lb: 12000,
      checkpoints: [{ latitude: 41.88, longitude: -87.63 }],
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/corridors/",
      expect.objectContaining({ method: "POST" }),
    );
  });
});

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
