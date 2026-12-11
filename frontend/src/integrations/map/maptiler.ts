const STREETS_STYLE = "https://api.maptiler.com/maps/streets-v2/style.json";

/** MapTiler streets style, or null when the key is not configured. */
export function maptilerStyleUrl(): string | null {
  const key = import.meta.env.VITE_MAPTILER_KEY;
  if (typeof key !== "string" || key.trim() === "") {
    return null;
  }
  const url = new URL(STREETS_STYLE);
  url.searchParams.set("key", key.trim());
  return url.toString();
}
