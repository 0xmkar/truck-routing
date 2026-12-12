/** `datetime-local` value for the browser's current local time, `YYYY-MM-DDTHH:mm`. */
export function currentLocalDeparture(now = new Date()): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  const month = pad(now.getMonth() + 1);
  const day = pad(now.getDate());
  const hours = pad(now.getHours());
  const minutes = pad(now.getMinutes());
  return `${now.getFullYear()}-${month}-${day}T${hours}:${minutes}`;
}

/** The local datetime-local value as an ISO instant in the browser's offset. */
export function toAwareIso(localValue: string): string {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::(\d{2}))?$/.exec(localValue);
  if (!match) {
    throw new Error("Departure must include a date and time.");
  }
  const datePart = match[1];
  const time = `${match[2]}:${match[3] ?? "00"}`;
  const local = new Date(`${datePart}T${time}`);
  if (Number.isNaN(local.getTime())) {
    throw new Error("Departure must include a date and time.");
  }
  const offsetMinutes = -local.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absolute = Math.abs(offsetMinutes);
  const hours = String(Math.floor(absolute / 60)).padStart(2, "0");
  const minutes = String(absolute % 60).padStart(2, "0");
  return `${datePart}T${time}${sign}${hours}:${minutes}`;
}
