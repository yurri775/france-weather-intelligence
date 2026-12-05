import type { Freshness, Readings } from "./weather";

const numbers = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

export const freshnessLabels: Record<Freshness, string> = {
  fresh: "À jour",
  stale: "Relevé ancien",
  unavailable: "Indisponible",
};

export const airCategories: Record<string, string> = {
  good: "Bon",
  fair: "Assez bon",
  moderate: "Moyen",
  poor: "Mauvais",
  very_poor: "Très mauvais",
  extremely_poor: "Extrêmement mauvais",
};

export function reading(readings: Readings | null | undefined, key: string): number | null {
  const number = readings?.[key];
  return typeof number === "number" && Number.isFinite(number) ? number : null;
}

export function formatNumber(number: number | null | undefined) {
  return number == null ? "—" : numbers.format(number);
}

export function formatValue(number: number | null | undefined, unit: string) {
  return number == null ? "—" : `${formatNumber(number)}${unit === "°" ? "" : " "}${unit}`;
}

export function average(values: (number | null)[]) {
  const defined = values.filter((x): x is number => x !== null);
  return defined.length ? defined.reduce((sum, x) => sum + x, 0) / defined.length : null;
}

export function formatTimestamp(iso: string, timeZone = "Europe/Paris") {
  return new Intl.DateTimeFormat("fr-FR", {
    timeZone, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  }).format(new Date(iso));
}

export function formatClock(iso: string, timeZone = "Europe/Paris") {
  return new Intl.DateTimeFormat("fr-FR", {
    timeZone, hour: "2-digit", minute: "2-digit",
  }).format(new Date(iso));
}

export function formatDay(iso: string, withWeekday = false) {
  return new Intl.DateTimeFormat("fr-FR", {
    timeZone: "UTC", day: "numeric", month: "short", ...(withWeekday ? { weekday: "short" } : {}),
  }).format(new Date(`${iso}T12:00:00Z`));
}

export function sourceName(source: string) {
  const host = URL.canParse(source) ? new URL(source).hostname : source;
  return host === "open-meteo.com" || host.endsWith(".open-meteo.com") ? "Open-Meteo" : host;
}
