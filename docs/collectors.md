# Contrat des collecteurs Open‑Meteo

| Collecte | Source et résolution | Variables et unités |
| --- | --- | --- |
| Conditions actuelles | API Forecast, un instant UTC et son intervalle fourni par l’API (en secondes) | Températures réelle et ressentie (°C), humidité et nuages (%), précipitations et pluie (mm), neige (cm), code WMO, pression de surface (hPa), vent et rafales (km/h), direction (°) |
| Prévisions | API Forecast, 168 points horaires à partir de l’heure de collecte en UTC et sept dates dans le fuseau de la ville | Horaire : température (°C), précipitations (mm), probabilité (%), vent et rafales (km/h), code WMO, indice UV. Journalier : températures min/max (°C), cumul des précipitations (mm), probabilité maximale (%), vent et rafales max (km/h), code WMO, UV max, lever et coucher du soleil (instants UTC en ISO 8601) |
| Historique | API Archive, modèle ERA5, pas horaire UTC, fenêtres de 14 jours au maximum | Mêmes champs que les conditions actuelles, à la résolution de l’archive, hormis les rafales |
| Qualité de l’air | API Air Quality, domaine CAMS Europe, 72 points horaires UTC | PM2,5, PM10, NO₂, O₃, SO₂ et CO (µg/m³), indice européen EAQI |

Les URL de source et les heures de récupération sont stockées en base. Le modèle ERA5 et le domaine CAMS Europe font également partie des données persistées. Open‑Meteo sélectionne les modèles des conditions actuelles et des prévisions. Les mesures absentes ou nulles sont stockées à null, et une valeur zéro reste zéro. La validation rejette les unités inattendues, les horizons incomplets et les timestamps horaires hors grille. Les dates journalières sont calculées à partir de l’offset fourni par l’API. Les instants solaires sont demandés en secondes Unix et convertis directement en UTC.

Le transport borne les tentatives à trois et réserve du quota avant chacune. Il respecte `Retry-After` en secondes ou en date HTTP. Lorsque l’attente dépasse quinze secondes, la requête échoue et les appels suivants du même collecteur restent suspendus jusqu’à la fin du délai. Les logs consignent la ville, la source, le numéro de tentative et le résultat. Le journal PostgreSQL enregistre le bilan de la collecte. Une requête en échec laisse en base les points précédemment écrits.

Vérification en WSL avec `make quality` et `bash scripts/check-run-log.sh`. Le premier lance des tests de contrat sur réponses simulées. Le second vérifie notamment la provenance et la conservation des données après trois timeouts avec PostgreSQL jetable.

Sources de référence : [Forecast](https://open-meteo.com/en/docs), [Archive ERA5](https://open-meteo.com/en/docs/historical-weather-api), [Air Quality](https://open-meteo.com/en/docs/air-quality-api).
