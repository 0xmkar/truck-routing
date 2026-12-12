import { useEffect, useId, useRef, useState } from "react";
import type { PlaceSuggestion } from "../../integrations/api/trip.ts";

const SUGGEST_DELAY_MS = 300;

type PlaceFieldProps = {
  label: string;
  value: string;
  onChange: (value: string, place: PlaceSuggestion | null) => void;
  suggestPlaces: (query: string, signal?: AbortSignal) => Promise<PlaceSuggestion[]>;
};

export function PlaceField({ label, value, onChange, suggestPlaces }: PlaceFieldProps) {
  const inputId = useId();
  const listId = useId();
  const picked = useRef<string | null>(null);
  const focused = useRef(false);
  const [suggestions, setSuggestions] = useState<PlaceSuggestion[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const query = value.trim();
    if (query.length < 2 || query === picked.current) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      suggestPlaces(query, controller.signal)
        .then((places) => {
          if (controller.signal.aborted || !focused.current) {
            return;
          }
          setSuggestions(places);
          setOpen(places.length > 0);
        })
        .catch(() => {
          if (controller.signal.aborted) {
            return;
          }
          setSuggestions([]);
          setOpen(false);
        });
    }, SUGGEST_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [suggestPlaces, value]);

  function pick(place: PlaceSuggestion) {
    picked.current = place.label;
    onChange(place.label, place);
    setOpen(false);
    setSuggestions([]);
  }

  return (
    <div className="relative">
      <label htmlFor={inputId} className="block text-sm font-medium">
        {label}
      </label>
      <input
        id={inputId}
        value={value}
        required
        autoComplete="off"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        onFocus={() => {
          focused.current = true;
        }}
        onChange={(event) => {
          picked.current = null;
          onChange(event.target.value, null);
        }}
        onBlur={() => {
          focused.current = false;
          setOpen(false);
        }}
        className="mt-1 min-h-11 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base"
      />
      {open ? (
        <ul
          id={listId}
          aria-label={`${label} suggestions`}
          className="absolute z-10 mt-1 max-h-60 w-full overflow-auto rounded-md border border-slate-200 bg-white py-1 shadow-sm"
        >
          {suggestions.map((place) => (
            <li key={`${place.label}-${place.latitude}-${place.longitude}`}>
              <button
                type="button"
                className="min-h-11 w-full cursor-pointer px-3 py-2 text-left text-base hover:bg-slate-100"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => pick(place)}
              >
                {place.label}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
