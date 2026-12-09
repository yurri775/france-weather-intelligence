"use client";

import Link from "next/link";
import type { Map as MapLibreMap, Marker as MapLibreMarker, StyleSpecification } from "maplibre-gl";
import { useEffect, useId, useRef, useState } from "react";
import outline from "../lib/france.json";
import { airCategories, formatValue } from "../lib/display";
import { displayNumber, formatMeasure, type Units } from "../lib/preferences";
import type { Freshness } from "../lib/weather";

export interface MapMarker {
  id: string;
  city: string;
  region: string;
  longitude: number;
  latitude: number;
  status: Freshness;
  temperature: number | null;
  apparentTemperature: number | null;
  aqi: number | null;
  airStatus: Freshness;
  airCategory: string | null;
}

type Metric = "temperature" | "apparent" | "air";
type MapView = { region: string; metric: Metric };

const openFreeMapStyle = "https://tiles.openfreemap.org/styles/liberty";
const openTopoMapStyle: StyleSpecification = {
  version: 8,
  sources: {
    opentopomap: {
      type: "raster",
      tiles: ["https://a.tile.opentopomap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: '© <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA), © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, SRTM',
    },
  },
  layers: [{ id: "opentopomap", type: "raster", source: "opentopomap" }],
};
const nasaBase = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best";

function nasaSatelliteStyle(): StyleSpecification {
  const day = new Date();
  day.setUTCDate(day.getUTCDate() - 1);
  const date = day.toISOString().slice(0, 10);
  return {
    version: 8,
    sources: {
      satellite: {
        type: "raster",
        tiles: [`${nasaBase}/VIIRS_NOAA20_CorrectedReflectance_TrueColor/default/${date}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`],
        tileSize: 256,
        maxzoom: 9,
        attribution: 'Imagery © <a href="https://earthdata.nasa.gov/gibs">NASA GIBS</a>',
      },
    },
    layers: [{ id: "satellite", type: "raster", source: "satellite" }],
  };
}

function addCloudLayer(map: MapLibreMap, visible: boolean) {
  if (!map.getSource("eumetsat-clouds")) {
    map.addSource("eumetsat-clouds", {
      type: "raster",
      tiles: [
        "https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.1.1&request=GetMap&layers=mumi:worldcloudmap_ir108&styles=&format=image/png&transparent=true&srs=EPSG:3857&width=256&height=256&bbox={bbox-epsg-3857}",
      ],
      tileSize: 256,
      maxzoom: 6,
      attribution: 'Cloud imagery © <a href="https://www.eumetsat.int/">EUMETSAT</a>',
    });
  }
  if (!map.getLayer("eumetsat-clouds")) {
    map.addLayer({
      id: "eumetsat-clouds",
      type: "raster",
      source: "eumetsat-clouds",
      layout: { visibility: visible ? "visible" : "none" },
      paint: { "raster-opacity": 0.65 },
    });
  } else {
    map.setLayoutProperty("eumetsat-clouds", "visibility", visible ? "visible" : "none");
  }
}

function markerLabel(marker: MapMarker, metric: Metric, units: Units) {
  const status = metric === "air" ? marker.airStatus : marker.status;
  const freshness = status === "stale" ? " · relevé ancien" : status === "unavailable" ? " · relevé indisponible" : "";
  if (metric === "air") {
    const category = airCategories[marker.airCategory ?? ""];
    const detail = category ? ` · ${category}` : "";
    return `${marker.city} · ${formatValue(marker.aqi, "EAQI")}${detail}${freshness}`;
  }
  return `${marker.city} · air ${formatMeasure(marker.temperature, "°C", units)} · ressenti ${formatMeasure(marker.apparentTemperature, "°C", units)}${freshness}`;
}

function markerClass(marker: MapMarker, metric: Metric) {
  if (metric === "air") {
    if (marker.airStatus !== "fresh" || marker.aqi == null) return "pin-missing";
    return marker.aqi <= 40 ? "pin-air-low" : marker.aqi <= 60 ? "pin-air-mid" : "pin-air-high";
  }
  const temperature = metric === "temperature" ? marker.temperature : marker.apparentTemperature;
  if (marker.status !== "fresh" || temperature == null) return "pin-missing";
  return temperature <= 5 ? "pin-cold" : temperature <= 12 ? "pin-mid" : "pin-warm";
}

function project(longitude: number, latitude: number) {
  return { left: `${(longitude + 5.85) / 16.25 * 100}%`, top: `${(51.6 - latitude) / 10.65 * 100}%` };
}

function LocalMap({ markers, metric, units }: { markers: MapMarker[]; metric: Metric; units: Units }) {
  return (
    <div className="map-stage local-map-stage" role="region" aria-label="Carte locale des villes suivies">
      <div className="local-map-projection">
        {outline.map((ring, index) => {
          const points = ring.map(([longitude, latitude]) => {
            const point = project(longitude, latitude);
            return `${point.left} ${point.top}`;
          }).join(",");
          return <div key={index} className="local-map-outline" style={{ clipPath: `polygon(${points})` }} aria-hidden />;
        })}
        {markers.map((marker) => {
          const label = markerLabel(marker, metric, units);
          return (
            <Link key={marker.id} href={`/villes/${encodeURIComponent(marker.id)}`}
              className={`map-pin ${markerClass(marker, metric)}`}
              style={project(marker.longitude, marker.latitude)} aria-label={label} title={label}>
              <span className="map-pin-dot" aria-hidden />
              <span className="pin-tooltip" aria-hidden>{label}</span>
            </Link>
          );
        })}
      </div>
      <a className="local-map-source" href="https://www.naturalearthdata.com/">Natural Earth</a>
    </div>
  );
}

function applyMarker(element: HTMLElement, marker: MapMarker, view: MapView, units: Units) {
  const label = markerLabel(marker, view.metric, units);
  const markerStyles = ["pin-cold", "pin-mid", "pin-warm", "pin-missing", "pin-air-low", "pin-air-mid", "pin-air-high"];
  element.hidden = Boolean(view.region && marker.region !== view.region);
  element.classList.remove(...markerStyles);
  element.classList.add(markerClass(marker, view.metric));
  element.setAttribute("aria-label", label);
  element.title = label;
  const tooltip = element.querySelector(".pin-tooltip");
  if (tooltip) tooltip.textContent = label;
}

function fitVisible(map: MapLibreMap, markers: MapMarker[], region: string) {
  const visible = markers.filter((marker) => !region || marker.region === region);
  if (!visible.length) return;
  const longitudes = visible.map((marker) => marker.longitude);
  const latitudes = visible.map((marker) => marker.latitude);
  map.fitBounds(
    [[Math.min(...longitudes), Math.min(...latitudes)], [Math.max(...longitudes), Math.max(...latitudes)]],
    { padding: 48, maxZoom: region ? 8 : 6, duration: 0 },
  );
}

const markerOffsets: [number, number][] = [
  [0, 0], [30, 0], [-30, 0], [0, 30], [0, -30],
  [24, 24], [-24, 24], [24, -24], [-24, -24],
];

function separateMarkers(
  map: MapLibreMap, markers: MapMarker[], pins: Map<string, MapLibreMarker>, region: string,
) {
  const placed: [number, number][] = [];
  for (const marker of markers) {
    if (region && marker.region !== region) continue;
    const pin = pins.get(marker.id);
    if (!pin) continue;
    const { x, y } = map.project([marker.longitude, marker.latitude]);
    const offset = markerOffsets.find(([dx, dy]) =>
      placed.every(([px, py]) => Math.hypot(x + dx - px, y + dy - py) >= 28),
    ) ?? markerOffsets[0];
    pin.setOffset(offset);
    placed.push([x + offset[0], y + offset[1]]);
  }
}

export function InteractiveFranceMap({
  markers,
  live,
  units,
}: { markers: MapMarker[]; live: boolean; units: Units }) {
  const initialBase = live ? "relief" : "street";
  const initialClouds = live;
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const pinsRef = useRef(new Map<string, MapLibreMarker>());
  const [view, setView] = useState<MapView>({ region: "", metric: "apparent" });
  const viewRef = useRef(view);
  const [local, setLocal] = useState(false);
  const regionLabel = useId();
  const metricLabel = useId();
  const regions = [...new Set(markers.map((marker) => marker.region))].sort((a, b) => a.localeCompare(b, "fr"));
  const visible = markers.filter((marker) => !view.region || marker.region === view.region);
  const [base, setBase] = useState<"street" | "relief" | "satellite">(initialBase);
  const baseRef = useRef<"street" | "relief" | "satellite">(initialBase);
  const [cloudsVisible, setCloudsVisible] = useState(initialClouds);
  const cloudsVisibleRef = useRef(initialClouds);
  const [mapError, setMapError] = useState(false);

  useEffect(() => {
    if (local) return;
    let disposed = false;
    let map: MapLibreMap | null = null;
    const pins = pinsRef.current;

    async function initialize() {
      try {
        const { Map, Marker, NavigationControl, AttributionControl, setWorkerUrl } = await import("maplibre-gl");
        if (disposed || !containerRef.current) return;

        setWorkerUrl(new URL("../node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);
        map = new Map({
          container: containerRef.current,
          style: baseRef.current === "relief"
            ? openTopoMapStyle
            : baseRef.current === "satellite" ? nasaSatelliteStyle() : openFreeMapStyle,
          center: [2.2137, 46.2276],
          zoom: 5,
          minZoom: 4,
          maxZoom: 16,
          locale: {
            "NavigationControl.ZoomIn": "Zoomer",
            "NavigationControl.ZoomOut": "Dézoomer",
          },
          attributionControl: false,
        });
        mapRef.current = map;
        map.addControl(new NavigationControl({ showCompass: false }), "top-right");
        map.addControl(new AttributionControl({ compact: true }), "bottom-left");
        const activeMap = map;
        map.on("style.load", () => addCloudLayer(activeMap, cloudsVisibleRef.current));

        for (const marker of markers) {
          const element = document.createElement("a");
          element.href = `/villes/${encodeURIComponent(marker.id)}`;
          element.className = "map-pin";

          const dot = document.createElement("span");
          dot.className = "map-pin-dot";
          dot.setAttribute("aria-hidden", "true");
          const tooltip = document.createElement("span");
          tooltip.className = "pin-tooltip";
          tooltip.setAttribute("aria-hidden", "true");
          element.append(dot, tooltip);
          applyMarker(element, marker, viewRef.current, units);
          const pin = new Marker({ element, anchor: "center" })
            .setLngLat([marker.longitude, marker.latitude])
            .addTo(map);
          pins.set(marker.id, pin);
        }

        fitVisible(map, markers, viewRef.current.region);
        const placePins = () => separateMarkers(activeMap, markers, pins, viewRef.current.region);
        placePins();
        activeMap.on("move", placePins);

        map.on("error", () => {
          if (!disposed) setMapError(true);
        });
      } catch {
        if (!disposed) setLocal(true);
      }
    }

    void initialize();
    return () => {
      disposed = true;
      pins.clear();
      map?.remove();
      mapRef.current = null;
    };
  }, [markers, local, units]);

  function updateView(next: MapView) {
    const regionChanged = next.region !== viewRef.current.region;
    viewRef.current = next;
    setView(next);
    for (const marker of markers) {
      const pin = pinsRef.current.get(marker.id);
      if (pin) applyMarker(pin.getElement(), marker, next, units);
    }
    const map = mapRef.current;
    if (map && regionChanged) {
      fitVisible(map, markers, next.region);
      separateMarkers(map, markers, pinsRef.current, next.region);
    }
  }

  function toggleLocal() {
    setMapError(false);
    setLocal((isLocal) => !isLocal);
  }

  function chooseBase(next: "street" | "relief") {
    baseRef.current = next;
    setBase(next);
    mapRef.current?.setStyle(next === "street" ? openFreeMapStyle : openTopoMapStyle);
  }

  function chooseSatellite() {
    baseRef.current = "satellite";
    setBase("satellite");
    mapRef.current?.setStyle(nasaSatelliteStyle());
  }

  function toggleClouds() {
    const next = !cloudsVisibleRef.current;
    cloudsVisibleRef.current = next;
    setCloudsVisible(next);
    const map = mapRef.current;
    if (map?.isStyleLoaded()) addCloudLayer(map, next);
  }

  return (
    <>
      {live && <div className="map-toolbar">
        <label><span id={regionLabel}>Région</span>
          <select aria-labelledby={regionLabel} value={view.region} onChange={(event) => updateView({ ...view, region: event.target.value })}>
            <option value="">Toutes les régions</option>
            {regions.map((region) => <option key={region} value={region}>{region}</option>)}
          </select>
        </label>
        <label><span id={metricLabel}>Indicateur</span>
          <select aria-labelledby={metricLabel} value={view.metric} onChange={(event) => {
            const metric = event.target.value;
            if (metric === "temperature" || metric === "apparent" || metric === "air") updateView({ ...view, metric });
          }}>
            <option value="temperature">Température de l’air</option>
            <option value="apparent">Température ressentie</option>
            <option value="air">Qualité de l’air · EAQI</option>
          </select>
        </label>
        <button type="button" className="text-button" onClick={toggleLocal}>
          {local ? "Fonds interactifs" : "Carte locale"}
        </button>
      </div>}
      <div className="map-frame">
        {local ? <LocalMap markers={visible} metric={view.metric} units={units} /> : <>
          <div className="map-layer-switch" role="group" aria-label="Fond de carte">
            <button type="button" aria-pressed={base === "street"} onClick={() => chooseBase("street")}>Plan</button>
            <button type="button" aria-pressed={base === "relief"} onClick={() => chooseBase("relief")}>Relief</button>
            <button type="button" aria-label="Satellite, image NASA du jour précédent" aria-pressed={base === "satellite"} onClick={chooseSatellite}>Satellite</button>
            <button type="button" aria-label="Nuages infrarouges EUMETSAT" aria-pressed={cloudsVisible} onClick={toggleClouds}>Nuages</button>
          </div>
          <div ref={containerRef} className="map-stage" role="region" aria-label="Carte interactive des villes suivies" />
          {mapError && <p className="map-error" role="status">Une couche cartographique est indisponible.
            {!live && <button className="text-button" type="button" onClick={toggleLocal}>Afficher la carte locale</button>}
          </p>}
        </>}
      </div>
      <div className="map-legend" aria-label={view.metric === "air" ? "Légende EAQI" : "Légende des températures"}>
        {view.metric === "air" ? <>
          <span><i className="pin-air-low" /> ≤ 40 EAQI</span>
          <span><i className="pin-air-mid" /> 40 à 60 EAQI</span>
          <span><i className="pin-air-high" /> &gt; 60 EAQI</span>
        </> : <>
          <span><i className="pin-cold" /> ≤ {formatMeasure(5, "°C", units)}</span>
          <span><i className="pin-mid" /> {displayNumber(5, "°C", units)} à {formatMeasure(12, "°C", units)}</span>
          <span><i className="pin-warm" /> &gt; {formatMeasure(12, "°C", units)}</span>
        </>}
        <span><i className="pin-missing" /> Ancien ou manquant</span>
      </div>
    </>
  );
}
