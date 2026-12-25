# Progress

## 2026-12-03

- Audited the five existing empty files. Git was on `main`, with no commits or tracked files.
- WSL reported 12 CPUs, 7.7 GiB RAM and 948 GiB free disk space. The previous stack uses ports 5000, 8000, 8088 and 6379.
- Found Python 3.14.7, Node.js 24.19.0, npm 11.19.0, Git 2.53.0, Docker Engine 28.5.2 and Compose 2.40.3. Created a Python venv without pip because the collector has no third-party dependencies.
- Validated the configured 20 cities and 13 metropolitan regions. Coordinates are checked for valid ranges.
- Open-Meteo returned HTTP 200 for Paris and for all 20 cities on each of two subsequent runs. The Paris smoke test inserted one sample, the first nationwide run inserted 19 and the repeat inserted zero.
- `make test PYTHON=.venv/bin/python` passed five tests. Unit tests use synthetic responses and a memory-only database.
- Git ignore checks passed for `.env`, the local database and the virtual environment.

## Pending validation

The current checkpoint covers manual collection and SQLite persistence. The Compose scaffold remains empty. PostgreSQL, the runtime dependency matrix, provider-equivalent quota enforcement and the rest of the MVP remain pending. No remote publication was performed.

## PostgreSQL checkpoint

- Built the Python 3.13 collector and initialized PostgreSQL 16.13 under Compose with an internal warehouse network, a persistent volume and distinct admin, writer and reader credentials.
- Ran two real collections for 20 cities. The first inserted 20 rows, and the second inserted zero. Both finished with zero failures.
- Verified role permissions and restored all 20 samples into a temporary database. Restarted PostgreSQL and repeated the checks successfully.
- Confirmed the five existing Python tests pass and the local environment file is ignored with filesystem mode 600.

The remaining warehouse work includes history, forecasts, air quality, ingestion run tracking, and quota enforcement.

## Forecast checkpoint

- Applied migration 002 to the existing PostgreSQL volume and collected real forecasts for 20 cities.
- Verified 20 snapshots, 3,360 UTC hourly points and 140 daily rows. An immediate repeat inserted zero points and failed for zero cities.
- Seven Python tests passed, including series alignment and solar time conversion across the Paris daylight-saving switch. The current-conditions collector still succeeded for Paris.

## Open-Meteo budget checkpoint

- Applied migration 003 to the existing warehouse. Added transactional reservations for every attempt by the PostgreSQL collector, including retries.
- Verified one current request plus two forecast requests for Paris. The database recorded three HTTP attempts and 3.20 estimated equivalent calls. A container run with a one-call minute limit stopped before sending a current-weather request.
- All ten Python tests passed, including a simulated upstream 503 followed by a denied retry.

## ERA5 history checkpoint

- Applied migration 004 and validated real Open-Meteo ERA5 data from 2026-10-28 through 2026-11-26 inclusive.
- Verified 14,400 hourly records in PostgreSQL, exactly 720 for each of the 20 cities. An immediate rerun skipped all 60 complete windows, made no archive calls and inserted zero rows.
- All 13 Python tests passed, including date validation, chunking and archive quota accounting.

## Local current-weather API

- Started the FastAPI service and the periodic PostgreSQL collector with Compose. The first automatic collection inserted 20 current samples with zero failures.
- Verified health, all 20 cities, a fresh Paris sample, HTTP 404 for an unknown city and HTTP 422 for a malformed city ID. Confirmed port 8001 also responded from Windows.
- All 13 existing Python tests passed. The first automatic cycle was observed. The ten-minute interval is configured in the collector loop.

## Forecast and history API

- Rebuilt and started the API with dedicated forecast and history routes.
- Verified 168 hourly forecast points, seven local forecast dates and 24 ERA5 points for Paris on 2026-11-26. Invalid date ranges returned 422 and an unknown forecast city returned 404.
- Confirmed current-weather API coverage for 20 cities and reran all 13 Python tests successfully.

## Air quality checkpoint

- Collected CAMS Europe hourly estimates via Open-Meteo for all 20 cities. The 72-point Paris smoke test and 1,368 remaining writes produced 1,440 hourly points. An immediate repeat wrote zero rows and reported zero failures.
- Validated the API response for every city and the 404 response for an unknown city. All 15 Python unit tests passed.
- Collection is on demand. Regional aggregations and scheduled updates are pending.

## Reconciliation with the 22-phase specification

The full French specification is preserved in docs/cahier-des-charges.md. TASKS.md now tracks each phase and its outstanding acceptance criteria. The initial local collector, API and raw warehouse represent part of the MVP. Airflow, Next.js, the interactive map and GitHub Actions remain outstanding.

- Built five dbt PostgreSQL views across staging, intermediate and analytics. All five dbt data tests passed on the local warehouse.
- The regional FastAPI endpoint returned 13 regions and 20 contributing cities for 2026-11-25. The transformation averages the daily means of cities with complete hourly temperature coverage.
- The existing API checks for current conditions, forecasts, history and air quality passed. All 15 Python unit tests passed.

## Sprint supervision

The independent supervisor accepted S0.1 after rerunning the Python tests (15 passed), dbt data tests (5 passed) and live API checks (health OK, 20 distinct cities, 13 regions and 20 contributing cities for 2026-11-25). Verified that the tracker rejects a skipped task and a submission approved under the author's identity. S1.1 is open. See [the decision log](docs/revues-sprints.json).

## S1.1 — PostgreSQL ingestion journal

Accepted after independent replay of nine integration scenarios in a disposable database. Validated timestamps, row counts, duplicates, partial failures, quota stops, air-quality revisions, forecast points and partially completed historical windows. All 15 unit tests passed and the live API smoke checks passed. The first scheduled run after deployment reported 20 validated current samples, 20 unchanged and zero errors. Forced process termination and orphan reconciliation were not exercised in this review.

## S1.2 — 2026-12-04

Accepted by reviewer revue_s12. In a fresh Python 3.13 environment, Ruff passed, mypy reported no issues in 11 source files and Pytest passed all 15 tests. The reviewer independently reran the disposable PostgreSQL integration checks. A temporary registry supplied through --config added Angers; both the location metadata and the associated synthetic sample were verified in the database.

## S1.3 · Collector contract

Documented variables, units, time resolution and provenance in docs/collectors.md. The shared transport logs failed attempts with city and source. Hourly parsers check UTC alignment. Daily forecasts use the provider offset for date labels and Unix timestamps for sunrise and sunset.

Ruff and mypy passed and Pytest passed all 23 tests. Disposable PostgreSQL checks confirmed that all four collectors preserve valid rows after three simulated timeouts. Live Open-Meteo collections for Paris succeeded in all four modes. The forecast wrote 175 points, air quality wrote 72 points, and the 27 November archive wrote 24 points. The existing current sample was unchanged.

Independent review accepted S1.3. The reviewer reran Ruff, mypy, 23 Pytest tests, and the disposable PostgreSQL checks for provenance and retention of valid rows after three simulated timeouts in each of the four modes.

## S1.4 · Quotas, history recovery and retention

Accepted by independent reviewer revue_s14 on 2026-12-04. Ruff, mypy and 24 Pytest checks passed. In a disposable PostgreSQL database, two concurrent collectors shared a budget of one request. The blocked collector reported the retry deadline and a reservation succeeded after simulated expiry. The periodic collector test verified a 900-second wait under pressure and a return to the 600-second cadence. Abrupt termination preserved 336 history rows and the resumed backfill fetched only 48 remaining hours. Retention preview and removal matched for 384 old rows, one recent row remained, and a repeated removal deleted zero. The primary warehouse only ran a retention preview.

## S2.1 · Local Airflow runtime

Accepted by independent reviewer revue_s14 on 2026-12-04. Airflow 3.4.0 with LocalExecutor and dedicated PostgreSQL metadata started on fresh disposable volumes. Metadata migration, scheduler, DAG processor and API health passed. The protected DAG endpoint returned 401 without a token. The four runtime containers ran as non-root with zero effective capabilities and no mounted Docker socket. All 15 legacy unit tests passed.

The persistent local Airflow stack was started on port 8082. A Windows request verified healthy metadata, scheduler and DAG processor. Administrator authentication succeeded and the DAG list was empty as expected before S2.2. The weather API health endpoint still returned ok.

### Airflow restart recovery

After Docker restarted, the Airflow metadata container stayed stopped and Windows received an empty HTTP response on port 8082. Set the metadata service restart policy to unless-stopped and reused the existing volume. Verified HTTP 200 on the Airflow UI and its JavaScript from Windows, healthy metadata, scheduler and DAG processor, and a passing fresh-volume test that checks the restart policy.

## S2.2 · First scheduled weather DAG

Accepted by reviewer revue_s22 on 2026-12-04. The first DAG calls the existing collector with an explicit ingestion UUID and returns it as an XCom. Two consecutive automatic runs at 19:54 and 19:55 UTC succeeded during the one-minute verification window. Each processed 20 cities, left 20 previously stored samples unchanged, and logged zero errors. The review matched both UUIDs to PostgreSQL, confirmed zero duplicate samples and verified that the Airflow scheduler is the only active periodic collector. The normal ten-minute schedule was restored.

Ruff, mypy, 24 Pytest checks and the disposable PostgreSQL integration checks passed. The Airflow DAG route returned HTTP 200 from Windows and the weather API remained healthy.

## S2.3 · Forecast, air-quality and history DAGs

Accepted by reviewer revue_s22 on 2026-12-04. Airflow imported four active ingestion DAGs with zero import errors. Forecast and air quality ran for all 20 cities and received 3,500 and 1,440 points respectively. An explicit Paris backfill for 2026-10-27 inserted 24 hourly ERA5 points. A repeat skipped the completed window and received zero points.

Restarted the metadata database, Airflow scheduler and warehouse PostgreSQL. All four manual runs, their linked journal UUIDs and the 24 stored historical points were verified again. The API checks passed for all 20 cities. Ruff, mypy, 30 Pytest tests and the disposable PostgreSQL lifecycle checks passed. The reviewer also verified in memory that a quota stop does not trigger an Airflow retry.

## S2.4 · Airflow quality and maintenance

Accepted by reviewer revue_s22 on 2026-12-04. Six DAGs imported without errors. A stale-city fixture failed the quality task twice and triggered WEATHER_QUALITY_ALERT in the Airflow task logs. Inserting a fresh measurement made the next run succeed and skip the alert. The read-only retention task identified one older row and preserved both test rows.

The persistent local quality run reported 20 active cities with zero missing, stale, future or duplicate samples. A 90-day retention preview found zero eligible rows. Verified the weather_reader role and read-only transaction mode. Ruff, mypy on 12 source files and all 30 Pytest tests passed.

## S3.1 · Staging and intermediate weather models

Accepted by reviewer revue_s22 on 2026-12-04. Added five staging models for locations, current conditions, ERA5 history, forecasts and CAMS air quality, plus five intermediate models for hourly and daily weather, temperature anomalies, hourly air quality and the latest forecast. Migration 008 extends the dbt role's read access to the four additional weather and air sources. Added grain, unit, coverage and forecast tests.

Both the developer and reviewer ran dbt build on the local warehouse and reproduced it on a disposable database. Each build passed with 12 views and 25 tests. The fixtures verified 23-hour and 25-hour days, a missing hour, null and zero measurements, a temperature anomaly, and the selection of a single forecast snapshot. On the real warehouse, the reviewer matched the Paris current temperature to raw data and verified 168 hourly points and 7 daily points in the latest Paris snapshot.

The API check passed for 20 cities with air quality and Paris ERA5 history. The regional mart returned all 13 regions for 2026-11-25 after the build. A request during the reviewer's dbt build returned HTTP 503 while the regional view was being replaced. Check view availability during builds before scheduling them.

## S3.2 · Weather and air-quality marts

Accepted by reviewer revue_s32 on 2026-12-05. Delivered seven weather and air-quality analytics views for current samples, daily weather, city comparisons, latest weather forecasts, hourly CAMS Europe air quality, regional weather and national or regional temperature extremes. The comparison view includes the regional reference and trailing anomaly results. The extremes view preserves every tied city and uses days with complete temperature coverage.

Both the developer and reviewer built the warehouse and a disposable database with dbt. Each run passed with 17 views and 38 tests. Independent queries verified all seven marts and the API reader role. The historical comparison covered 20 cities and 13 regions each day from 2026-11-25 to 2026-11-27 and verified 85 rows of extremes. Independent SQL matched Lille and Marseille regional departures within 1e-8 °C and found the 2026-11-25 national extremes among monitored cities, at −1.6 °C in Lille and 17.2 °C in Ajaccio. Disposable fixtures verified tied cities, incomplete days, cities without a current sample, forecast snapshot consistency and European AQI band boundaries. API checks passed for all 20 cities.

## S3.3 · Pipeline health, data freshness and Airflow dbt integration

Accepted by reviewer revue_s32 on 2026-12-05. Delivered the pipeline health and data freshness marts with PostgreSQL read access for the API role. Independent SQL matched the latest attempt and previous success for all four ingestion pipelines and found 80 fresh city-dataset rows. The age limits are 45 minutes for current weather, 12 hours for forecasts, 36 hours for CAMS and nine days for ERA5. The forecasts and CAMS limits account for provider update cycles and the preservation of timestamps on unchanged data.

dbt passed 19 views and 48 data tests in the local warehouse and on a disposable database. Operational validation passed all four source freshness checks and 49 data tests. The disposable fixture emitted ERROR STALE and returned to PASS after a fresh sample. It also checked a partial attempt after a success and distinguished fresh, missing and future timestamps. Static dbt documentation was generated as data/dbt-docs.html.

During a brief one-minute test, two initial scheduled runs failed at dbt startup due to CLI option placement. After the fix, the automatic runs at 09:30 and 09:31 UTC completed collection, transformation and validation with ingestion UUIDs 4f3e9004-c51c-447b-869c-9e0015fec28e and cbb856b8-7e28-47f0-9bf4-15f16147c391. The runs processed 20 cities each with no duplicate samples. The ten-minute cadence was restored and confirmed after a restart.

The PostgreSQL materialization now replaces views in place. The regional API returned 13 regions and 20 cities in all 117 and 134 developer requests and 106 independent reviewer requests during three dbt builds. The weather API passed for all 20 cities. Ruff, mypy on 13 source files and all 30 Pytest tests passed.

## S4.1 · City, weather and air-quality API

Accepted by reviewer revue_s32 on 2026-12-05. Exposed the eight canonical city, weather and air-quality endpoints and added the warehouse readiness probe. List responses use stable city ID order with region and city-name or ID filters. Canonical weather responses include units and freshness or historical coverage. The five original readings endpoints retain their response shapes.

The reviewer reproduced both HTTP checks on the populated warehouse and verified the exact set of 16 GET paths in OpenAPI. Independent SQL and HTTP requests matched Lille and Valenciennes for Hauts-de-France on all three lists. Two one-item pages and an empty third page retained the correct total. The disposable warehouse and second API container verified missing and inactive cities, readiness before dbt and HTTP 503 after withdrawal of the test database. Ruff, mypy on 19 source files and all 30 Pytest tests passed.

## S4.2 · Weather analytics and pipeline read API

Accepted by reviewer revue_s42 on 2026-12-05. Delivered city comparison, national and regional aggregation, temperature extremes, pipeline health and dataset freshness routes. The regional route preserves its single-day contract. The analytics routes accept up to 31 local days and national means weight each region by the number of cities with complete daily temperature coverage. City comparisons preserve the requested order and can include current snapshots and historical daily metrics.

Independent SQL on the daily mart and the API agreed on 20 cities and 13 regions on 2026-11-25. The national mean was 7.5375 °C with extrema of −1.6 °C in Lille and 17.2 °C in Ajaccio. Checks covered comparison values, date bounds, filters and pagination. The disposable warehouse reproduced tied extremes, a partial pipeline, all four freshness states and HTTP 503 from the new and existing routes after removal of the test database. Legacy API checks, Ruff, mypy on 22 source files and all 30 Python tests passed. Swagger returned HTTP 200 from Windows and readiness returned ready.

## S5.1 · Next.js dashboard, overview and city details

Accepted by reviewer revue_s42 on 2026-12-05. Delivered the Next.js 16.5.0 App Router project, a responsive dark and light design system, the overview and city details. The server reads FastAPI for current conditions, forecasts, historical temperatures, comparisons and air quality. The overview includes a local Natural Earth outline with 20 city links, recent-observation statistics and city search. The city layout presents current readings, sunrise and sunset, hourly and seven-day forecasts, ERA5 history and CAMS Europe values.

The developer and reviewer ran lint, type checking, a production build and three Chromium tests. Browser checks covered data and source agreement, search, mobile keyboard navigation, theme persistence, comparison and the unknown-city page. The reviewer independently navigated from the overview to Paris and back, matching 5.5 °C, the exact source URL and 2026-12-05T11:00:00Z in FastAPI and the UI. The UI displayed the validity at 12:00 in Paris. Chromium dependencies were extracted to a temporary directory on Kali. Desktop and mobile screenshots were inspected. Both the overview and Paris returned HTTP 200 from Windows on port 3000.

## S5.2 · Live Map

Implemented a dedicated `/carte` route with a responsive interactive MapLibre map, OpenFreeMap street map, OpenTopoMap relief, previous-day NASA GIBS satellite imagery and an EUMETSAT infrared cloud overlay. Layers need no API key; the NASA image is not live satellite video. Markers link to city details, support keyboard navigation, use apparent temperature colors and label both air and apparent temperature. The existing city details already show Open-Meteo's apparent temperature in their measurement list.

GitHub research identified EarthLive's MapLibre approach to EUMETSAT cloud WMS and NASA GIBS imagery ([repository](https://github.com/JoaoMRB/EarthLive)); EUMETSAT's public WMS capabilities report no fees or access constraints. Implementation uses the documented services independently with visible attribution. `npm --prefix frontend run lint`, `typecheck`, `build` and `git diff --check` passed. The CLI Playwright suite cannot launch Chromium in Kali (`exitCode 127`); `ldd` identified missing NSS, NSPR, ATK, AT-SPI, Xdamage and ALSA libraries. The integrated browser verified the default relief/cloud layers, switching to satellite with NASA and EUMETSAT credits, 20 markers on desktop and at 390 px, exact correspondence of all 20 marker URLs to API city IDs, keyboard navigation to Valenciennes, 375 px document width and no console errors or visible map error. On 2026-12-05, after waiting for live weather data to load, browser checks clicked all 20 city markers and verified their detail pages at 1280 px and 390 px; keyboard activation of the Valenciennes marker also opened its detail page in both viewports. A Playwright regression test covers all map layers and city links. The first independent review of cd56dee was rejected. OpenTopoMap attribution covered Ajaccio at 1280 × 900 and Valenciennes overlapped Lille at 390 × 844. The reviewer also identified three missing requirements in the map brief.

Accepted by reviewer revue_s52 after correction on 2026-12-05. Credits moved, nearby marker targets are separated, and the full map offers region filters, air temperature, apparent temperature, EAQI and a local Natural Earth fallback without tile requests. The reviewer opened all 20 exact city pages by click at 1280 × 900 and by tap at 390 × 844. Keyboard navigation worked in both layouts. The Hauts-de-France filter matched Lille and Valenciennes, the AQI matched FastAPI, and the local map kept keyboard links. Lint, type checking, production build and four Playwright tests passed. The corrected map returned HTTP 200 from Windows on port 3018.

## Current weather revisions

On 2026-12-05, the API retained a first version for the 15:30 Europe/Paris validity instant after Open-Meteo revised five locations. At Lille the stored air and apparent values were 7.0 and 4.7 °C, while the provider response showed 7.4 and 5.3 °C. Migration 010 allows the ingestion role to update only the readings, interval and retrieval time of an existing point. The PostgreSQL and SQLite collectors persist changed values for the same key and keep identical repeats as unchanged. The PostgreSQL revision test also rejected an older write and verified the journal counters.

The 15:50 scheduled run persisted 13 revised rows and left seven unchanged. No duplicates were found. A subsequent comparison using the collector's exact Open-Meteo request matched air and apparent temperatures at the same validity instant for all 20 cities. Ruff, mypy, 31 Python tests, the disposable ingestion journal check, the warehouse restore and two scheduled collection/build/validation cycles passed.

## S5.3 · Forecast, Air Quality and Analytics

Added `/previsions` with 24-hour, 48-hour and seven-day hourly charts plus daily forecasts; `/air` with the monitored-city EAQI ranking, API-provided categories and hourly trend; and `/analyses` with 1-, 7- and 30-day national and regional trends, extremes and explicit partial-coverage notices. Added the three pages to navigation and documented them in the frontend README.

`npm --prefix frontend run lint`, `typecheck`, `build` and `git diff --check` passed. The integrated browser against the live local API showed 24, 48 and 168 forecast rows and seven daily cards; all 20 air-quality cities, Paris's API `moderate` category rendered as “Moyen”, and all 72 hourly AQI points. Analytics matched the API for national and Île-de-France trends over 1, 7 and 30 days: 0, 1 and 24 available rows respectively. The empty one-day state and partial-coverage messages were visible. For 7 and 30 days, chart values and the latest national extremes matched the API. At a 390 px viewport, the document width was 375 px.

State checks showed the stale badge (“Relevé ancien”), empty forecast and air-trend messages, and the API-outage notice on the air page. The Playwright CLI suite was attempted; all seven tests stopped before their assertions because Kali's Chromium could not load `libnspr4.so`. Manual integrated-browser checks covered the S5.3 routes, but do not replace a successful CLI suite.

Accepted by independent reviewer `s53-supervisor`. The reviewer reproduced the API comparisons: 168 Paris hourly forecasts and seven daily forecasts; 24/48/168 forecast rows and seven daily cards in the browser; 20 air-quality cities, matching API categories, EAQI 48 for Paris and 72 hourly AQI rows; analytics coverage of 0/1/24 rows for 1/7/30 days. Empty, partial, missing, stale and error states were checked, using an ephemeral mock API for failure cases. Lint, typecheck, production build and `git diff --check` passed. The Playwright CLI remains blocked before assertions by missing `libnspr4.so`.

## Vérification transversale après S5.3

Rejoué `bash scripts/check-airflow.sh` sur des volumes jetables : Airflow 3.4.0, migration PostgreSQL, API, scheduler et processeur DAG sains; accès API protégé, processus non-root, aucune capability effective ni socket Docker. Le script a supprimé ses conteneurs, volumes et réseaux de test.

Rejoué `bash scripts/check-api-fixtures.sh` avec succès : données manquantes, villes inactives, pipelines partiels/non exécutés, mesures anciennes/futures, égalités aux extrêmes, readiness avant dbt et réponses HTTP 503 pendant une indisponibilité PostgreSQL.

Après ces contrôles, l’API locale a renvoyé HTTP 200 pour `/health` et `/ready`. Les contrôles Python, dbt, ingestion, API et navigation navigateur déjà consignés plus haut restent réussis; ils n’ont pas tous été rejoués dans cette vérification. La suite Playwright en ligne de commande demeure non vérifiée à cause de `libnspr4.so` manquante. À l’instant du contrôle, le port frontend `3338` refusait les connexions alors que l’API sur `8001` était saine; les pages partagées sur `3338` ne prouvent donc pas que le frontend soit actuellement démarré.

## 2026-12-06 · Corrections après l’audit

- Les prévisions commencent à l’heure en cours. Les libellés horaires portent la date locale et les vues signalent les horizons partiels. Le collecteur demande 168 échéances UTC glissantes et le budget réutilise le calcul par journée équivalente. Collecte Open-Meteo vérifiée sur 20 villes, 3 500 points enregistrés, zéro échec.
- Les périodes d’analyse finissent à la dernière journée ERA5 disponible. Le 6 décembre, l’API annonce le 29 novembre et renvoie respectivement 1, 7 et 30 journées pour ces fenêtres. Les dates absentes restent à l’écran, les points isolés restent visibles et les ex æquo conservent leurs identités.
- Les lectures météo ignorent les échantillons futurs et le contrôle de fraîcheur continue de les signaler. Une nouvelle collecte air renouvelle la date de récupération des valeurs identiques sans révision. FastAPI et dbt évaluent l’heure CAMS courante et les relevés vides. Collecte réelle vérifiée sur les 20 villes, toutes à jour.
- La migration 011 permet à la vue dbt de distinguer les connexions actives et les exécutions interrompues. Migration appliquée sur le PostgreSQL local, modèles dbt reconstruits et API locale relancée. L’API répond `ready`.
- Contrôles réussis avec `make quality` (32 tests), `scripts/check-run-log.sh --lifecycle`, `scripts/check-api-fixtures.sh`, `scripts/check-dbt-staging.sh`, `dbt test` (48 tests), les contrôles d’API réels et le lint, le typage, le build et Playwright (7/7) en copie isolée.
- Revue indépendante par `revue_correctifs`, verdict accepté. Reproduction en PostgreSQL jetable sous les rôles lecteur et collecteur. Chromium avec API synthétique a vérifié la journée locale, les couvertures partielles, les trous ERA5 et les ex æquo, les états vide et HTTP 503 ainsi que l’indice zéro.
- Le cycle Airflow de 15 h 40 (heure de Paris) a rencontré le nouveau modèle avant l’application de la migration 011. Après application, les deux tâches dbt ont été rejouées sur la collecte existante. `EXPECT_DBT=1 bash scripts/check-weather-dag.sh` confirme les cycles de 15 h 30 et de 15 h 40, les UUID conservés et l’absence de doublons. S5.4 reste la prochaine tâche du journal.

## S5.4 · Opérations et paramètres · 2026-12-06

- `/operations` affiche les états des services, les compteurs d’ingestion, les six DAG suivis, les derniers échecs et le résultat de la validation dbt. La fraîcheur et les sources sont affichées par ville. Le compte Airflow `weather-dashboard` est en lecture seule et son secret généré est conservé dans `frontend/.env.local`, ignoré par Git.
- `/parametres` conserve le thème sur le navigateur. Les paramètres de température, vent, ville favorite et actualisation sont enregistrés pour les visites suivantes. Le choix des unités se répercute sur les températures et le vent affichés. L’accueil, les prévisions et l’air prennent la ville favorite en compte.
- Contrôles de développement réussis avec ESLint, TypeScript, le build Next.js, `make quality` (32 tests) et Playwright (9/9). La vérification SQL a confirmé les compteurs de quatre collecteurs. Deux cycles Airflow ont enchaîné collecte, dbt et validation avec le même UUID et zéro doublon.
- Revue `revue_s54` acceptée. Build indépendant, deux scénarios navigateur ciblés, comparaison aux journaux PostgreSQL et Airflow et six cas du script de configuration reproduits. Les deux pages répondent également depuis Windows sur le port local 3000.

## S6.1 · Installation, persistance et restauration · 2026-12-06

- Le README décrit désormais la séquence complète depuis les secrets et les volumes neufs jusqu’au tableau de bord. `scripts/check-installation.py` reproduit le démarrage dans deux projets Docker temporaires et utilise des ports de test automatiquement attribués. Les services habituels conservent leurs ports.
- Le premier essai a collecté des données réelles pour 20 villes, dont 14 400 observations ERA5, 3 500 points de prévision et 1 440 points CAMS Europe. dbt a réussi les 19 modèles et 48 tests. Le cycle Airflow a relié la collecte et la validation dbt à la même exécution.
- Les empreintes des neuf tables brutes sont identiques avant et après le redémarrage de PostgreSQL, puis après la restauration. L’archive PostgreSQL conserve les propriétaires et les droits. Le contrôle `ready` fonctionne avec le rôle API lecteur sur la base restaurée.
- Le collecteur SQLite historique a enregistré Paris en parallèle. L’API actuelle, le tableau de bord et le Redis de l’ancien projet sont restés joignables. L’ancien Superset, sur le port 8088, était en boucle de redémarrage dès le premier contrôle. Son conteneur a conservé son identifiant.
- Revue indépendante `revue_s61` acceptée. Deuxième installation propre et restauration complète reproduites (archive de 460 835 octets), avec test SQL des droits et vérification de l’API. npm ci et build réussis, Accueil, Opérations et Paramètres à HTTP 200. Suppression des conteneurs, volumes et réseaux des deux installations de test confirmée.

## S6.2 · Parcours de bout en bout et accessibilité · 2026-12-09

- Playwright exécute la suite sur Chromium desktop et Pixel 7. Les huit pages sont contrôlées dans les thèmes clair et sombre avec axe. Le lien d’évitement, les marqueurs de carte et le défilement au clavier des tableaux sont vérifiés.
- Le scan a conduit à corriger le contraste des commandes actives et des boutons, le nom accessible du lien d’accueil et la navigation des zones de carte et de tableaux. Le changement de fraîcheur du relevé principal est annoncé dans une région de statut.
- `make coverage` a exécuté 32 tests et mesuré 55 % sur le code de collecte, avec mesure des branches. `python3 scripts/check-weather-outage.py` a mesuré 84 % de couverture FastAPI sur le scénario. Après un relevé valide de 7,8 °C et un vieillissement simulé d’une heure, trois délais d’attente provoquent un échec de collecte sans écriture. Le même relevé reste visible avec le badge « Relevé ancien » dans les deux interfaces et sur les deux profils.
- Revue `revue_s62` acceptée. Build et Playwright indépendants vérifiés, 36 tests sur 36 et quatre parcours du scénario de panne. Les ressources d’essai ont été supprimées et l’API habituelle a répondu HTTP 200.

## S6.3 · Revue de sécurité · 2026-12-09

- L'API et le tableau de bord envoient les en-têtes de sécurité. L’API refuse les origines tierces via CORS et limite la taille et la cadence des requêtes. Le projet renforce les droits des conteneurs API, collecteur et dbt.
- PostgreSQL passe de 16.13 à 16.16. L'API et le collecteur utilisent Debian Trixie. L'image dbt Debian 11 est remplacée par un build local. Le build Next.js et les 38 tests Playwright sont passés sur ordinateur et Pixel 7.
- Revue indépendante `revue_s62` acceptée. 32 tests Python, droits SQL, cinq entrées invalides, CORS, 405/414/429, rotation de quatre mots de passe et reconnexion API/dbt reproduits. Airflow retourne 401 en accès anonyme, 200 au lecteur et 403 en modification.
- Gitleaks, npm audit et pip-audit sont passés. Les cinq scans Trivy ont été reproduits. Zéro alerte critique pour l'API, le collecteur et dbt. Deux restent dans PostgreSQL et six dans Airflow. Le [rapport de sécurité](docs/security.md) détaille les alertes, la rotation et les limites du déploiement local.
- L'installation de régression a chargé les 20 villes, passé les 67 contrôles dbt, relié la collecte Airflow au journal et vérifié la restauration et les droits. Les trois pages de démarrage ont répondu HTTP 200 après mise à jour de l'adresse Airflow dans la configuration jetable. Le script limite désormais le redémarrage au scheduler et vérifie la stabilité du port de l'API Airflow.

## Déploiement versionné, panne et restauration · 2026-12-25

- Images Docker estampillées par SHA de commit : label OCI `org.opencontainers.image.revision`, tags explicites par commit, `WEATHER_VERSION`, route API `/version`, en-tête `X-Weather-Version` et version affichée dans le pied de page Next.js. Aucun tag `latest` n’est utilisé ; les valeurs locales par défaut sont `:local`.
- `scripts/deploy.py` construit depuis un export `git archive` du commit, déploie dans un projet Compose isolé, réutilise le volume PostgreSQL et enregistre l’état pour permettre le retour arrière. `scripts/check-deployment.py` a exécuté le parcours A `f7f5640` → B `a56e595` → A avec collecte Open-Meteo réelle pour Paris : versions API/page vérifiées à chaque étape, Paris à 10,8 °C (`fresh`), empreinte des neuf tables brutes inchangée, durées 60,13 s, 47,16 s et 43,06 s, total 154,27 s. Le projet jetable a été nettoyé.
- Le scénario de panne rejoue désormais trois phases contrôlées : relevé frais à 7,8 °C avec badge « À jour », collecteur en échec après trois timeouts sans écriture avec relevé conservé et badge « Relevé ancien », puis reprise avec nouveau relevé à 9,2 °C et badge « À jour ». Six tests Playwright desktop/mobile passent (2 par phase) et la couverture FastAPI atteint 84 %. La base et le conteneur de test sont supprimés.
- `scripts/check-restore.py` restaure l’entrepôt réel dans une base séparée `weather_restore_a68596ff` (archive de 4 320 244 octets) : 4 501 relevés actuels, 24 984 heures ERA5, 537 exécutions d’ingestion, droits `weather_reader` en lecture sans écriture, empreintes des neuf tables brutes identiques. Durées mesurées : `pg_dump` 1,98 s, `createdb` 0,92 s, `pg_restore` 4,50 s, total 34,28 s. La base temporaire est supprimée, la source reste disponible. Le même parcours passe sur le déploiement fixture isolé du scénario CI (1 relevé, 1 exécution, total 5,94 s).
- Workflow GitHub Actions `.github/workflows/ci.yml` ajouté pour Python, frontend, data/dbt/DAGs, panne Playwright, Docker/déploiement/restauration/Trivy et sécurité, avec Dependabot. Vérifications locales : `make quality` et `make coverage` (32 tests, 55 %), lint/typecheck/build frontend, `check-dbt-staging.sh` (67 contrôles), `check-api-fixtures.sh`, `check-run-log.sh`, `check-dags.sh` (6 DAGs), `check-security-runtime.py`, Gitleaks, `pip-audit` et `npm audit`.
- Fiche de preuve : [docs/deploiement-demo.md](docs/deploiement-demo.md). Commandes de tournage : [docs/demo-video.md](docs/demo-video.md). Le premier run GitHub Actions et la vidéo de 3 minutes restent à confirmer ; Terraform et Kubernetes restent hors périmètre de ce lot Compose.
