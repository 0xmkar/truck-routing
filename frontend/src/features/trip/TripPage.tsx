import { useEffect, useState, type FormEvent } from "react";
import {
  tripClient,
  type Corridor,
  type Trip,
  type TripClient,
  type TripRequest,
} from "../../integrations/api/trip.ts";
import { RouteMap } from "../map/RouteMap.tsx";
import { toAwareIso } from "./departure.ts";
import { PlaceField } from "./PlaceField.tsx";
import { RouteList } from "./RouteList.tsx";

type TripPageProps = {
  client?: TripClient;
};

export function TripPage({ client = tripClient }: TripPageProps) {
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [departure, setDeparture] = useState("");
  const [load, setLoad] = useState("");
  const [trip, setTrip] = useState<Trip | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [corridor, setCorridor] = useState<Corridor | null>(null);
  const [corridorError, setCorridorError] = useState<string | null>(null);
  const [corridorPending, setCorridorPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const weight = Number(load);
    if (!Number.isInteger(weight) || weight < 0) {
      setError("Load weight must be a whole number of pounds, zero or greater.");
      return;
    }
    let awareDeparture: string;
    try {
      awareDeparture = toAwareIso(departure);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Departure must include a date and time.");
      return;
    }
    const request: TripRequest = {
      origin: origin.trim(),
      destination: destination.trim(),
      departure: awareDeparture,
      load_weight_lb: weight,
    };
    setPending(true);
    setError(null);
    try {
      const next = await client.createTrip(request);
      setCorridor(null);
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

  useEffect(() => {
    if (!trip) {
      return;
    }
    const route = trip.routes[selectedIndex];
    if (!route) {
      return;
    }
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
        if (controller.signal.aborted) {
          return;
        }
        setCorridor(next);
        setCorridorPending(false);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted || isAbort(caught)) {
          return;
        }
        setCorridor(null);
        setCorridorPending(false);
        setCorridorError(
          caught instanceof Error ? caught.message : "The forecast could not be loaded.",
        );
      });
    return () => controller.abort();
  }, [client, selectedIndex, trip]);

  function selectRoute(index: number) {
    setCorridor(null);
    setCorridorError(null);
    setCorridorPending(true);
    setSelectedIndex(index);
  }

  return (
    <div className="flex flex-col gap-6">
      <form aria-label="Plan a trip" onSubmit={onSubmit} className="rounded-lg border border-slate-200 bg-white p-4 sm:p-6">
        <h1 className="text-2xl font-semibold tracking-tight">Plan a trip</h1>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <PlaceField
            label="Origin"
            value={origin}
            onChange={setOrigin}
            suggestPlaces={client.suggestPlaces}
          />
          <PlaceField
            label="Destination"
            value={destination}
            onChange={setDestination}
            suggestPlaces={client.suggestPlaces}
          />
          <div>
            <label htmlFor="departure" className="block text-sm font-medium">
              Departure
            </label>
            <input
              id="departure"
              type="datetime-local"
              required
              value={departure}
              onChange={(event) => setDeparture(event.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base"
            />
          </div>
          <div>
            <label htmlFor="load-weight" className="block text-sm font-medium">
              Load weight (lb)
            </label>
            <input
              id="load-weight"
              type="number"
              required
              min={0}
              step={1}
              inputMode="numeric"
              value={load}
              onChange={(event) => setLoad(event.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base"
            />
          </div>
        </div>
        <div className="mt-4 flex justify-end">
          <button
            type="submit"
            disabled={pending}
            className="cursor-pointer rounded-md bg-primary px-4 py-2 text-sm font-semibold text-white transition-opacity duration-200 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {pending ? "Finding routes" : "Find routes"}
          </button>
        </div>
      </form>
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
      {trip ? (
        <div className="grid items-start gap-4 lg:grid-cols-[minmax(18rem,24rem)_minmax(0,1fr)]">
          <RouteList trip={trip} selectedIndex={selectedIndex} onSelect={selectRoute} />
          <RouteMap
            trip={trip}
            selectedIndex={selectedIndex}
            corridor={corridor}
            corridorPending={corridorPending}
          />
        </div>
      ) : null}
    </div>
  );
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
