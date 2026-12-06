import { reading } from "../lib/display";
import type { Units } from "../lib/preferences";
import type { AirSummary, City, Current } from "../lib/weather";
import { InteractiveFranceMap, type MapMarker } from "./interactive-france-map";

export function FranceMap({ cities, current, air, units, live = false }: {
  cities: City[];
  current: Map<string, Current>;
  air?: Map<string, AirSummary>;
  live?: boolean;
  units: Units;
}) {
  const markers: MapMarker[] = cities.map((city) => {
    const observation = current.get(city.location_id);
    const airSample = air?.get(city.location_id);
    return {
      id: city.location_id,
      city: city.city,
      region: city.region,
      longitude: city.longitude,
      latitude: city.latitude,
      status: observation?.status ?? "unavailable",
      temperature: reading(observation?.readings, "temperature_2m"),
      apparentTemperature: reading(observation?.readings, "apparent_temperature"),
      aqi: reading(airSample?.current?.readings, "european_aqi"),
      airStatus: airSample?.status ?? "unavailable",
      airCategory: airSample?.current?.european_aqi_category ?? null,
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
      <InteractiveFranceMap markers={markers} live={live} units={units} />
      <p className="map-temperature-note">Satellite NASA du jour précédent · nuages infrarouges EUMETSAT · températures estimées Open-Meteo.</p>
    </section>
  );
}
