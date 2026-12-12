type DepartureOptionProps = {
  mode: "now" | "at";
  value: string;
  onMode: (mode: "now" | "at") => void;
  onChange: (value: string) => void;
};

export function DepartureOption({ mode, value, onMode, onChange }: DepartureOptionProps) {
  return (
    <div>
      <p className="text-sm font-medium">Departure</p>
      <div className="mt-1 grid grid-cols-2 gap-2">
        <button
          type="button"
          aria-pressed={mode === "now"}
          onClick={() => onMode("now")}
          className={toggleClass(mode === "now")}
        >
          Leave now
        </button>
        <button
          type="button"
          aria-pressed={mode === "at"}
          onClick={() => onMode("at")}
          className={toggleClass(mode === "at")}
        >
          Depart at
        </button>
      </div>
      {mode === "at" ? (
        <input
          id="departure"
          aria-label="Departure"
          type="datetime-local"
          required
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="mt-3 min-h-11 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base"
        />
      ) : (
        <p className="mt-2 text-sm text-slate-600">Uses the current time when you search.</p>
      )}
    </div>
  );
}

function toggleClass(selected: boolean): string {
  const base =
    "min-h-11 cursor-pointer rounded-md border px-3 py-2 text-sm font-semibold transition-colors duration-200";
  if (selected) {
    return `${base} border-primary bg-primary text-white`;
  }
  return `${base} border-slate-300 bg-white text-ink hover:border-slate-400`;
}
