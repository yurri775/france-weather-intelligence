import {
  CloudRain, Droplets, Gauge, MapPin, Sunrise, Sunset, Thermometer, Wind,
} from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Refresh } from "../../../components/refresh";
import { TemperatureChart } from "../../../components/temperature-chart";
import { Condition, FreshnessBadge, Notice, Source, Temperature } from "../../../components/weather-ui";
import { airCategories, average, formatClock, formatDay, formatTimestamp, formatValue, reading } from "../../../lib/display";
import { loadCity, value } from "../../../lib/weather";
import { displayNumber, displayUnit, formatMeasure } from "../../../lib/preferences";
import { readPreferences } from "../../../lib/user-settings";

function localDate(date: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat("fr-FR", {
    timeZone, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(date);
  return ["year", "month", "day"].map((key) => parts.find((part) => part.type === key)?.value).join("-");
}

export default async function CityDetails({ params }: { params: Promise<{ city: string }> }) {
  const { city: id } = await params;
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id) || id.length > 80) notFound();
  const [readings, preferences] = await Promise.all([loadCity(id), readPreferences()]);
  const [cityResult, currentResult, forecastResult, historyResult, airResult] = readings;
  if (cityResult.kind === "missing") notFound();

  const city = value(cityResult);
  if (!city) return (
    <div className="page-intro"><div><h1>Ville indisponible</h1>
      <Notice error>Connexion à l’API météo indisponible.</Notice>
      <Link href="/" className="primary-button">Vue d’ensemble</Link></div><Refresh automatic={preferences.autoRefresh} /></div>
  );

  const conditions = value(currentResult);
  const unit = conditions?.units?.temperature_2m ?? "°C";
  const forecast = value(forecastResult);
  const air = value(airResult);
  const history = value(historyResult);
  const now = new Date();
  const hour = now.getTime() - now.getTime() % 3_600_000;
  const sun = forecast?.daily.find((day) => day.local_date === localDate(now, city.timezone));
  const sunrise = sun?.readings.sunrise;
  const sunset = sun?.readings.sunset;
  const hours = (forecast?.hourly ?? []).filter((point) => new Date(point.valid_at).getTime() >= hour).slice(0, 24);
  const historyDays = new Map<string, (number | null)[]>();
  for (const point of history?.hourly ?? []) {
    const day = point.valid_at.slice(0, 10);
    const values = historyDays.get(day) ?? [];
    values.push(reading(point.readings, "temperature_2m"));
    historyDays.set(day, values);
  }
  const metrics = [
    { key: "apparent_temperature", title: "Ressenti", unit: "°C", icon: Thermometer },
    { key: "relative_humidity_2m", title: "Humidité", unit: "%", icon: Droplets },
    { key: "surface_pressure", title: "Pression", unit: "hPa", icon: Gauge },
    { key: "wind_speed_10m", title: "Vent", unit: "km/h", icon: Wind },
    { key: "wind_gusts_10m", title: "Rafales", unit: "km/h", icon: Wind },
    { key: "precipitation", title: "Précipitations", unit: "mm", icon: CloudRain },
  ];
  const pollution = [
    ["pm2_5", "PM2,5"], ["pm10", "PM10"], ["nitrogen_dioxide", "NO₂"],
    ["ozone", "Ozone"], ["sulphur_dioxide", "SO₂"], ["carbon_monoxide", "CO"],
  ];

  return (
    <>
      <div className="page-intro city-intro">
        <div>
          <div className="crumb"><Link href="/">Vue d’ensemble</Link><span aria-hidden>/</span><span>{city.city}</span></div>
          <h1>{city.city}</h1>
          <p><MapPin size={17} aria-hidden /> {city.region}</p>
        </div>
        <Refresh automatic={preferences.autoRefresh} />
      </div>

      <div className="city-conditions">
        <section className={`hero city-hero ${id === "paris" ? "paris-backdrop" : ""}`} aria-labelledby="titre-conditions">
          <div className="hero-top"><span>Conditions actuelles</span><FreshnessBadge status={conditions?.status ?? "unavailable"} announce /></div>
          <div className="hero-main">
            <h2 id="titre-conditions" className="sr-only">Conditions actuelles à {city.city}</h2>
            <div className="hero-reading">
              <Temperature amount={displayNumber(reading(conditions?.readings, "temperature_2m"), unit, preferences)}
                unit={displayUnit(unit, preferences)} testId="city-temperature" />
              <Condition code={reading(conditions?.readings, "weather_code")} label size={34} />
            </div>
            <Source source={conditions?.source ?? null} validAt={conditions?.valid_at ?? null}
              timeZone={city.timezone} testId="city-source" />
          </div>
          {currentResult.kind !== "ok" && <Notice error>Relevé actuel indisponible.</Notice>}
        </section>
        <section className="panel conditions-panel" aria-labelledby="titre-mesures">
          <div className="panel-heading"><h2 id="titre-mesures">Détail du relevé</h2><Gauge size={21} aria-hidden className="panel-symbol" /></div>
          <dl className="metric-list">
            {metrics.map((metric) => (
              <div key={metric.key}>
                <dt><metric.icon size={17} aria-hidden />{metric.title}</dt>
                <dd>{formatMeasure(reading(conditions?.readings, metric.key), conditions?.units?.[metric.key] ?? metric.unit, preferences)}</dd>
              </div>
            ))}
          </dl>
          <dl className="sun-times">
            <div><dt><Sunrise size={18} aria-hidden /> Lever</dt>
              <dd>{typeof sunrise === "string" ? formatClock(sunrise, city.timezone) : "—"}</dd></div>
            <div><dt><Sunset size={18} aria-hidden /> Coucher</dt>
              <dd>{typeof sunset === "string" ? formatClock(sunset, city.timezone) : "—"}</dd></div>
          </dl>
        </section>
      </div>

      <section className="panel city-chart-panel" aria-labelledby="titre-heures">
        <div className="panel-heading"><div><h2 id="titre-heures">Prochaines 24 heures</h2>
          {forecast && <p>Open-Meteo · collecté le {formatTimestamp(forecast.retrieved_at, city.timezone)}</p>}
        </div>{forecast && <FreshnessBadge status={forecast.status} />}</div>
        {forecast
          ? <TemperatureChart label={`Prévisions horaires à ${city.city}`} units={preferences}
              points={hours.map((point) => ({
                label: formatClock(point.valid_at, city.timezone), temperature: reading(point.readings, "temperature_2m"),
              }))} />
          : <Notice error={forecastResult.kind === "unavailable"}>Prévisions horaires indisponibles.</Notice>}
      </section>

      <section className="panel city-chart-panel" aria-labelledby="titre-semaine">
        <div className="panel-heading"><div><h2 id="titre-semaine">Prévisions sur 7 jours</h2>
          <p>Minimale, maximale et probabilité de pluie</p></div><CloudRain size={21} aria-hidden className="panel-symbol" /></div>
        {forecast?.daily.length ? (
          <ul className="forecast-strip">
            {forecast.daily.slice(0, 7).map((day) => (
              <li key={day.local_date}>
                <time dateTime={day.local_date}>{formatDay(day.local_date, true)}</time>
                <Condition code={reading(day.readings, "weather_code")} size={27} />
                <div><span>{formatMeasure(reading(day.readings, "temperature_2m_min"), "°", preferences)}</span>
                  <strong>{formatMeasure(reading(day.readings, "temperature_2m_max"), "°", preferences)}</strong></div>
                <span className="rain-chance"><Droplets size={15} aria-hidden />
                  {formatValue(reading(day.readings, "precipitation_probability_max"), "%")}</span>
              </li>
            ))}
          </ul>
        ) : <Notice error={forecastResult.kind === "unavailable"}>Prévisions quotidiennes indisponibles.</Notice>}
      </section>

      <div className="city-history-air">
        <section className="panel city-chart-panel" aria-labelledby="titre-historique">
          <div className="panel-heading"><div><h2 id="titre-historique">Historique des températures</h2>
            <p>Moyenne des relevés par jour UTC · ERA5</p></div><Thermometer size={21} aria-hidden className="panel-symbol" /></div>
          {history ? <TemperatureChart label={`Historique ERA5 des températures à ${city.city}`} units={preferences}
            points={[...historyDays].map(([day, values]) => ({ label: formatDay(day), temperature: average(values) }))} />
            : <Notice error={historyResult.kind === "unavailable"}>Historique indisponible.</Notice>}
        </section>
        <section className="panel city-chart-panel air-panel" aria-labelledby="titre-air">
          <div className="panel-heading"><div><h2 id="titre-air">Qualité de l’air</h2><p>CAMS Europe</p></div>
            <FreshnessBadge status={air?.status ?? "unavailable"} /></div>
          {air?.current ? (
            <>
              <div className="trend-value"><strong>{formatValue(reading(air.current.readings, "european_aqi"), air.units.european_aqi)}</strong>
                <span>{airCategories[air.current.european_aqi_category ?? ""] ?? "Indice indisponible"}</span></div>
              <dl className="metric-list">
                {pollution.map(([key, title]) => (
                  <div key={key}><dt>{title}</dt><dd>{formatValue(reading(air.current?.readings, key), air.units[key])}</dd></div>
                ))}
              </dl>
              <Source source={air.source} validAt={air.current.valid_at} timeZone={city.timezone} />
            </>
          ) : <Notice error={airResult.kind === "unavailable"}>Estimation indisponible pour cette heure.</Notice>}
        </section>
      </div>
    </>
  );
}