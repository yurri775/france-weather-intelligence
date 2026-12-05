"use client";

import type { Map as MapLibreMap, StyleSpecification } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import { formatValue } from "../lib/display";
import type { Freshness } from "../lib/weather";

export interface MapMarker {
  id: string;
  city: string;
  longitude: number;
  latitude: number;
  status: Freshness;
  temperature: number | null;
  apparentTemperature: number | null;
}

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

function markerLabel(marker: MapMarker) {
  const freshness = marker.status === "stale" ? " · relevé ancien"
    : marker.status === "unavailable" ? " · relevé indisponible" : "";
  return `${marker.city} · ${formatValue(marker.temperature, "°C")} · ressenti ${formatValue(marker.apparentTemperature, "°C")}${freshness}`;
}

function markerClass(marker: MapMarker) {
  if (marker.status !== "fresh") return "pin-missing";
  const felt = marker.apparentTemperature ?? marker.temperature;
  if (felt == null) return "pin-missing";
  return felt <= 5 ? "pin-cold" : felt <= 12 ? "pin-mid" : "pin-warm";
}

export function InteractiveFranceMap({
  markers,
  initialBase,
  initialClouds,
}: {
  markers: MapMarker[];
  initialBase: "street" | "relief";
  initialClouds: boolean;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const [base, setBase] = useState<"street" | "relief" | "satellite">(initialBase);
  const baseRef = useRef<"street" | "relief" | "satellite">(initialBase);
  const [cloudsVisible, setCloudsVisible] = useState(initialClouds);
  const cloudsVisibleRef = useRef(initialClouds);
  const [mapError, setMapError] = useState(false);

  useEffect(() => {
    let disposed = false;
    let map: MapLibreMap | null = null;

    async function initialize() {
      try {
        const { Map, Marker, NavigationControl, LngLatBounds, setWorkerUrl } = await import("maplibre-gl");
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
          attributionControl: { compact: true },
        });
        mapRef.current = map;
        map.addControl(new NavigationControl({ showCompass: false }), "top-right");
        const activeMap = map;
        map.on("style.load", () => addCloudLayer(activeMap, cloudsVisibleRef.current));

        for (const marker of markers) {
          const element = document.createElement("a");
          element.href = `/villes/${encodeURIComponent(marker.id)}`;
          element.className = `map-pin ${markerClass(marker)}`;
          element.setAttribute("aria-label", markerLabel(marker));
          element.title = markerLabel(marker);

          const dot = document.createElement("span");
          dot.className = "map-pin-dot";
          dot.setAttribute("aria-hidden", "true");
          const tooltip = document.createElement("span");
          tooltip.className = "pin-tooltip";
          tooltip.textContent = markerLabel(marker);
          tooltip.setAttribute("aria-hidden", "true");
          element.append(dot, tooltip);

          new Marker({ element, anchor: "center" })
            .setLngLat([marker.longitude, marker.latitude])
            .addTo(map);
        }

        if (markers.length) {
          const bounds = new LngLatBounds();
          for (const marker of markers) bounds.extend([marker.longitude, marker.latitude]);
          map.fitBounds(bounds, { padding: 48, maxZoom: 6 });
        }

        map.on("error", () => {
          if (!disposed) setMapError(true);
        });
      } catch {
        if (!disposed) setMapError(true);
      }
    }

    void initialize();
    return () => {
      disposed = true;
      map?.remove();
      mapRef.current = null;
    };
  }, [markers]);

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
    <div className="map-frame">
      <div className="map-layer-switch" role="group" aria-label="Fond de carte">
        <button type="button" aria-pressed={base === "street"} onClick={() => chooseBase("street")}>Plan</button>
        <button type="button" aria-pressed={base === "relief"} onClick={() => chooseBase("relief")}>Relief</button>
        <button type="button" aria-label="Satellite, image NASA du jour précédent" aria-pressed={base === "satellite"} onClick={chooseSatellite}>Satellite</button>
        <button type="button" aria-label="Nuages infrarouges EUMETSAT" aria-pressed={cloudsVisible} onClick={toggleClouds}>Nuages</button>
      </div>
      <div ref={containerRef} className="map-stage" aria-label="Carte interactive des villes suivies" />
      {mapError && <p className="map-error" role="status">Une couche cartographique est indisponible. Les marqueurs restent accessibles au clavier.</p>}
    </div>
  );
}
