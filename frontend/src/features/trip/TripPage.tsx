import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  tripClient,
  type Corridor,
  type Trip,
  type TripClient,
  type PlaceSuggestion,
  type TripRequest,
} from "../../integrations/api/trip.ts";
import { RouteMap } from "../map/RouteMap.tsx";
import { currentLocalDeparture, toAwareIso } from "./departure.ts";
import { DepartureOption } from "./DepartureOption.tsx";
import { LoadPanel } from "./LoadPanel.tsx";
import { PlaceField } from "./PlaceField.tsx";
import { RouteList } from "./RouteList.tsx";

type TripPageProps = {
  client?: TripClient;
};

type DepartureMode = "now" | "at";

export function TripPage({ client = tripClient }: TripPageProps) {
  const [origin, setOrigin] = useState("");
  const [originPlace, setOriginPlace] = useState<PlaceSuggestion | null>(null);
  const [destination, setDestination] = useState("");
  const [destinationPlace, setDestinationPlace] = useState<PlaceSuggestion | null>(null);
  const [departureMode, setDepartureMode] = useState<DepartureMode>("now");
  const [departure, setDeparture] = useState("");
  const [load, setLoad] = useState("");
  const [appliedLoad, setAppliedLoad] = useState<number | null>(null);
  const [trip, setTrip] = useState<Trip | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const selectedRef = useRef(selectedIndex);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [corridor, setCorridor] = useState<Corridor | null>(null);
  const [corridorIndex, setCorridorIndex] = useState<number | null>(null);
  const [corridorError, setCorridorError] = useState<string | null>(null);
  const [corridorPending, setCorridorPending] = useState(false);

  async function runSearch(weight: number) {
    let awareDeparture: string;
    try {
      const local = departureMode === "now" ? currentLocalDeparture() : departure;
      awareDeparture = toAwareIso(local);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Departure must include a date and time.");
      return;
    }
    const request: TripRequest = {
      origin: submittedPlace(origin, originPlace),
      destination: submittedPlace(destination, destinationPlace),
      departure: awareDeparture,
      load_weight_lb: weight,
    };
    setPending(true);
    setError(null);
    try {
      const next = await client.createTrip(request);
      setCorridor(null);
      setCorridorIndex(null);
      setCorridorError(null);
      setCorridorPending(true);
      setTrip(next);
      setSelectedIndex(next.recommended_route);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The trip service could not be reached.");
    } finally {
      setPending(false);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (appliedLoad === null) {
      setError("Load weight must be a whole number of pounds, zero or greater.");
      return;
    }
    void runSearch(appliedLoad);
  }

  function onApplyLoad() {
    const parsed = readLoad(load);
    if ("error" in parsed) {
      setError(parsed.error);
      return;
    }
    setAppliedLoad(parsed.weight);
    setError(null);
    if (trip) {
      void runSearch(parsed.weight);
    }
  }

  useEffect(() => {
    if (!trip) {
      return;
    }
    const route = trip.routes[selectedIndex];
    if (!route) {
      return;
    }
    selectedRef.current = selectedIndex;
    const requestIndex = selectedIndex;
    const controller = new AbortController();
    client
      .createCorridor(
        {
          departure: trip.departure,
          load_weight_lb: trip.load_weight_lb,
          checkpoints: route.checkpoints.map((checkpoint) => ({
            latitude: checkpoint.latitude,
            longitude: checkpoint.longitude,
          })),
        },
        controller.signal,
      )
      .then((next) => {
        if (controller.signal.aborted || selectedRef.current !== requestIndex) {
          return;
        }
        setCorridor(next);
        setCorridorIndex(requestIndex);
        setCorridorPending(false);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted || isAbort(caught)) {
          return;
        }
        setCorridorPending(false);
        setCorridorError(
          caught instanceof Error ? caught.message : "The forecast could not be loaded.",
        );
      });
    return () => controller.abort();
  }, [client, selectedIndex, trip]);

  function selectRoute(index: number) {
    if (index === selectedIndex) {
      return;
    }
    setCorridorError(null);
    setCorridorPending(true);
    setSelectedIndex(index);
  }

  return (
    <div className="relative flex h-full min-h-0 flex-col">
      <div className="z-20 flex max-h-[calc(100%-18rem)] shrink-0 flex-col gap-3 overflow-y-auto p-3 lg:pointer-events-none lg:absolute lg:inset-0 lg:max-h-none lg:overflow-visible lg:p-4">
        <div className="flex w-full flex-col gap-3 lg:pointer-events-none lg:grid lg:h-full lg:grid-cols-[24rem_18rem] lg:grid-rows-[minmax(0,1fr)] lg:items-start lg:justify-between">
          <div className="contents lg:pointer-events-auto lg:col-start-1 lg:flex lg:h-full lg:min-h-0 lg:flex-col lg:gap-3 lg:self-stretch lg:overflow-y-auto">
          <form
            aria-label="Plan a trip"
            onSubmit={onSubmit}
            className="order-1 rounded-lg border border-slate-200 bg-white p-4 shadow-lg lg:order-none"
          >
            <h1 className="text-lg font-semibold tracking-tight">Check this run</h1>
            <div className="mt-4 flex flex-col gap-4">
              <PlaceField
                label="Origin"
                value={origin}
                onChange={(value, place) => {
                  setOrigin(value);
                  setOriginPlace(place);
                }}
                suggestPlaces={client.suggestPlaces}
              />
              <PlaceField
                label="Destination"
                value={destination}
                onChange={(value, place) => {
                  setDestination(value);
                  setDestinationPlace(place);
                }}
                suggestPlaces={client.suggestPlaces}
              />
              <DepartureOption
                mode={departureMode}
                value={departure}
                onMode={setDepartureMode}
                onChange={setDeparture}
              />
            </div>
            <button
              type="submit"
              disabled={pending}
              className="mt-4 min-h-11 w-full cursor-pointer rounded-md bg-primary px-4 py-2 text-base font-semibold text-white transition-opacity duration-200 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {pending ? "Finding routes" : "Find routes"}
            </button>
          </form>
          <div className="order-3 flex flex-col gap-3 lg:order-none">
            {error ? (
              <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
                {error}
              </p>
            ) : null}
            {corridorError ? (
              <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
                {corridorError}
              </p>
            ) : null}
            {trip ? <RouteList trip={trip} selectedIndex={selectedIndex} onSelect={selectRoute} /> : null}
          </div>
          </div>
          <div className="order-2 lg:pointer-events-auto lg:order-none lg:col-start-2 lg:row-start-1">
            <LoadPanel
              value={load}
              applied={appliedLoad}
              pending={pending}
              onChange={setLoad}
              onApply={onApplyLoad}
            />
          </div>
        </div>
      </div>
      <div className="relative min-h-[18rem] flex-1 lg:absolute lg:inset-0">
        <RouteMap
          trip={trip}
          selectedIndex={selectedIndex}
          corridor={corridor}
          corridorIndex={corridorIndex}
          corridorPending={corridorPending}
          onSelect={selectRoute}
        />
      </div>
    </div>
  );
}

function readLoad(value: string): { weight: number } | { error: string } {
  const trimmed = value.trim();
  if (!/^\d+$/.test(trimmed)) {
    return { error: "Load weight must be a whole number of pounds, zero or greater." };
  }
  const weight = Number(trimmed);
  if (weight > 45_000) {
    return { error: "Load weight must be 45,000 lb or less." };
  }
  return { weight };
}

function submittedPlace(text: string, place: PlaceSuggestion | null): TripRequest["origin"] {
  const trimmed = text.trim();
  if (place && place.label === trimmed) {
    return {
      label: place.label,
      latitude: place.latitude,
      longitude: place.longitude,
    };
  }
  return trimmed;
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
