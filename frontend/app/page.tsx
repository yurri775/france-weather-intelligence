import {
  Activity, CloudRain, MapPin, Thermometer, ThermometerSnowflake, ThermometerSun, Wind,
} from "lucide-react";
import Link from "next/link";
import { CityList } from "../components/city-list";
import { FranceMap } from "../components/france-map";
import { Refresh } from "../components/refresh";
import { TemperatureChart } from "../components/temperature-chart";
import { Condition, FreshnessBadge, Notice, Source, Temperature } from "../components/weather-ui";
import { average, formatDay, formatTimestamp, formatValue, reading } from "../lib/display";
import { loadComparison, loadOverview, value } from "../lib/weather";

export default async function Overview({
  searchParams,
}: { searchParams: Promise<{ ville1?: string; ville2?: string }> }) {
  const [results, filters] = await Promise.all([loadOverview(), searchParams]);
  const [cityResult, currentResult, airResult, trendResult] = results;
  const cities = value(cityResult)?.items ?? [];
  const currentPage = value(currentResult);
  const observations = currentPage?.items ?? [];
  const byCity = new Map(observations.map((observation) => [observation.location_id, observation]));
  const paris = byCity.get("paris");
  const fresh = observations.filter((item) => item.status === "fresh");
  const temperatures = fresh.flatMap((item) => {
    const temp = reading(item.readings, "temperature_2m");
    return temp == null ? [] : [{ city: item.city, temp }];
  }).sort((a, b) => a.temp - b.temp);
  const cold = temperatures[0];
  const hot = temperatures.at(-1);
  const unit = currentPage?.units.temperature_2m ?? "°C";
  const updated = observations.flatMap((item) => item.retrieved_at ?? []).sort().at(-1);
  const regions = new Set(cities.map((city) => city.region));
  const rainfall = fresh.map((item) => reading(item.readings, "precipitation")).filter((n) => n != null);
  const rainCities = rainfall.filter((n) => n > 0).length;
  const air = value(airResult)?.items.filter((item) => item.status === "fresh") ?? [];
  const airValue = average(air.map((item) => reading(item.current?.readings, "european_aqi")));

  const historical = (value(trendResult) ?? []).slice(-14);
  const latestDay = historical.at(-1);
  const historyPoints = historical.map((day) => ({
    label: formatDay(day.local_date),
    temperature: day.mean_temperature_c,
  }));

  const ids = new Set(cities.map((city) => city.location_id));
  const id1 = filters.ville1 && ids.has(filters.ville1) ? filters.ville1
    : ids.has("lille") ? "lille" : cities[0]?.location_id;
  const requestedId2 = ids.has(filters.ville2 ?? "") ? filters.ville2
    : ids.has("marseille") ? "marseille" : undefined;
  const duplicateChoice = Boolean(id1 && filters.ville2 === id1);
  const id2 = requestedId2 && (requestedId2 !== id1 || duplicateChoice) ? requestedId2
    : cities.find((city) => city.location_id !== id1)?.location_id;
  const compareResult = id1 && id2 && !duplicateChoice ? await loadComparison([id1, id2]) : null;
  const comparison = compareResult && value(compareResult);

  const stats = [
    { label: "Moyenne des villes", amount: average(temperatures.map((item) => item.temp)),
      unit, detail: `${temperatures.length} villes avec température à jour`, icon: Thermometer, color: "blue" },
    { label: "Ville la plus chaude", amount: hot?.temp, unit, detail: hot?.city ?? "Aucun relevé récent",
      icon: ThermometerSun, color: "gold" },
    { label: "Ville la plus froide", amount: cold?.temp, unit, detail: cold?.city ?? "Aucun relevé récent",
      icon: ThermometerSnowflake, color: "cyan" },
    { label: "Vent moyen", amount: average(fresh.map((item) => reading(item.readings, "wind_speed_10m"))),
      unit: currentPage?.units.wind_speed_10m ?? "km/h", detail: "À 10 m du sol", icon: Wind, color: "blue" },
  ];

  return (
    <>
      <div className="page-intro">
        <div>
          <div className="page-kicker"><span className="kicker-line" /> France métropolitaine</div>
          <h1>Vue d’ensemble</h1>
          <p>{cities.length ? `${cities.length} villes suivies · ${regions.size} régions` : "Suivi météo des villes"}</p>
        </div>
        <div className="update-tools">
          <div className="update-status">
            {updated
              ? <time dateTime={updated}>Collecte du {formatTimestamp(updated)}</time>
              : <span>Collecte indisponible</span>}
            <span className={`update-dot${fresh.length ? " has-fresh" : ""}`}>{fresh.length} relevés à jour</span>
          </div>
          <Refresh />
        </div>
      </div>

      {(currentResult.kind !== "ok" || cityResult.kind !== "ok") && (
        <Notice error>Connexion à l’API météo indisponible. Réessaie avec Actualiser les données.</Notice>
      )}

      <div className="hero-grid">
        <section className="hero paris-backdrop" aria-labelledby="titre-paris">
          <div className="hero-top"><span><MapPin size={16} aria-hidden /> Île-de-France</span>
            <FreshnessBadge status={paris?.status ?? "unavailable"} /></div>
          <div className="hero-main">
            <h2 id="titre-paris">Paris</h2>
            <div className="hero-reading">
              <Temperature amount={reading(paris?.readings, "temperature_2m")} unit={unit} testId="overview-temperature" />
              <Condition code={reading(paris?.readings, "weather_code")} label size={30} />
            </div>
          </div>
          <div className="hero-bottom">
            <Source source={paris?.source ?? null} validAt={paris?.valid_at ?? null} testId="overview-source" />
            <Link className="primary-button" href="/villes/paris">Fiche de Paris</Link>
          </div>
        </section>
        <FranceMap cities={cities} current={byCity} />
      </div>

      <section className="stat-grid" aria-label="Conditions des villes avec relevés à jour">
        {stats.map((stat) => (
          <article className={`panel stat-card stat-${stat.color}`} key={stat.label}>
            <div className="stat-heading"><h2>{stat.label}</h2><span><stat.icon size={19} aria-hidden /></span></div>
            <strong className="stat-value">{formatValue(stat.amount, stat.unit)}</strong>
            <p>{stat.detail}</p>
          </article>
        ))}
      </section>

      <div className="report-grid">
        <section className="panel trend-panel" aria-labelledby="titre-tendance">
          <div className="panel-heading">
            <div><h2 id="titre-tendance">Tendance des villes suivies</h2><p>Moyenne quotidienne · ERA5</p></div>
            <Activity size={21} aria-hidden className="panel-symbol" />
          </div>
          {latestDay && (
            <div className="trend-value">
              <strong>{formatValue(latestDay.mean_temperature_c, "°C")}</strong>
              <span>{formatDay(latestDay.local_date)} · {latestDay.cities_available} villes couvertes</span>
            </div>
          )}
          {trendResult.kind === "ok"
            ? <TemperatureChart points={historyPoints} label="Moyennes quotidiennes des villes suivies, en Celsius" />
            : <Notice error>Historique des températures indisponible.</Notice>}
          <div className="secondary-readings">
            <div><CloudRain size={20} aria-hidden /><div><strong>Précipitations</strong>
              <span>{rainfall.length ? `${rainCities} villes sur ${rainfall.length} avec précipitations` : "Aucune mesure récente"}</span>
            </div></div>
            <div><Wind size={20} aria-hidden /><div><strong>Qualité de l’air</strong>
              <span>{airValue == null ? "Aucune estimation récente" : `${formatValue(airValue, "EAQI")} · moyenne des villes`}</span>
            </div></div>
          </div>
        </section>
        <CityList cities={cities} observations={observations} />
      </div>

      <section className="panel comparison-panel" id="comparaison" aria-labelledby="titre-comparaison">
        <div className="panel-heading"><div><h2 id="titre-comparaison">Comparer deux villes</h2>
          <p>Dernières températures modélisées</p></div><Thermometer size={22} aria-hidden className="panel-symbol" /></div>
        {cities.length >= 2 && (
          <form action="/#comparaison" method="get" className="compare-form">
            <label>Première ville<select name="ville1" defaultValue={id1}>
              {cities.map((city) => <option key={city.location_id} value={city.location_id}>{city.city}</option>)}
            </select></label>
            <label>Seconde ville<select name="ville2" defaultValue={id2}>
              {cities.map((city) => <option key={city.location_id} value={city.location_id}>{city.city}</option>)}
            </select></label>
            <button type="submit" className="primary-button">Comparer</button>
          </form>
        )}
        {comparison ? (
          <div className="compare-results" data-testid="compare-results">
            {comparison.cities.map((city) => (
              <div key={city.location_id}>
                <Link href={`/villes/${city.location_id}`}>{city.city}</Link>
                <strong>{formatValue(city.current?.temperature_c, unit)}</strong>
                <FreshnessBadge status={city.current?.status ?? "unavailable"} />
              </div>
            ))}
          </div>
        ) : <Notice>{duplicateChoice ? "Choisis deux villes distinctes." : "Comparaison indisponible."}</Notice>}
      </section>
    </>
  );
}
