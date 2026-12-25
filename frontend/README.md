# Météo Intelligence · France

Dedicated pages are available at `/previsions`, `/air` and `/analyses`. Forecasts include hourly views of 24, 48 and 168 hours from the current hour, daily high/low temperatures, precipitation probability and wind. Air quality ranks monitored cities using the API-provided European AQI categories and shows hourly AQI and pollutant details for a selected city. Analytics compares daily monitored-city averages with a selected region over 1, 7 or 30 days ending at the latest available ERA5 day. Gaps remain visible, and tied daily extremes list each city. These are modeled or warehouse-derived values, not official nationwide measurements.

The dashboard reads the FastAPI warehouse API from the Next.js server. It includes the overview, city search and comparison, and city details with current conditions, forecasts, temperatures and air quality. Interactive maps show the monitored cities and link each marker to its city details.

Run the commands below from the repository root in WSL. Node.js 20.9 or later and the working local weather API are required.

```sh
docker compose --profile live up -d --wait api
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open [the dashboard](http://127.0.0.1:3000). Set `WEATHER_API_URL` in `frontend/.env.local` if FastAPI uses a different address. The browser uses the Next.js site and Next.js calls the upstream API. Data requests read the warehouse and do not trigger external collection.

The overview includes the compact Live Map and [/carte](http://127.0.0.1:3000/carte) provides the larger interactive map view, opening with topographic relief and EUMETSAT cloud cover. Every city marker links to its detail page and is keyboard accessible. MapLibre GL JS offers an OpenFreeMap street map, OpenTopoMap relief, a NASA GIBS satellite image from the previous UTC day, and an EUMETSAT infrared cloud overlay. These layers require no API key; they are imagery/data layers rather than a live Google satellite feed. Attribution is displayed in the map controls. The full map can filter cities by region and color points by modeled air temperature, apparent temperature or the CAMS Europe AQI. The tooltip identifies the metric and marks older readings. The local Natural Earth map keeps the same city links and indicators without tile requests.

For a production build and the desktop and mobile dashboard checks, use the commands below. Playwright starts and stops its own production server unless `DASHBOARD_URL` points to a running instance. On a minimal WSL installation, Chromium also needs the Linux NSS, NSPR, ATK, AT-SPI, ALSA and X11 runtime libraries.

```sh
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
npm --prefix frontend exec -- playwright install chromium --only-shell
npm --prefix frontend run test:dashboard
```

The suite uses Playwright’s desktop Chromium and Pixel 7 profiles. The automated accessibility scan runs on eight pages with both colour themes and checks the WCAG A and AA rules supported by axe-core. The keyboard checks cover the skip link and map pins. [Playwright accessibility testing](https://playwright.dev/docs/accessibility-testing)

Le pied de page affiche `WEATHER_VERSION` (`data-testid="deployed-version"`). En développement local, la valeur par défaut est `dev` ; les images Docker et `scripts/deploy.py` injectent le SHA du commit déployé.

Current weather cards show the API's data freshness and validity timestamp. Overview averages and rankings use the cities with recent observations. The daily trend comes from historical ERA5 data and identifies the number of cities covered. The air-quality index uses the available CAMS Europe estimates.

## Opérations et paramètres

La page `/operations` affiche les compteurs d’ingestion et la fraîcheur provenant de FastAPI. Elle consulte aussi l’état des services Airflow. Pour voir les dernières exécutions, les échecs et le résultat de la validation dbt, démarre la pile Airflow et configure son compte en lecture depuis WSL.

```sh
bash scripts/start-airflow-weather.sh
python3 scripts/init-dashboard-airflow.py
```

Le script configure uniquement le serveur Next.js dans `frontend/.env.local`. Le compte `weather-dashboard` a le rôle Airflow `viewer` et un mot de passe généré par Airflow. Redémarre Next.js si le serveur tournait déjà. Un environnement avec une autre instance Airflow peut fournir `AIRFLOW_API_URL`, `AIRFLOW_UI_URL`, `AIRFLOW_READ_USER` et `AIRFLOW_READ_PASSWORD`. [Authentification de l’API Airflow](https://airflow.apache.org/docs/apache-airflow/3.4.0/core-concepts/auth-manager/simple/token.html)

La page `/parametres` conserve le thème sur le navigateur. Les unités, la ville favorite et le mode d’actualisation sont conservés dans un cookie de préférences. La ville favorite ouvre ses conditions à l’accueil et est sélectionnée par défaut dans les prévisions et la qualité de l’air.

## Visual assets

The local outline `lib/france.json` contains the metropolitan rings extracted from Natural Earth 1:50m Admin 0 Countries v5.1.2. The coordinates retain their original order and are rounded to four decimal places. [Source data](https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_50m_admin_0_countries.geojson) · [Public-domain terms](https://www.naturalearthdata.com/about/terms-of-use/)

The built-in ImageGen tool generated the Paris blue-hour illustration, optimized as `public/paris-bleu.webp`. Prompt:

> Use case: photorealistic-natural. A wide 2.4:1 background photograph for a French premium weather dashboard: a believable elevated view across the Seine and Paris at blue hour, with a low cloud ceiling, silvery blue cloud texture, a finely detailed distant Eiffel Tower positioned in the right third, and subtle amber streetlights reflected in the river. Documentary photography, deep navy blue at the left with quiet negative space for an overlay, gently brighter cool indigo on the right, no intense saturation. City low in frame, overcast sky occupies the upper half, natural texture and moody but legible exposure. Edge-to-edge image only, no typography, signage, UI, graphic overlays, or watermark.
