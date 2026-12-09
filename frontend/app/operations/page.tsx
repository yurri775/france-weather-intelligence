import { Refresh } from "../../components/refresh";
import { Notice } from "../../components/weather-ui";
import { airflowUiUrl, loadAirflowDetails, loadAirflowHealth } from "../../lib/airflow";
import { formatNumber, formatTimestamp } from "../../lib/display";
import { readPreferences } from "../../lib/user-settings";
import { loadOperations, value } from "../../lib/weather";

const stateLabels: Record<string, string> = {
  ok: "Opérationnel", ready: "Prêt", healthy: "Opérationnel", unhealthy: "En panne",
  degraded: "Dégradé", unavailable: "Indisponible", success: "Réussi", failed: "Échec",
  partial: "Partiel", quota_exceeded: "Quota atteint", interrupted: "Interrompu",
  running: "En cours", queued: "En attente", scheduled: "Planifié", not_run: "Jamais exécuté",
  skipped: "Ignoré", upstream_failed: "Échec en amont", up_for_retry: "Nouvelle tentative prévue",
  fresh: "À jour", stale: "Ancien", future: "Date future", missing: "Absent", paused: "En pause",
};

const sources: Record<string, { label: string; url: string }> = {
  weather_current: { label: "Conditions · Open-Meteo", url: "https://open-meteo.com/en/docs" },
  weather_forecast: { label: "Prévisions · Open-Meteo", url: "https://open-meteo.com/en/docs" },
  weather_history: { label: "Historique · ERA5", url: "https://open-meteo.com/en/docs/historical-weather-api" },
  air_quality: { label: "Air · CAMS Europe", url: "https://open-meteo.com/en/docs/air-quality-api" },
};

function Status({ state }: { state: string | null | undefined }) {
  const status = state ?? "unavailable";
  return <span className="ops-status" data-state={status}>{stateLabels[status] ?? status}</span>;
}

function Stamp({ time }: { time: string | null | undefined }) {
  return time ? <time dateTime={time}>{formatTimestamp(time)}</time> : "—";
}

export default async function OperationsPage() {
  const [results, health, airflow, preferences] = await Promise.all([
    loadOperations(), loadAirflowHealth(), loadAirflowDetails(), readPreferences(),
  ]);
  const [pipelineResult, freshnessResult, apiHealth, apiReady] = results;
  const pipelines = value(pipelineResult);
  const freshness = value(freshnessResult);
  const airflowUi = airflowUiUrl();
  const recentErrors = airflow.dags.flatMap((dag) => (dag.runs ?? [])
    .filter((run) => run.state === "failed")
    .map((run) => ({ ...run, dagId: dag.dag_id })))
    .sort((a, b) => Date.parse(b.run_after) - Date.parse(a.run_after)).slice(0, 5);
  const validation = airflow.validation;

  return (
    <>
      <div className="page-intro">
        <div><h1>Opérations</h1><p>Collectes, traitements Airflow et fraîcheur des données.</p></div>
        <Refresh automatic={preferences.autoRefresh} />
      </div>

      <section className="panel trend-panel" aria-labelledby="titre-services">
        <div className="panel-heading"><h2 id="titre-services">État des services</h2></div>
        <dl className="ops-services">
          <div><dt>FastAPI et connexion PostgreSQL</dt><dd><Status state={value(apiHealth)?.status} /></dd></div>
          <div><dt>Entrepôt analytique</dt><dd><Status state={value(apiReady)?.status} /></dd></div>
          <div><dt>Base de métadonnées Airflow</dt><dd><Status state={health?.metadatabase?.status} /></dd></div>
          <div><dt>Ordonnanceur Airflow</dt><dd><Status state={health?.scheduler?.status} /></dd></div>
          <div><dt>Chargement des DAG</dt><dd><Status state={health?.dag_processor?.status} /></dd></div>
        </dl>
      </section>

      <section className="panel trend-panel ops-panel" aria-labelledby="titre-collectes">
        <div className="panel-heading"><div><h2 id="titre-collectes">Dernières collectes</h2><p>Journal PostgreSQL des collecteurs.</p></div>
          <Status state={pipelines?.status} />
        </div>
        {pipelines?.pipelines.length ? (
          <div className="table-scroll" role="region" aria-label="Compteurs d’ingestion" tabIndex={0}>
            <table className="data-table">
              <thead><tr><th scope="col">Collecteur</th><th scope="col">État</th><th scope="col">Début</th>
                <th scope="col">Durée</th><th scope="col">Reçues</th><th scope="col">Insérées</th><th scope="col">Révisées</th>
                <th scope="col">Identiques</th><th scope="col">Erreurs</th><th scope="col">Dernier succès</th></tr></thead>
              <tbody>{pipelines.pipelines.map((run) => (
                <tr key={run.pipeline_name}>
                  <th scope="row">{run.pipeline_name}</th><td><Status state={run.status} /></td>
                  <td><Stamp time={run.started_at} /></td>
                  <td>{run.duration_seconds == null ? "—" : `${formatNumber(run.duration_seconds)} s`}</td>
                  <td>{formatNumber(run.records_received)}</td><td>{formatNumber(run.records_inserted)}</td>
                  <td>{formatNumber(run.records_updated)}</td><td>{formatNumber(run.records_unchanged)}</td>
                  <td>{formatNumber(run.error_count)}</td><td><Stamp time={run.last_success_at} /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <Notice error={pipelineResult.kind !== "ok"}>{pipelineResult.kind === "ok"
          ? "Aucune collecte enregistrée." : "Journal des collectes indisponible."}</Notice>}
      </section>

      <section className="panel trend-panel ops-panel" aria-labelledby="titre-airflow">
        <div className="panel-heading">
          <div><h2 id="titre-airflow">DAG Airflow</h2><p>Dernière exécution de chaque traitement suivi.</p></div>
          <a className="text-link" href={`${airflowUi}/dags`}>Ouvrir Airflow</a>
        </div>
        {airflow.access === "unconfigured" && <Notice>Le compte de lecture Airflow est à configurer pour voir les exécutions.</Notice>}
        {airflow.access === "unavailable" && <Notice error>Les exécutions Airflow sont indisponibles.</Notice>}
        {airflow.dags.length > 0 && (
          <div className="table-scroll" role="region" aria-label="Exécutions des DAG" tabIndex={0}>
            <table className="data-table">
              <thead><tr><th scope="col">DAG</th><th scope="col">Planification</th><th scope="col">Dernière exécution</th>
                <th scope="col">Début</th><th scope="col">Fin</th></tr></thead>
              <tbody>{airflow.dags.map((dag) => {
                const run = dag.runs?.[0];
                return <tr key={dag.dag_id}>
                  <th scope="row">{dag.dag_id}</th><td>{dag.is_paused ? "En pause" : "Active"}</td>
                  <td><Status state={run?.state ?? (dag.runs === null ? "unavailable" : "not_run")} /></td>
                  <td><Stamp time={run?.start_date} /></td><td><Stamp time={run?.end_date} /></td>
                </tr>;
              })}</tbody>
            </table>
          </div>
        )}

        <div className="ops-details">
          <div><h3>Dernière validation dbt</h3>
            {validation ? <p><Status state={validation.state ?? "queued"} /> <Stamp time={validation.end_date ?? validation.start_date} /></p>
              : <p>Aucun résultat disponible.</p>}
            {airflow.validationRun && (
              <a className="text-link" href={`${airflowUi}/dags/weather_current_ingestion/runs/${encodeURIComponent(airflow.validationRun)}`}>
                Détail de l’exécution dans Airflow
              </a>
            )}
          </div>
          <div><h3>Erreurs récentes</h3>
            {recentErrors.length ? <ul>{recentErrors.map((run) => (
              <li key={`${run.dagId}/${run.dag_run_id}`}>
                <a className="text-link" href={`${airflowUi}/dags/${run.dagId}/runs/${encodeURIComponent(run.dag_run_id)}`}>
                  {run.dagId}
                </a> · <Stamp time={run.end_date ?? run.run_after} />
              </li>
            ))}</ul> : <p>{airflow.access === "ok" && airflow.dags.every((dag) => dag.runs !== null)
              ? "Aucun échec parmi les cinq dernières exécutions de chaque DAG affiché."
              : "Historique des erreurs indisponible."}</p>}
          </div>
        </div>
      </section>

      <section className="panel trend-panel ops-panel" aria-labelledby="titre-fraicheur">
        <div className="panel-heading"><h2 id="titre-fraicheur">Fraîcheur par ville et par source</h2></div>
        {freshness && <p className="ops-counts">
          {freshness.counts.fresh} à jour · {freshness.counts.stale} anciens · {freshness.counts.future} futurs · {freshness.counts.missing} absents
        </p>}
        {freshness?.items.length ? (
          <div className="table-scroll ops-freshness" role="region" aria-label="Table des horodatages et seuils" tabIndex={0}>
            <table className="data-table">
              <thead><tr><th scope="col">Ville</th><th scope="col">Source</th><th scope="col">État</th>
                <th scope="col">Horodatage</th><th scope="col">Âge</th><th scope="col">Seuil</th></tr></thead>
              <tbody>{freshness.items.map((row) => {
                const source = sources[row.dataset];
                return <tr key={`${row.location_id}/${row.dataset}`}>
                  <th scope="row">{row.city}</th>
                  <td>{source ? <a className="text-link" href={source.url}>{source.label}</a> : row.dataset}</td>
                  <td><Status state={row.status} /></td><td><Stamp time={row.data_at} /></td>
                  <td>{row.age_minutes == null ? "—" : `${formatNumber(row.age_minutes)} min`}</td>
                  <td>{formatNumber(row.max_age_minutes)} min</td>
                </tr>;
              })}</tbody>
            </table>
          </div>
        ) : <Notice error={freshnessResult.kind !== "ok"}>{freshnessResult.kind === "ok"
          ? "Aucune donnée de fraîcheur enregistrée." : "Mesures de fraîcheur indisponibles."}</Notice>}
      </section>
    </>
  );
}
