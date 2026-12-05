import { reading } from "../lib/display";
import type { City, Current } from "../lib/weather";
import { InteractiveFranceMap, type MapMarker } from "./interactive-france-map";

export function FranceMap({ cities, current, live = false }: {
  cities: City[];
  current: Map<string, Current>;
  live?: boolean;
}) {
  const markers: MapMarker[] = cities.map((city) => {
    const observation = current.get(city.location_id);
    return {
      id: city.location_id,
      city: city.city,
      longitude: city.longitude,
      latitude: city.latitude,
      status: observation?.status ?? "unavailable",
      temperature: reading(observation?.readings, "temperature_2m"),
      apparentTemperature: reading(observation?.readings, "apparent_temperature"),
    };
  });

  return (
    <section className={`panel map-panel${live ? " live-map-panel" : ""}`} aria-labelledby="titre-carte">
      <div className="panel-heading">
        <div><h2 id="titre-carte">Carte des relevés</h2>
          <p>Plan · relief · satellite · nuages</p>
        </div>
        <span className="map-count">{cities.length} villes</span>
      </div>
      <InteractiveFranceMap markers={markers} initialBase={live ? "relief" : "street"} initialClouds={live} />
      <div className="map-legend" aria-label="Légende des températures ressenties">
        <span><i className="pin-cold" /> ≤ 5 °C</span>
        <span><i className="pin-mid" /> 5 à 12 °C</span>
        <span><i className="pin-warm" /> &gt; 12 °C</span>
        <span><i className="pin-missing" /> Hors fraîcheur</span>
      </div>
      <p className="map-temperature-note">Satellite NASA du jour précédent · nuages infrarouges EUMETSAT · températures estimées Open-Meteo.</p>
    </section>
  );
}
