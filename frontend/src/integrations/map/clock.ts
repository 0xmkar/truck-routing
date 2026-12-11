const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;

/** `+Nh` plus the clock time in the departure place's fixed offset. */
export function forecastClock(hour0: string, offsetSeconds: number, hour: number): string {
  const start = new Date(hour0);
  if (Number.isNaN(start.getTime())) {
    return `+${hour}h`;
  }
  const shifted = new Date(start.getTime() + hour * 3_600_000 + offsetSeconds * 1000);
  const weekday = WEEKDAYS[shifted.getUTCDay()];
  const minutes = String(shifted.getUTCMinutes()).padStart(2, "0");
  const hour24 = shifted.getUTCHours();
  const suffix = hour24 >= 12 ? "PM" : "AM";
  const hour12 = hour24 % 12 || 12;
  return `+${hour}h · ${weekday} ${hour12}:${minutes} ${suffix}`;
}
