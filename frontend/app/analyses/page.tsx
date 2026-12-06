import { Activity, ThermometerSnowflake, ThermometerSun } from "lucide-react";
import { MetricChart } from "../../components/temperature-chart";
import { Notice } from "../../components/weather-ui";
import { formatDay } from "../../lib/display";
import { displayNumber, displayUnit, formatMeasure, type Units } from "../../lib/preferences";
import { readPreferences } from "../../lib/user-settings";
import { loadAnalytics, loadArchiveAvailability, loadCities, value } from "../../lib/weather";
import type { NationalDay } from "../../lib/weather";

const periods = [1, 7, 30] as const;

function archiveDays(end: string, count: number) {
  const last = new Date(`${end}T00:00:00Z`);
  return Array.from({ length: count }, (_, index) => {
    const day = new Date(last);
    day.setUTCDate(last.getUTCDate() - count + index + 1);
    return day.toISOString().slice(0, 10);
  });
}

function temperatureTrend(days: string[], rows: NationalDay[], units: Units) {
  const values = new Map(rows.map((row) => [row.local_date, row.mean_temperature_c]));
  return days.map((day) => ({ label: formatDay(day), value: displayNumber(values.get(day), "°C", units) }));
}

export default async function AnalyticsPage({
  searchParams,
}: { searchParams: Promise<{ periode?: string; region?: string }> }) {
  const [filters, citiesResult, archiveResult, preferences] = await Promise.all([
    searchParams, loadCities(), loadArchiveAvailability(), readPreferences(),
  ]);
  const unit = displayUnit("°C", preferences);
  const cities = value(citiesResult)?.items ?? [];
  const regions = [...new Set(cities.map((city) => city.region))].sort((a, b) => a.localeCompare(b, "fr"));
  const period = periods.find((item) => String(item) === filters.periode) ?? 7;
  const selectedRegion = regions.includes(filters.region ?? "")
    ? filters.region!
    : regions.find((region) => region === "Île-de-France") ?? regions[0] ?? "";
  const invalidPeriod = Boolean(filters.periode && !periods.some((item) => String(item) === filters.periode));
  const invalidRegion = Boolean(filters.region && !regions.includes(filters.region));
  const archiveEnd = value(archiveResult)?.latest_day;
  const days = archiveEnd ? archiveDays(archiveEnd, period) : [];
  const results = selectedRegion && archiveEnd ? await loadAnalytics(days[0], archiveEnd, selectedRegion) : null;
  const [nationalResult, regionalResult, extremesResult] = results ?? [];
  const national = nationalResult ? value(nationalResult) : null;
  const regional = regionalResult ? value(regionalResult) : null;
  const extremes = extremesResult ? value(extremesResult) : null;
  const latestDate = national?.at(-1)?.local_date;
  const latestExtremes = extremes?.filter((item) => item.scope === "national" && item.local_date === latestDate) ?? [];
  const coldestCities = latestExtremes.filter((item) => item.extreme === "coldest").map((item) => item.city);
  const hottestCities = latestExtremes.filter((item) => item.extreme === "hottest").map((item) => item.city);
  const latestNational = national?.at(-1);
  const latestRegional = regional?.find((item) => item.local_date === latestDate);

  return (
    <>
      <div className="page-intro">
        <div>
          <div className="page-kicker"><span className="kicker-line" /> Analyses historiques</div>
          <h1>Analyses météo</h1>
          <p>Températures quotidiennes issues de l’archive ERA5, publiée avec plusieurs jours de décalage.</p>
        </div>
      </div>

      <section className="panel page-filter-panel" aria-label="Filtres analytiques">
        <form action="/analyses" method="get" className="page-filter-form">
          <label>Période historique
            <select name="periode" defaultValue={String(period)}>
              <option value="1">Dernier jour d’archive disponible</option>
              <option value="7">7 jours jusqu’à la dernière archive</option>
              <option value="30">30 jours jusqu’à la dernière archive</option>
            </select>
          </label>
          <label>Région
            <select name="region" defaultValue={selectedRegion} required>
              {regions.map((region) => <option key={region} value={region}>{region}</option>)}
            </select>
          </label>
          <button className="primary-button" type="submit">Actualiser</button>
        </form>
        {archiveEnd && <p className="filter-period">Période ERA5 du {formatDay(days[0])} au {formatDay(archiveEnd)}.</p>}
      </section>

      {invalidPeriod && <Notice error>Période inconnue : sélectionne 1, 7 ou 30 jours.</Notice>}
      {invalidRegion && <Notice error>Région inconnue : sélectionne une région du registre.</Notice>}
      {citiesResult.kind !== "ok" && <Notice error>Liste des régions indisponible.</Notice>}
      {archiveResult.kind !== "ok" && <Notice error>Disponibilité de l’archive ERA5 inconnue.</Notice>}
      {archiveResult.kind === "ok" && !archiveEnd && <Notice>Aucune journée dans l’archive ERA5.</Notice>}

      <section className="stat-grid" aria-label="Dernière journée analytique disponible">
        <article className="panel stat-card stat-blue">
          <div className="stat-heading"><h2>Moyenne des villes suivies</h2><span><Activity size={19} aria-hidden /></span></div>
          <strong className="stat-value">{formatMeasure(latestNational?.mean_temperature_c, "°C", preferences)}</strong>
          <p>{latestNational ? `${latestNational.cities_available} villes · ${formatDay(latestNational.local_date)}` : "Aucune journée disponible"}</p>
        </article>
        <article className="panel stat-card stat-cyan">
          <div className="stat-heading"><h2>Moyenne · {selectedRegion}</h2><span><Activity size={19} aria-hidden /></span></div>
          <strong className="stat-value">{formatMeasure(latestRegional?.mean_temperature_c, "°C", preferences)}</strong>
          <p>{latestRegional ? `${latestRegional.cities_available} villes · ${formatDay(latestRegional.local_date)}` : "Aucune journée disponible"}</p>
        </article>
        <article className="panel stat-card stat-cyan">
          <div className="stat-heading"><h2>Minimum du jour</h2><span><ThermometerSnowflake size={19} aria-hidden /></span></div>
          <strong className="stat-value">{formatMeasure(latestNational?.min_temperature_c, "°C", preferences)}</strong>
          <p>{coldestCities.join(", ") || "Aucun extrême"}</p>
        </article>
        <article className="panel stat-card stat-gold">
          <div className="stat-heading"><h2>Maximum du jour</h2><span><ThermometerSun size={19} aria-hidden /></span></div>
          <strong className="stat-value">{formatMeasure(latestNational?.max_temperature_c, "°C", preferences)}</strong>
          <p>{hottestCities.join(", ") || "Aucun extrême"}</p>
        </article>
      </section>

      <div className="analytics-grid">
        <section className="panel city-chart-panel page-chart-panel" aria-labelledby="titre-national">
          <div className="panel-heading"><div><h2 id="titre-national">Tendance nationale · villes suivies</h2>
            <p>Moyenne quotidienne non pondérée · {national?.length ?? 0}/{period} jours avec données</p></div></div>
          {nationalResult?.kind === "ok" && national && national.length > 0 && national.length < period && (
            <Notice>Couverture partielle : {national.length} journée{national.length > 1 ? "s" : ""} sur {period}. Les jours sans donnée ne sont pas interpolés.</Notice>
          )}
          {nationalResult?.kind === "unavailable" ? <Notice error>Analyses nationales indisponibles.</Notice>
            : national?.length ? (
            <MetricChart label="Tendance des températures moyennes des villes suivies"
              metric="Température moyenne" unit={unit}
              points={temperatureTrend(days, national, preferences)} />
            ) : <Notice>{nationalResult?.kind === "ok" ? "Aucune donnée nationale sur cette période." : "Aucune analyse nationale à afficher."}</Notice>}
        </section>

        <section className="panel city-chart-panel page-chart-panel" aria-labelledby="titre-regional">
          <div className="panel-heading"><div><h2 id="titre-regional">Tendance · {selectedRegion}</h2>
            <p>Moyenne quotidienne · {regional?.length ?? 0}/{period} jours avec données</p></div></div>
          {regionalResult?.kind === "ok" && regional && regional.length > 0 && regional.length < period && (
            <Notice>Couverture partielle : {regional.length} journée{regional.length > 1 ? "s" : ""} sur {period}. Les jours sans donnée ne sont pas interpolés.</Notice>
          )}
          {regionalResult?.kind === "unavailable" ? <Notice error>Analyses régionales indisponibles.</Notice>
            : regional?.length ? (
            <MetricChart label={`Tendance des températures moyennes de ${selectedRegion}`}
              metric="Température moyenne" unit={unit}
              points={temperatureTrend(days, regional, preferences)} />
            ) : <Notice>{regionalResult?.kind === "ok" ? "Aucune donnée régionale sur cette période." : "Aucune analyse régionale à afficher."}</Notice>}
        </section>
      </div>

      <section className="panel trend-panel" aria-labelledby="titre-extremes">
        <div className="panel-heading"><div><h2 id="titre-extremes">Extrêmes nationaux · {latestDate ? formatDay(latestDate) : "période sélectionnée"}</h2>
          <p>Calculés sur les villes disposant de relevés pour la journée.</p></div></div>
        {extremesResult?.kind === "unavailable" ? <Notice error>Extrêmes météorologiques indisponibles.</Notice>
          : latestExtremes.length ? (
          <div className="extreme-list">
            {latestExtremes.map((item) => (
              <article key={`${item.local_date}-${item.extreme}-${item.location_id}`}>
                <span>{item.extreme === "coldest" ? "La plus froide" : "La plus chaude"}</span>
                <strong>{item.city}</strong>
                <b>{formatMeasure(item.temperature_c, "°C", preferences)}</b>
              </article>
            ))}
          </div>
          ) : <Notice>{extremesResult?.kind === "ok" ? "Aucun extrême disponible pour cette période." : "Aucun extrême à afficher."}</Notice>}
      </section>
    </>
  );
}
