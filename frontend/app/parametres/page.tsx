import { ThemeSelect } from "../../components/theme-select";
import { Notice } from "../../components/weather-ui";
import { readPreferences } from "../../lib/user-settings";
import { loadCities, value } from "../../lib/weather";
import { savePreferences } from "./actions";

export default async function SettingsPage({
  searchParams,
}: { searchParams: Promise<{ etat?: string }> }) {
  const [preferences, citiesResult, params] = await Promise.all([readPreferences(), loadCities(), searchParams]);
  const cities = value(citiesResult)?.items ?? [];

  return (
    <>
      <div className="page-intro"><div><h1>Paramètres</h1></div></div>
      {params.etat === "enregistre" && <p role="status" className="notice">Préférences enregistrées.</p>}
      {params.etat === "erreur" && <Notice error>Impossible d’enregistrer la ville favorite.</Notice>}
      <form className="panel settings-form" action={savePreferences}>
        <fieldset>
          <legend>Affichage</legend>
          <ThemeSelect />
          <label>Température
            <select name="temperature" defaultValue={preferences.temperature}>
              <option value="celsius">Celsius (°C)</option>
              <option value="fahrenheit">Fahrenheit (°F)</option>
            </select>
          </label>
          <label>Vitesse du vent
            <select name="wind" defaultValue={preferences.wind}>
              <option value="kmh">Kilomètres par heure (km/h)</option>
              <option value="mph">Miles par heure (mph)</option>
            </select>
          </label>
        </fieldset>
        <fieldset>
          <legend>Tableau de bord</legend>
          <label>Ville favorite
            {citiesResult.kind === "ok" ? (
              <select name="favorite" defaultValue={preferences.favorite}>
                <option value="">Aucune ville favorite</option>
                {cities.map((city) => <option key={city.location_id} value={city.location_id}>{city.city}</option>)}
              </select>
            ) : <><input type="hidden" name="favorite" value={preferences.favorite} /><span>Registre des villes indisponible.</span></>}
          </label>
          <label>Actualisation des données
            <select name="refresh" defaultValue={preferences.autoRefresh ? "auto" : "manual"}>
              <option value="auto">Automatique toutes les 5 minutes</option>
              <option value="manual">Manuelle</option>
            </select>
          </label>
        </fieldset>
        <button type="submit" className="primary-button">Enregistrer</button>
      </form>
    </>
  );
}
