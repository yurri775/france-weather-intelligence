import { FranceMap } from "../../components/france-map";
import { Notice } from "../../components/weather-ui";
import { loadOverview, value } from "../../lib/weather";
import { readPreferences } from "../../lib/user-settings";

export default async function LiveMapPage() {
  const [[cityResult, currentResult, airResult], preferences] = await Promise.all([loadOverview(), readPreferences()]);
  const cities = value(cityResult)?.items ?? [];
  const observations = value(currentResult)?.items ?? [];
  const byCity = new Map(observations.map((observation) => [observation.location_id, observation]));

  const air = new Map((value(airResult)?.items ?? []).map((sample) => [sample.location_id, sample]));

  return (
    <>
      <div className="page-intro">
        <h1>Live Map</h1>
        <p>Localisation et températures actuelles des villes suivies.</p>
      </div>
      {cityResult.kind !== "ok" || currentResult.kind !== "ok" ? (
        <Notice error>Connexion à l’API météo indisponible. Réessaie depuis cette page.</Notice>
      ) : (
        <FranceMap cities={cities} current={byCity} air={air} units={preferences} live />
      )}
    </>
  );
}
