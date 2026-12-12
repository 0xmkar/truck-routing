type LoadPanelProps = {
  value: string;
  applied: number | null;
  pending: boolean;
  onChange: (value: string) => void;
  onApply: () => void;
};

export function LoadPanel({ value, applied, pending, onChange, onApply }: LoadPanelProps) {
  return (
    <section aria-label="Load for this visit" className="rounded-lg border border-slate-200 bg-white p-4 shadow-lg">
      <label htmlFor="load-weight" className="block text-sm font-medium">
        Load weight (lb)
      </label>
      <input
        id="load-weight"
        type="number"
        min={0}
        max={45000}
        step={1}
        inputMode="numeric"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 min-h-11 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base"
      />
      <p className="mt-2 text-sm text-slate-700">
        {applied === null ? "No load yet. Apply one before you search." : `Using ${applied.toLocaleString()} lb`}
      </p>
      <button
        type="button"
        disabled={pending}
        onClick={onApply}
        className="mt-3 min-h-11 w-full cursor-pointer rounded-md border border-slate-300 bg-white px-4 py-2 text-base font-semibold transition-colors duration-200 hover:border-slate-400 disabled:cursor-not-allowed disabled:opacity-60"
      >
        Apply load
      </button>
    </section>
  );
}
