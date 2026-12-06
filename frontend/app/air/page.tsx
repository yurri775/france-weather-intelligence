import { Activity, ExternalLink, Wind } from "lucide-react";
import Link from "next/link";
import { MetricChart } from "../../components/temperature-chart";
import { FreshnessBadge, Notice, Source } from "../../components/weather-ui";
import { airCategories, average, formatTimestamp, formatValue, reading } from "../../lib/display";
import { loadAirDetails, loadAirQuality, loadCities, value } from "../../lib/weather";
import { readPreferences } from "../../lib/user-settings";

const pollutants = [
  ["pm2_5", "PM2,5"],
  ["pm10", "PM10"],
  ["nitrogen_dioxide", "NO₂"],
  ["ozone", "Ozone"],
  ["sulphur_dioxide", "SO₂"],
  ["carbon_monoxide", "CO"],
] as const;

const statusOrder = { fresh: 0, stale: 1, unavailable: 2 };

export default async function AirQualityPage({
  searchParams,
}: { searchParams: Promise<{ ville?: string }> }) {
  const [filters, citiesResult, airResult, preferences] = await Promise.all([
    searchParams, loadCities(), loadAirQuality(), readPreferences(),
  ]);
  const cities = value(citiesResult)?.items ?? [];
  const air = value(airResult);
  const selectedCity = cities.find((city) => city.location_id === filters.ville)
    ?? cities.find((city) => city.location_id === preferences.favorite)
    ?? cities.find((city) => city.location_id === "paris")
    ?? cities[0];
  const invalidCity = Boolean(filters.ville && !cities.some((city) => city.location_id === filters.ville));
  const detailResult = selectedCity ? await loadAirDetails(selectedCity.location_id) : null;
  const details = detailResult ? value(detailResult) : null;
  const entries = [...(air?.items ?? [])].sort((a, b) => {
    const index = (reading(b.current?.readings, "european_aqi") ?? -1)
      - (reading(a.current?.readings, "european_aqi") ?? -1);
    return index || statusOrder[a.status] - statusOrder[b.status];
  });
  const freshAqi = entries.filter((entry) => entry.status === "fresh")
    .map((entry) => reading(entry.current?.readings, "european_aqi"))
    .filter((index) => index !== null);
  const meanAqi = average(freshAqi);
  const hourlyPoints = (details?.hourly ?? []).map((point) => ({
    label: formatTimestamp(point.valid_at, selectedCity?.timezone),
    value: reading(point.readings, "european_aqi"),
  }));
  const current = details?.current;

  return (
    <>
      <div className="page-intro">
        <div>
          <div className="page-kicker"><span className="kicker-line" /> Surveillance environnementale</div>
          <h1>Qualité de l’air</h1>
          <p>Indice européen et polluants estimés par CAMS Europe.</p>
        </div>
        <Link className="text-link" href="/carte"><ExternalLink size={16} aria-hidden /> Voir la carte météo</Link>
      </div>

      <section className="panel page-filter-panel" aria-label="Sélectionner une ville">
        <form action="/air" method="get" className="page-filter-form">
          <label>Ville détaillée
            <select name="ville" defaultValue={selectedCity?.location_id ?? ""} required>
              {cities.map((city) => <option key={city.location_id} value={city.location_id}>{city.city} · {city.region}</option>)}
            </select>
          </label>
          <button className="primary-button" type="submit">Afficher</button>
        </form>
      </section>

      {invalidCity && <Notice error>Ville inconnue : sélectionne une ville du registre.</Notice>}
      {citiesResult.kind !== "ok" && <Notice error>Liste des villes indisponible.</Notice>}

      <section className="stat-grid" aria-label="Résumé de la qualité de l’air">
        <article className="panel stat-card stat-cyan">
          <div className="stat-heading"><h2>Villes avec un EAQI récent</h2><span><Activity size={19} aria-hidden /></span></div>
          <strong className="stat-value">{freshAqi.length}</strong>
          <p>Sur {air?.total ?? cities.length} villes suivies</p>
        </article>
        <article className="panel stat-card stat-blue">
          <div className="stat-heading"><h2>EAQI moyen des villes à jour</h2><span><Wind size={19} aria-hidden /></span></div>
          <strong className="stat-value">{formatValue(meanAqi, air?.units.european_aqi ?? "EAQI")}</strong>
          <p>Moyenne descriptive, pas un indice national officiel</p>
        </article>
      </section>

      <section className="panel trend-panel" aria-labelledby="titre-classement">
        <div className="panel-heading"><div><h2 id="titre-classement">Classement des villes</h2>
          <p>Ordre décroissant de l’EAQI; catégorie et fraîcheur fournies par l’API.</p></div></div>
        {entries.length ? (
          <div className="table-scroll">
            <table className="data-table" data-testid="air-ranking">
              <thead><tr><th scope="col">Rang</th><th scope="col">Ville</th><th scope="col">EAQI</th>
                <th scope="col">Catégorie</th><th scope="col">Données</th></tr></thead>
              <tbody>{entries.map((entry, index) => (
                <tr key={entry.location_id}>
                  <td>{index + 1}</td>
                  <th scope="row"><Link href={`/air?ville=${encodeURIComponent(entry.location_id)}`}>{entry.city}</Link>
                    <small>{entry.region}</small></th>
                  <td>{formatValue(reading(entry.current?.readings, "european_aqi"), air?.units.european_aqi ?? "EAQI")}</td>
                  <td><span className="air-category">
                    {airCategories[entry.current?.european_aqi_category ?? ""] ?? "Indice indisponible"}
                  </span></td>
                  <td><FreshnessBadge status={entry.status} /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <Notice error={airResult.kind === "unavailable"}>
          {airResult.kind === "ok"
            ? "Aucune donnée de qualité de l’air disponible."
            : airResult.kind === "missing" ? "Le classement de qualité de l’air est absent." : "Classement des villes indisponible."}
        </Notice>}
      </section>

      {selectedCity && (
        <section className="panel city-chart-panel page-chart-panel" aria-labelledby="titre-detail-air">
          <div className="panel-heading"><div><h2 id="titre-detail-air">{selectedCity.city} · tendance horaire</h2>
            <p>{details?.source ?? "CAMS Europe"} · {current?.valid_at
              ? `estimation valide le ${formatTimestamp(current.valid_at, selectedCity.timezone)}`
              : "aucune estimation courante"}</p>
          </div><FreshnessBadge status={details?.status ?? "unavailable"} /></div>
          {detailResult?.kind === "unavailable" && <Notice error>Connexion aux mesures de cette ville indisponible.</Notice>}
          {details && hourlyPoints.length ? (
            <MetricChart label={`Indice européen de qualité de l’air à ${selectedCity.city}`}
              metric="EAQI" unit={details.units.european_aqi ?? "EAQI"} points={hourlyPoints} />
          ) : <Notice error={detailResult?.kind === "unavailable"}>
            {detailResult?.kind === "missing" || (details && !hourlyPoints.length)
              ? "Aucune tendance horaire disponible pour cette ville."
              : "Données horaires indisponibles."}
          </Notice>}
          {current && details && (
            <>
              <div className="trend-value">
                <strong>{formatValue(reading(current.readings, "european_aqi"), details.units.european_aqi ?? "EAQI")}</strong>
                <span>{airCategories[current.european_aqi_category ?? ""] ?? "Catégorie indisponible"}</span>
              </div>
              <dl className="metric-list pollutant-list">
                {pollutants.map(([key, label]) => (
                  <div key={key}><dt>{label}</dt>
                    <dd>{formatValue(reading(current.readings, key), details.units[key] ?? "—")}</dd></div>
                ))}
              </dl>
              <Source source={details.source} validAt={current.valid_at} timeZone={selectedCity.timezone} />
              <p className="retrieval-note">Données récupérées le {formatTimestamp(current.retrieved_at, selectedCity.timezone)}.</p>
            </>
          )}
        </section>
      )}
    </>
  );
}
