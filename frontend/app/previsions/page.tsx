import { CloudRain, Wind } from "lucide-react";
import Link from "next/link";
import { MetricChart } from "../../components/temperature-chart";
import { Condition, FreshnessBadge, Notice } from "../../components/weather-ui";
import { formatDay, formatTimestamp, formatValue, reading } from "../../lib/display";
import { loadCities, loadForecast, value } from "../../lib/weather";
import { displayNumber, displayUnit, formatMeasure } from "../../lib/preferences";
import { readPreferences } from "../../lib/user-settings";

const periods = [
  { hours: 24, label: "24 heures" },
  { hours: 48, label: "48 heures" },
  { hours: 168, label: "7 jours" },
] as const;

export default async function ForecastPage({
  searchParams,
}: { searchParams: Promise<{ ville?: string; heures?: string }> }) {
  const [filters, citiesResult, preferences] = await Promise.all([searchParams, loadCities(), readPreferences()]);
  const cities = value(citiesResult)?.items ?? [];
  const selectedCity = cities.find((city) => city.location_id === filters.ville)
    ?? cities.find((city) => city.location_id === preferences.favorite)
    ?? cities.find((city) => city.location_id === "paris")
    ?? cities[0];
  const period = periods.find((item) => String(item.hours) === filters.heures) ?? periods[0];
  const invalidCity = Boolean(filters.ville && !cities.some((city) => city.location_id === filters.ville));
  const invalidPeriod = Boolean(filters.heures && !periods.some((item) => String(item.hours) === filters.heures));
  const forecastResult = selectedCity ? await loadForecast(selectedCity.location_id) : null;
  const forecast = forecastResult ? value(forecastResult) : null;
  const now = new Date();
  const start = new Date(now);
  start.setUTCMinutes(0, 0, 0);
  const end = new Date(start);
  end.setUTCHours(end.getUTCHours() + period.hours);
  const hours = forecast?.hourly.filter((point) => {
    const time = new Date(point.valid_at);
    return time >= start && time < end;
  }) ?? [];
  const localToday = new Intl.DateTimeFormat("sv-SE", {
    timeZone: selectedCity?.timezone ?? "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(now);
  const daily = forecast?.daily.filter((day) => day.local_date >= localToday).slice(0, 7) ?? [];
  const sourceUnit = forecast?.hourly_units.temperature_2m ?? "°C";
  const unit = displayUnit(sourceUnit, preferences);

  return (
    <>
      <div className="page-intro">
        <div>
          <div className="page-kicker"><span className="kicker-line" /> Prévisions locales</div>
          <h1>Prévisions météo</h1>
          <p>Échéances horaires et tendances quotidiennes issues de l’API météo.</p>
        </div>
      </div>

      <section className="panel page-filter-panel" aria-label="Filtres des prévisions">
        <form action="/previsions" method="get" className="page-filter-form">
          <label>Ville
            <select name="ville" defaultValue={selectedCity?.location_id ?? ""} required>
              {cities.map((city) => <option key={city.location_id} value={city.location_id}>{city.city}</option>)}
            </select>
          </label>
          <label>Période horaire
            <select name="heures" defaultValue={String(period.hours)}>
              {periods.map((item) => <option key={item.hours} value={item.hours}>{item.label}</option>)}
            </select>
          </label>
          <button className="primary-button" type="submit">Afficher</button>
        </form>
      </section>

      {invalidCity && <Notice error>Ville inconnue : sélectionne une ville du registre.</Notice>}
      {invalidPeriod && <Notice error>Période inconnue : sélectionne 24 h, 48 h ou 7 jours.</Notice>}
      {citiesResult.kind !== "ok" && <Notice error>Liste des villes indisponible.</Notice>}

      {selectedCity && forecast ? (
        <>
          <section className="panel city-chart-panel page-chart-panel" aria-labelledby="titre-horaire">
            <div className="panel-heading">
              <div><h2 id="titre-horaire">{selectedCity.city} · prochaines {period.label}</h2>
                <p>À partir de l’heure en cours · prévision récupérée le {formatTimestamp(forecast.retrieved_at, selectedCity.timezone)}</p>
              </div>
              <FreshnessBadge status={forecast.status} />
            </div>
            <MetricChart
              label={`Prévisions horaires à ${selectedCity.city}, en ${unit}`}
              metric="Température"
              unit={unit}
              points={hours.map((point) => ({
                label: formatTimestamp(point.valid_at, selectedCity.timezone),
                value: displayNumber(reading(point.readings, "temperature_2m"), sourceUnit, preferences),
              }))}
            />
            {hours.length < period.hours && <Notice>{hours.length} échéances disponibles sur {period.hours}.</Notice>}
          </section>

          <section className="panel city-chart-panel page-chart-panel" aria-labelledby="titre-quotidien">
            <div className="panel-heading"><div><h2 id="titre-quotidien">Prévisions quotidiennes</h2>
              <p>Minimale, maximale, pluie et vent · 7 jours</p></div><CloudRain size={21} aria-hidden className="panel-symbol" /></div>
            {daily.length ? (
              <ul className="forecast-strip forecast-details">
                {daily.map((day) => (
                  <li key={day.local_date}>
                    <time dateTime={day.local_date}>{formatDay(day.local_date, true)}</time>
                    <Condition code={reading(day.readings, "weather_code")} size={25} />
                    <div>
                      <span>{formatMeasure(reading(day.readings, "temperature_2m_min"), forecast.daily_units.temperature_2m_min ?? "°C", preferences)}</span>
                      <strong>{formatMeasure(reading(day.readings, "temperature_2m_max"), forecast.daily_units.temperature_2m_max ?? "°C", preferences)}</strong>
                    </div>
                    <span className="rain-chance"><CloudRain size={14} aria-hidden />
                      {formatValue(reading(day.readings, "precipitation_probability_max"),
                        forecast.daily_units.precipitation_probability_max ?? "%")}
                    </span>
                    <span className="forecast-wind"><Wind size={14} aria-hidden />
                      {formatMeasure(reading(day.readings, "wind_speed_10m_max"), forecast.daily_units.wind_speed_10m_max ?? "km/h", preferences)}
                    </span>
                    <span className="forecast-wind">
                      Rafales {formatMeasure(reading(day.readings, "wind_gusts_10m_max"),
                        forecast.daily_units.wind_gusts_10m_max ?? "km/h", preferences)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : <Notice>Aucune prévision quotidienne disponible.</Notice>}
            {daily.length > 0 && daily.length < 7 && <Notice>{daily.length} journées disponibles sur 7.</Notice>}
          </section>

          <p className="source-note">Prévisions estimées, non garanties. <Link href={`/villes/${selectedCity.location_id}`}>Voir la fiche de {selectedCity.city}</Link>.</p>
        </>
      ) : (
        <section className="panel empty-panel">
          <Notice error={forecastResult?.kind === "unavailable"}>
            {forecastResult?.kind === "unavailable"
              ? "Connexion aux prévisions indisponible."
              : forecastResult?.kind === "missing"
                ? "Aucune prévision disponible pour cette ville."
                : "Les prévisions ne sont pas disponibles."}
          </Notice>
        </section>
      )}
    </>
  );
}
