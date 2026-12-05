const defaultApiUrl = "http://127.0.0.1:8001";

export type Freshness = "fresh" | "stale" | "unavailable";
export type Reading = number | string | null;
export type Readings = Record<string, Reading>;

export interface City {
  location_id: string;
  city: string;
  region: string;
  timezone: string;
  latitude: number;
  longitude: number;
}

export interface Current {
  location_id: string;
  city: string;
  region: string;
  timezone: string;
  status: Freshness;
  valid_at: string | null;
  retrieved_at: string | null;
  source: string | null;
  interval_seconds: number | null;
  readings: Readings | null;
  units?: Record<string, string>;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface CurrentPage extends Page<Current> {
  units: Record<string, string>;
}

export interface AirPoint {
  valid_at: string;
  retrieved_at: string;
  readings: Readings;
  european_aqi_category: string | null;
}

export interface AirSummary {
  location_id: string;
  city: string;
  status: Freshness;
  current: AirPoint | null;
}

export interface AirDetails extends Pick<AirSummary, "location_id" | "status" | "current"> {
  domain: string;
  source: string;
  attribution: Record<string, string>;
  units: Record<string, string>;
  hourly: AirPoint[];
}

export interface Forecast {
  source: string;
  retrieved_at: string;
  status: Freshness;
  hourly: { valid_at: string; readings: Readings }[];
  daily: { local_date: string; timezone: string; readings: Readings }[];
}

export interface History {
  source: string;
  start: string;
  end: string;
  coverage: "complete" | "partial" | "unavailable";
  hourly: { valid_at: string; readings: Readings }[];
}

export interface NationalDay {
  local_date: string;
  cities_available: number;
  mean_temperature_c: number;
}

export interface Comparison {
  cities: {
    location_id: string;
    city: string;
    region: string;
    current: { temperature_c: number | null; status: Freshness; valid_at: string } | null;
  }[];
}

type Result<T> = { kind: "ok"; value: T } | { kind: "missing" | "unavailable" };

async function read<T>(path: string): Promise<Result<T>> {
  try {
    const base = (process.env.WEATHER_API_URL ?? defaultApiUrl).replace(/\/+$/, "");
    const response = await fetch(base + path, { cache: "no-store", signal: AbortSignal.timeout(6000) });
    if (response.status === 404) return { kind: "missing" };
    if (!response.ok) return { kind: "unavailable" };
    return { kind: "ok", value: await response.json() as T };
  } catch {
    return { kind: "unavailable" };
  }
}

export function value<T>(result: Result<T>): T | null {
  return result.kind === "ok" ? result.value : null;
}

async function list<T extends Page<unknown>>(path: string): Promise<Result<T>> {
  const first = await read<T>(`${path}?limit=100`);
  if (first.kind !== "ok" || first.value.total <= first.value.items.length) return first;

  const items = [...first.value.items];
  while (items.length < first.value.total) {
    const next = await read<T>(`${path}?limit=100&offset=${items.length}`);
    if (next.kind !== "ok") return { kind: "unavailable" };
    if (!next.value.items.length) break;
    items.push(...next.value.items);
  }
  return { kind: "ok", value: { ...first.value, items } };
}

function archiveDates() {
  const today = new Date();
  const day = (ago: number) => new Date(
    Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - ago),
  ).toISOString().slice(0, 10);
  return new URLSearchParams({ start: day(30), end: day(1) });
}

export function loadOverview() {
  return Promise.all([
    list<Page<City>>("/api/v1/cities"),
    list<CurrentPage>("/api/v1/weather/current"),
    list<Page<AirSummary>>("/api/v1/air-quality"),
    read<NationalDay[]>(`/api/v1/analytics/national?${archiveDates()}`),
  ] as const);
}

export function loadComparison(ids: [string, string]) {
  const parameters = new URLSearchParams(ids.map((id) => ["city_id", id]));
  return read<Comparison>(`/api/v1/weather/compare?${parameters}`);
}

export function loadCity(id: string) {
  const city = encodeURIComponent(id);
  return Promise.all([
    read<City>(`/api/v1/cities/${city}`),
    read<Current>(`/api/v1/weather/current/${city}`),
    read<Forecast>(`/api/v1/weather/forecast/${city}`),
    read<History>(`/api/v1/weather/history/${city}?${archiveDates()}`),
    read<AirDetails>(`/api/v1/air-quality/${city}`),
  ] as const);
}
