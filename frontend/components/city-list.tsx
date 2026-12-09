"use client";

import { MapPin, Search } from "lucide-react";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { reading } from "../lib/display";
import { formatMeasure, type Units } from "../lib/preferences";
import type { City, Current } from "../lib/weather";
import { Condition, FreshnessBadge, Notice } from "./weather-ui";

function normalized(text: string) {
  return text.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

const subscribeToHydration = () => () => {};

export function CityList({ cities, observations, units }: { cities: City[]; observations: Current[]; units: Units }) {
  const interactive = useSyncExternalStore(subscribeToHydration, () => true, () => false);
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState(false);
  const byCity = new Map(observations.map((observation) => [observation.location_id, observation]));
  const query = normalized(search.trim());
  const filtered = cities.filter((city) => normalized(`${city.city} ${city.region}`).includes(query));
  const visible = expanded || query ? filtered : filtered.slice(0, 5);

  return (
    <section className="panel city-panel" id="villes" aria-labelledby="titre-villes">
      <div className="panel-heading">
        <div><h2 id="titre-villes">Villes suivies</h2><p>{cities.length} villes dans le réseau</p></div>
        <MapPin size={21} aria-hidden className="panel-symbol" />
      </div>
      <label className="search-field" htmlFor="recherche">
        <Search size={17} aria-hidden />
        <span className="sr-only">Rechercher une ville ou une région</span>
        <input
          id="recherche"
          type="search"
          placeholder="Rechercher une ville"
          value={search}
          disabled={!interactive}
          onChange={(event) => setSearch(event.currentTarget.value)}
        />
      </label>
      <p className="sr-only" aria-live="polite">{filtered.length} résultat{filtered.length === 1 ? "" : "s"}</p>
      {!visible.length && <Notice>{query ? "Aucune ville ne correspond à la recherche." : "Le registre des villes est indisponible."}</Notice>}
      <ul className="city-list">
        {visible.map((city) => {
          const current = byCity.get(city.location_id);
          return (
            <li key={city.location_id}>
              <Link href={`/villes/${city.location_id}`}>
                <span className="city-list-name"><strong>{city.city}</strong><small>{city.region}</small></span>
                <span className="city-list-reading">
                  {current?.status === "stale" && <FreshnessBadge status="stale" />}
                  <Condition code={reading(current?.readings, "weather_code")} size={19} />
                  <strong>{formatMeasure(reading(current?.readings, "temperature_2m"), "°", units)}</strong>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      {!query && filtered.length > 5 && (
        <button className="text-button" type="button" disabled={!interactive} onClick={() => setExpanded(!expanded)} aria-expanded={expanded}>
          {expanded ? "Voir moins" : `Afficher les ${filtered.length} villes`}
        </button>
      )}
    </section>
  );
}
