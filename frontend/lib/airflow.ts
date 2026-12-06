const defaultAirflowUrl = "http://127.0.0.1:8082";

const trackedDags = [
  "weather_current_ingestion",
  "weather_forecast_ingestion",
  "air_quality_ingestion",
  "weather_history_backfill",
  "data_quality_monitoring",
  "database_maintenance",
];

interface AirflowHealth {
  metadatabase: { status: string };
  scheduler: { status: string };
  dag_processor: { status: string };
}

interface Dag {
  dag_id: string;
  is_paused: boolean;
}

interface DagRun {
  dag_run_id: string;
  state: string;
  start_date: string | null;
  end_date: string | null;
  run_after: string;
}

interface DagStatus extends Dag {
  runs: DagRun[] | null;
}

interface TaskStatus {
  state: string | null;
  start_date: string | null;
  end_date: string | null;
}

async function airflowRequest<T>(path: string, init?: RequestInit): Promise<T | null> {
  const base = (process.env.AIRFLOW_API_URL ?? defaultAirflowUrl).replace(/\/+$/, "");
  try {
    const response = await fetch(base + path, {
      ...init, redirect: "error", cache: "no-store", signal: AbortSignal.timeout(3500),
    });
    return response.ok ? await response.json() as T : null;
  } catch {
    return null;
  }
}

export function airflowUiUrl() {
  const value = process.env.AIRFLOW_UI_URL ?? defaultAirflowUrl;
  try {
    const url = new URL(value);
    if ((url.protocol === "https:" || url.protocol === "http:") && !url.username && !url.password) {
      return url.href.replace(/\/+$/, "");
    }
  } catch {
    // Use the local Airflow UI when configuration is invalid.
  }
  return defaultAirflowUrl;
}

export async function loadAirflowHealth() {
  return airflowRequest<AirflowHealth>("/api/v2/monitor/health");
}

export async function loadAirflowDetails(): Promise<{
  dags: DagStatus[];
  validation: TaskStatus | null;
  validationRun: string | null;
  access: "ok" | "unconfigured" | "unavailable";
}> {
  const username = process.env.AIRFLOW_READ_USER;
  const password = process.env.AIRFLOW_READ_PASSWORD;
  const empty = { dags: [], validation: null, validationRun: null };
  if (!username || !password) return { ...empty, access: "unconfigured" };

  const authorization = await airflowRequest<{ access_token: string }>("/auth/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!authorization?.access_token) return { ...empty, access: "unavailable" };

  const auth = { headers: { Authorization: `Bearer ${authorization.access_token}` } };
  const dags = await Promise.all(trackedDags.map(async (id): Promise<DagStatus | null> => {
    const path = `/api/v2/dags/${id}`;
    const [dag, history] = await Promise.all([
      airflowRequest<Dag>(path, auth),
      airflowRequest<{ dag_runs: DagRun[] }>(`${path}/dagRuns?limit=5&order_by=-run_after`, auth),
    ]);
    return dag ? { ...dag, runs: history?.dag_runs ?? null } : null;
  }));
  const present = dags.filter((dag) => dag !== null);
  const recent = present.find((dag) => dag.dag_id === "weather_current_ingestion")?.runs?.[0];
  const validationRun = recent?.dag_run_id ?? null;
  const validation = validationRun
    ? await airflowRequest<TaskStatus>(
      `/api/v2/dags/weather_current_ingestion/dagRuns/${encodeURIComponent(validationRun)}/taskInstances/validate_weather_models`,
      auth,
    )
    : null;
  return { dags: present, validation, validationRun, access: present.length ? "ok" : "unavailable" };
}
