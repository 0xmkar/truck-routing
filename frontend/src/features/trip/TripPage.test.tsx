import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { act } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Corridor, Trip, TripClient } from "../../integrations/api/trip.ts";
import { TripPage } from "./TripPage.tsx";

const trip: Trip = {
  origin: { label: "Chicago, IL", latitude: 41.88, longitude: -87.63 },
  destination: { label: "Denver, CO", latitude: 39.74, longitude: -104.99 },
  departure: "2026-06-02T09:30:00-05:00",
  load_weight_lb: 12000,
  recommended_route: 0,
  routes: [
    {
      distance_mi: 1005.2,
      duration_s: 40_000,
      spacing_mi: 50,
      geometry: [
        [41.88, -87.63],
        [39.74, -104.99],
      ],
      summary: {
        no_travel_mi: 0,
        severe_mi: 50,
        high_mi: 0,
        moderate_mi: 25,
        low_mi: 900,
        unknown_mi: 1,
        average_risk: 1.4,
      },
      checkpoints: [
        checkpoint("2026-06-02T09:30:00-05:00", "low"),
        checkpoint("2026-06-02T18:00:00-05:00", "severe"),
      ],
    },
    {
      distance_mi: 980,
      duration_s: 36_000,
      spacing_mi: 50,
      geometry: [
        [41.88, -87.63],
        [41, -95],
      ],
      summary: {
        no_travel_mi: 10,
        severe_mi: 0,
        high_mi: 20,
        moderate_mi: 0,
        low_mi: 940,
        unknown_mi: 0,
        average_risk: 2,
      },
      checkpoints: [
        checkpoint("2026-06-02T09:30:00-05:00", "low"),
        checkpoint("2026-06-02T19:30:00-05:00", "no-travel"),
      ],
    },
  ],
};

function checkpoint(arrival: string, risk: string) {
  return {
    latitude: 41.88,
    longitude: -87.63,
    distance_mi: 0,
    arrival,
    miles: 0,
    risk,
    wind_mph: 10,
    rain_in: 0,
    snow_in: 0,
    segment: [] as [number, number][],
  };
}

describe("TripPage", () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows the recommended route returned by the API", async () => {
    const createTrip = vi.fn().mockResolvedValue(trip);
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    expect(await screen.findByRole("button", { name: "Route 1, recommended" })).toBeInTheDocument();
    expect(screen.getByText("+48h")).toBeInTheDocument();
    expect(screen.getAllByText(/Every 50 mi/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/1\.4/).length).toBeGreaterThan(0);
    expect(
      screen.getAllByText("Gusts are shown in the popup and do not change the rating.").length,
    ).toBeGreaterThan(0);
    expect(screen.getAllByText(/0 mi ·/).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Route 2" })).toBeInTheDocument();
    expect(
      screen.queryByRole("region", { name: "Route map" }) ?? screen.queryByText("MapTiler key is missing."),
    ).toBeTruthy();
    expect(screen.getAllByText(/Unknown/).length).toBeGreaterThan(0);
    const request = createTrip.mock.calls[0]?.[0];
    expect(request.origin).toBe("Chicago, IL");
    expect(request.destination).toBe("Denver, CO");
    expect(request.load_weight_lb).toBe(12000);
    expect(new Date(request.departure).getTime()).toBe(new Date("2026-06-02T09:30:00").getTime());
  });

  it("sends the current time when departure stays on leave now", async () => {
    const createTrip = vi.fn().mockResolvedValue(trip);
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Chicago, IL" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
    applyLoad();
    const before = Date.now();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    await waitFor(() => expect(createTrip).toHaveBeenCalled());
    const sent = new Date(createTrip.mock.calls[0]?.[0].departure as string).getTime();
    expect(Math.abs(sent - before)).toBeLessThan(90_000);
    expect(createTrip.mock.calls[0]?.[0].load_weight_lb).toBe(12000);
  });

  it("reuses the applied load on the next search", async () => {
    const createTrip = vi.fn().mockResolvedValue(trip);
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    applyLoad();
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Chicago, IL" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
    chooseDeparture("2026-06-02T09:30");
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));
    await screen.findByRole("button", { name: "Route 1, recommended" });

    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Kansas City, MO" } });
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    await waitFor(() => expect(createTrip).toHaveBeenCalledTimes(2));
    expect(createTrip.mock.calls[0]?.[0].load_weight_lb).toBe(12000);
    expect(createTrip.mock.calls[1]?.[0].load_weight_lb).toBe(12000);
    expect(createTrip.mock.calls[1]?.[0].destination).toBe("Kansas City, MO");
  });

  it("searches again when a new load is applied", async () => {
    const createTrip = vi.fn().mockResolvedValue(trip);
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));
    await screen.findByRole("button", { name: "Route 1, recommended" });
    expect(createTrip).toHaveBeenCalledTimes(1);

    fireEvent.change(screen.getByLabelText("Load weight (lb)"), { target: { value: "8000" } });
    expect(createTrip).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Apply load" }));

    await waitFor(() => expect(createTrip).toHaveBeenCalledTimes(2));
    expect(createTrip.mock.calls[1]?.[0].load_weight_lb).toBe(8000);
    expect(createTrip.mock.calls[1]?.[0].origin).toBe("Chicago, IL");
    expect(createTrip.mock.calls[1]?.[0].destination).toBe("Denver, CO");
    expect(new Date(createTrip.mock.calls[1]?.[0].departure).getTime()).toBe(
      new Date("2026-06-02T09:30:00").getTime(),
    );
  });

  it("keeps the recommended badge when another route is selected", async () => {
    renderPage({ createTrip: vi.fn().mockResolvedValue(trip), suggestPlaces: vi.fn().mockResolvedValue([]) });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));
    fireEvent.click(await screen.findByRole("button", { name: "Route 2" }));

    expect(screen.getByRole("button", { name: "Route 1, recommended" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(screen.getByRole("button", { name: "Route 2" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByText("Recommended")).toHaveLength(1);
  });

  it("shows an alert when the trip request fails", async () => {
    const createTrip = vi.fn().mockRejectedValue(new Error("Origin could not be resolved."));
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    expect(await screen.findByText("Origin could not be resolved.")).toHaveAttribute("role", "alert");
    expect(screen.getByRole("button", { name: "Find routes" })).toBeEnabled();
  });

  it("rejects a load above 45,000 lb before calling the API", () => {
    const createTrip = vi.fn();
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Chicago, IL" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
    applyLoad("45001");

    expect(screen.getByRole("alert")).toHaveTextContent("45,000 lb or less");
    expect(createTrip).not.toHaveBeenCalled();
  });

  it("rejects a fractional load before calling the API", () => {
    const createTrip = vi.fn();
    renderPage({ createTrip, suggestPlaces: vi.fn().mockResolvedValue([]) });
    applyLoad("10.5");

    expect(screen.getByRole("alert")).toHaveTextContent("whole number of pounds");
    expect(createTrip).not.toHaveBeenCalled();
  });

  it("fills the origin from a place suggestion", async () => {
    vi.useFakeTimers();
    const suggestPlaces = vi.fn().mockResolvedValue([
      { label: "Chicago, IL", latitude: 41.88, longitude: -87.63 },
    ]);
    renderPage({ createTrip: vi.fn(), suggestPlaces });
    fireEvent.focus(screen.getByLabelText("Origin"));
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Ch" } });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    fireEvent.click(screen.getByRole("button", { name: "Chicago, IL" }));

    expect(screen.getByLabelText("Origin")).toHaveValue("Chicago, IL");
    vi.useRealTimers();
  });

  it("submits a picked place's coordinates", async () => {
    vi.useFakeTimers();
    const createTrip = vi.fn().mockResolvedValue(trip);
    const suggestPlaces = vi.fn().mockResolvedValue([
      { label: "Chicago, IL", latitude: 41.88, longitude: -87.63 },
    ]);
    renderPage({ createTrip, suggestPlaces });
    fireEvent.focus(screen.getByLabelText("Origin"));
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Ch" } });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    fireEvent.click(screen.getByRole("button", { name: "Chicago, IL" }));
    vi.useRealTimers();
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
    chooseDeparture("2026-06-02T09:30");
    applyLoad();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    await waitFor(() => expect(createTrip).toHaveBeenCalled());
    expect(createTrip.mock.calls[0]?.[0].origin).toEqual({
      label: "Chicago, IL",
      latitude: 41.88,
      longitude: -87.63,
    });
    expect(createTrip.mock.calls[0]?.[0].destination).toBe("Denver, CO");
  });

  it("geocodes a place again after the suggestion text changes", async () => {
    vi.useFakeTimers();
    const createTrip = vi.fn().mockResolvedValue(trip);
    const suggestPlaces = vi.fn().mockResolvedValue([
      { label: "Chicago, IL", latitude: 41.88, longitude: -87.63 },
    ]);
    renderPage({ createTrip, suggestPlaces });
    fireEvent.focus(screen.getByLabelText("Origin"));
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Ch" } });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    fireEvent.click(screen.getByRole("button", { name: "Chicago, IL" }));
    vi.useRealTimers();
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Chicago, Illinois" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
    chooseDeparture("2026-06-02T09:30");
    applyLoad();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    await waitFor(() => expect(createTrip).toHaveBeenCalled());
    expect(createTrip.mock.calls[0]?.[0].origin).toBe("Chicago, Illinois");
  });

  it("moves the forecast hour without changing the recommendation", async () => {
    renderPage({
      createTrip: vi.fn().mockResolvedValue(trip),
      suggestPlaces: vi.fn().mockResolvedValue([]),
      createCorridor: vi.fn().mockResolvedValue(sampleCorridor()),
    });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));
    const slider = await screen.findByRole("slider", { name: "Weather on this route" });
    await waitFor(() => expect(slider).toBeEnabled());

    fireEvent.change(slider, { target: { value: "12" } });

    expect(screen.getByText(/\+12h/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Route 1, recommended" })).toBeInTheDocument();
  });

  it("keeps the recommendation when the forecast request fails", async () => {
    renderPage({
      createTrip: vi.fn().mockResolvedValue(trip),
      suggestPlaces: vi.fn().mockResolvedValue([]),
      createCorridor: vi.fn().mockRejectedValue(new Error("A routing or weather service failed.")),
    });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));

    expect(await screen.findByText("A routing or weather service failed.")).toHaveAttribute("role", "alert");
    expect(screen.getByRole("slider", { name: "Weather on this route" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Route 1, recommended" })).toBeInTheDocument();
  });

  it("clears the forecast while the next route loads", async () => {
    let resolveSecond: (value: Corridor) => void = () => {};
    const createCorridor = vi
      .fn()
      .mockResolvedValueOnce(sampleCorridor())
      .mockImplementationOnce(
        () =>
          new Promise<Corridor>((resolve) => {
            resolveSecond = resolve;
          }),
      );
    renderPage({
      createTrip: vi.fn().mockResolvedValue(trip),
      suggestPlaces: vi.fn().mockResolvedValue([]),
      createCorridor,
    });
    fillForm();
    fireEvent.submit(screen.getByRole("form", { name: "Plan a trip" }));
    await waitFor(() => expect(screen.getByRole("slider", { name: "Weather on this route" })).toBeEnabled());

    fireEvent.click(screen.getByRole("button", { name: "Route 2" }));

    expect(screen.getByRole("slider", { name: "Weather on this route" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Route 1, recommended" })).toBeInTheDocument();
    await act(async () => {
      resolveSecond(sampleCorridor());
    });
    await waitFor(() => expect(screen.getByRole("slider", { name: "Weather on this route" })).toBeEnabled());
  });
});

function renderPage(client: Omit<TripClient, "createCorridor"> & Partial<Pick<TripClient, "createCorridor">>) {
  return render(
    <TripPage
      client={{
        createCorridor: vi.fn().mockResolvedValue(sampleCorridor()),
        ...client,
      }}
    />,
  );
}

function sampleCorridor(): Corridor {
  const hour = {
    risk: "low",
    held_from_h: null,
    wind_mph: 10,
    gust_mph: 12,
    rain_in: 0,
    showers_in: 0,
    snowfall_in: 0,
    temperature_f: 70,
  };
  return {
    origin_offset_seconds: -18_000,
    hour_0: "2026-06-02T10:00:00-05:00",
    checkpoints: [
      {
        hours: Array.from({ length: 49 }, (_, offset) => ({ ...hour, offset_h: offset })),
      },
    ],
  };
}

function fillForm(load = "12000") {
  fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Chicago, IL" } });
  fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Denver, CO" } });
  chooseDeparture("2026-06-02T09:30");
  applyLoad(load);
}

function chooseDeparture(value: string) {
  fireEvent.click(screen.getByRole("button", { name: "Depart at" }));
  fireEvent.change(screen.getByLabelText("Departure"), { target: { value } });
}

function applyLoad(load = "12000") {
  fireEvent.change(screen.getByLabelText("Load weight (lb)"), { target: { value: load } });
  fireEvent.click(screen.getByRole("button", { name: "Apply load" }));
}
