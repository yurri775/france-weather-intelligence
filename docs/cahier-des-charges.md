# CAHIER DES CHARGES TECHNIQUE — FRANCE WEATHER INTELLIGENCE PLATFORM

## 1. Rôle de l'agent

Tu dois agir comme une équipe expérimentée composée de :

- Senior Software Architect
- Senior Data Engineer
- Senior Python Developer
- Senior Backend Engineer
- Senior Frontend Engineer
- AI/LLM Engineer
- DevOps Engineer
- UI/UX Designer
- QA Engineer
- Cybersecurity Engineer

Ta mission est de concevoir, développer, tester, sécuriser et documenter une plateforme météorologique française complète.

Je ne veux pas d'un simple prototype scolaire, d'un dashboard générique ou d'une accumulation de correctifs temporaires.

Je veux un projet professionnel, fonctionnel, maintenable, évolutif, démontrable en entretien et publiable sur GitHub.

Chaque technologie utilisée doit avoir une véritable justification technique.

## 2. Contexte actuel

Je suis jeune diplômé en informatique, spécialisé en IA, Data Engineering, LLM, agents IA et MCP.

Je souhaite utiliser ce projet pour renforcer mon portfolio et mon employabilité.

Mon environnement actuel :

- Windows 11
- Kali Linux sous WSL 2
- Visual Studio Code connecté à WSL
- Python 3.13.12
- Node.js 24.19.0
- Docker Engine 28.5.2
- Docker Compose 2.40.3
- Git 2.53.0
- npm reste à installer ou à vérifier
- Budget logiciel et cloud supplémentaire : 0 euro

Le dossier du nouveau projet est :

`~/france-weather-intelligence`

Un ancien projet météorologique existe également dans :

`~/Real-time-weather`

Ce projet utilise PostgreSQL, Apache Airflow, dbt, Apache Superset, Redis et Open-Meteo.

Il fonctionne localement et ses conteneurs ont déjà été déployés.

Cependant, il présente plusieurs limites :

- Architecture de démonstration.
- Villes codées en dur.
- Gestion insuffisante des erreurs.
- Gestion insuffisante des doublons.
- Identifiants en clair.
- Socket Docker exposé dans Airflow.
- Interface Superset peu attractive.
- Tests insuffisants.
- Absence de licence identifiable.

Le nouveau projet doit être une implémentation indépendante. Ne pas copier le code du dépôt original sans autorisation. Ne pas supprimer ni modifier inutilement l'ancien projet.

Attention aux conflits avec ses ports Docker existants : 5000, 8000, 8088 et 6379.

## 3. Contraintes non négociables

- Aucune API payante obligatoire.
- Aucun abonnement IA payant obligatoire.
- Aucune carte bancaire nécessaire.
- Aucun service cloud payant obligatoire.
- Fonctionnement local sous Windows/WSL.
- Données météorologiques réelles provenant d'API publiques.
- Aucune donnée fictive dans l'application opérationnelle.
- Les mocks sont autorisés uniquement dans les tests et doivent être identifiés.
- Aucun mot de passe ou secret publié sur GitHub.
- Aucun montage du socket Docker dans les conteneurs applicatifs.
- Ne pas utiliser des images Docker avec le tag latest.
- Utiliser des versions compatibles, fixées et documentées.
- Ne pas supprimer les données existantes sans autorisation.
- Ne pas désactiver les mécanismes de sécurité pour contourner une erreur.
- Ne jamais prétendre qu'une fonctionnalité fonctionne sans l'avoir testée.

Les fonctionnalités avancées doivent être ajoutées progressivement, après validation du socle principal.

## 4. Architecture technique cible

Sources externes :

- Open-Meteo Weather Forecast API.
- Open-Meteo Historical Weather ou Historical Forecast API, selon la nature des données recherchées.
- Open-Meteo Air Quality API.
- Éventuellement des données publiques officielles de Météo-France, dans une phase avancée.

Pipeline :

API externes → Ingestion Python → PostgreSQL Raw → dbt Staging → dbt Intermediate → dbt Marts → FastAPI → Frontend Next.js.

Apache Airflow orchestre les pipelines.

Ollama et MCP fournissent les fonctionnalités d'assistance IA.

Prometheus et Grafana assurent l'observabilité.

GitHub Actions assure l'intégration continue.

Apache Superset peut être proposé comme module BI optionnel, mais ne doit pas constituer l'interface principale.

## 5. Structure du projet

Utiliser la structure existante et l'améliorer si nécessaire :

```text
france-weather-intelligence/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── ingestion/
│   ├── weather/
│   ├── air_quality/
│   ├── config/
│   └── tests/
├── airflow/
│   ├── dags/
│   ├── tests/
│   └── Dockerfile
├── dbt/
│   ├── models/
│   │   ├── staging/
│   │   ├── intermediate/
│   │   └── marts/
│   ├── tests/
│   ├── macros/
│   ├── seeds/
│   ├── dbt_project.yml
│   └── profiles.yml
├── frontend/
├── ai/
│   ├── agents/
│   ├── tools/
│   └── mcp_server/
├── infrastructure/
│   ├── docker/
│   └── monitoring/
├── migrations/
├── scripts/
├── docs/
├── .github/workflows/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Makefile
├── LICENSE
└── README.md
```

Ne pas créer inutilement des dizaines de fichiers vides. Chaque fichier doit avoir une fonction identifiable.

# PHASE 1 — AUDIT ET INITIALISATION

## Tâches

- [ ] Examiner tous les fichiers actuellement présents.
- [ ] Vérifier la branche Git et les modifications existantes.
- [ ] Vérifier Python, Node.js, npm, Git, Docker et Docker Compose.
- [ ] Vérifier les ressources disponibles : CPU, RAM et espace disque.
- [ ] Vérifier les conteneurs et ports déjà utilisés.
- [ ] Installer uniquement les dépendances manquantes.
- [ ] Créer un environnement virtuel Python.
- [ ] Configurer les dépendances Python et leurs versions.
- [ ] Configurer Ruff, Pytest et les outils de qualité.
- [ ] Configurer ESLint, Prettier et TypeScript côté frontend.
- [ ] Compléter le fichier .gitignore.
- [ ] Créer .env.example sans secrets réels.
- [ ] Générer localement les secrets nécessaires.
- [ ] Créer une documentation d'architecture initiale.
- [ ] Créer un fichier TASKS.md contenant la liste des tâches.
- [ ] Créer un fichier PROGRESS.md contenant la progression réelle.
- [ ] Rédiger les décisions d'architecture importantes dans docs/adr/.

Choisir des versions stables et compatibles entre Airflow, dbt, Python, PostgreSQL, FastAPI et Next.js.

La version Python des conteneurs peut différer de celle installée sous Kali si cela est nécessaire pour assurer la compatibilité.

Critère de validation : environnement opérationnel, dépendances documentées, dépôt Git propre et aucune donnée sensible suivie.

# PHASE 2 — CONFIGURATION GÉOGRAPHIQUE

## Tâches

- [ ] Créer une configuration centralisée des villes.
- [ ] Utiliser un fichier JSON ou YAML validé.
- [ ] Associer chaque ville à un identifiant unique.
- [ ] Stocker le nom, la région, les coordonnées GPS et le fuseau horaire.
- [ ] Prévoir l'extension future à de nouvelles villes sans modifier le moteur d'ingestion.
- [ ] Créer une table de dimension géographique dans PostgreSQL.
- [ ] Vérifier la validité des coordonnées.

Couverture initiale :

1. Paris
2. Lille
3. Valenciennes
4. Lyon
5. Marseille
6. Toulouse
7. Bordeaux
8. Nantes
9. Strasbourg
10. Rennes
11. Nice
12. Montpellier
13. Dijon
14. Rouen
15. Orléans
16. Ajaccio
17. Grenoble
18. Reims
19. Brest
20. Clermont-Ferrand

Ces villes couvrent les 13 régions métropolitaines.

La couverture ultramarine pourra être ajoutée ultérieurement avec une gestion adaptée des fuseaux horaires.

Critère de validation : une ville peut être ajoutée via la configuration sans changer le code d'ingestion.

# PHASE 3 — CLIENT API MÉTÉOROLOGIQUE

Développer un véritable client API Open-Meteo.

Documentation :

https://open-meteo.com/en/docs

## Conditions météorologiques actuelles

Récupérer, selon disponibilité :

- Température à 2 mètres.
- Température ressentie.
- Humidité relative.
- Précipitations.
- Pluie.
- Neige.
- Code météorologique WMO.
- Couverture nuageuse.
- Pression atmosphérique.
- Vitesse du vent.
- Direction du vent.
- Rafales.
- Visibilité.
- Indice UV.
- Ensoleillement.

Vérifier la disponibilité de chaque variable pour la résolution temporelle demandée.

## Prévisions

- Prévisions horaires.
- Prévisions quotidiennes sur 7 jours.
- Températures minimales et maximales.
- Probabilités de précipitations.
- Quantités de précipitations.
- Lever et coucher du soleil.
- Vent et rafales.
- Indice UV.

## Qualité du client HTTP

- [ ] Utiliser requests ou httpx.
- [ ] Réutiliser les connexions HTTP.
- [ ] Définir les timeouts.
- [ ] Gérer les erreurs réseau.
- [ ] Implémenter les retries avec exponential backoff et jitter.
- [ ] Respecter Retry-After.
- [ ] Gérer les erreurs HTTP 429 et 5xx.
- [ ] Valider les réponses avec Pydantic ou un mécanisme équivalent.
- [ ] Gérer les valeurs nulles et les variables absentes.
- [ ] Vérifier les unités retournées.
- [ ] Gérer les erreurs ville par ville.
- [ ] Implémenter un mécanisme de protection des quotas.
- [ ] Ajouter des logs structurés.
- [ ] Mesurer la latence des appels.
- [ ] Enregistrer la provenance des données.
- [ ] Tester les réponses valides et invalides.
- [ ] Tester les pannes simulées.
- [ ] Tester au moins une requête réelle.

Les données actuelles Open-Meteo sont issues de modèles météorologiques, généralement présentées à une résolution temporelle de 15 minutes. Ne pas prétendre qu'il s'agit de mesures directes de stations météo.

Critère de validation : récupérer des données réelles pour les 20 villes, sans inventer de valeurs lorsqu'une requête échoue.

# PHASE 4 — HISTORIQUE ET GESTION DES QUOTAS

## Tâches

- [ ] Initialiser un historique météorologique de 30 jours.
- [ ] Utiliser une API historique adaptée.
- [ ] Séparer les données historiques des conditions actuelles et des prévisions.
- [ ] Permettre le backfill d'une période donnée.
- [ ] Limiter les appels externes.
- [ ] Gérer les interruptions et reprises d'un backfill.
- [ ] Enregistrer la provenance et le type de données.
- [ ] Empêcher l'insertion de données futures dans les tables historiques.
- [ ] Ajouter une politique de conservation configurable.

Fréquences cibles :

- Conditions actuelles : vérification toutes les 5 minutes.
- Prévisions : toutes les heures.
- Qualité de l'air : toutes les heures, à adapter à la fréquence de la source.
- Historique : chargement initial, puis récupération des périodes manquantes.

Ces fréquences doivent être configurables et adaptées aux quotas.

Open-Meteo propose une offre gratuite non commerciale limitée notamment à 10 000 appels équivalents par jour, avec d'autres limites horaires et par minute. Les requêtes volumineuses peuvent compter comme plusieurs appels.

Ne pas supposer qu'une requête HTTP groupant plusieurs villes compte toujours pour un seul appel facturable.

Calculer le coût estimé de chaque type de requête. Prévoir une marge de sécurité et une réduction automatique de fréquence si nécessaire.

Ne pas interroger directement Open-Meteo depuis chaque navigateur utilisateur. Centraliser l'ingestion côté serveur.

Critère de validation : respecter les conditions d'utilisation gratuites, y compris pendant les retries et le chargement historique.

# PHASE 5 — POSTGRESQL ET MODÉLISATION DES DONNÉES

Utiliser PostgreSQL comme entrepôt de données local.

## Schémas proposés

- raw : données collectées.
- staging : données nettoyées.
- intermediate : transformations intermédiaires.
- analytics : modèles destinés à l'application.

## Tables minimales

### dim_location

- location_id
- slug
- city
- region
- latitude
- longitude
- timezone
- active

### raw_weather_current

- id
- location_id
- valid_at
- retrieved_at
- source
- temperature
- apparent_temperature
- humidity
- precipitation
- weather_code
- cloud_cover
- pressure
- wind_speed
- wind_direction
- wind_gusts

### raw_weather_history

- location_id
- valid_at
- source
- temporal_resolution
- variables météorologiques historiques

### raw_weather_forecast

- location_id
- forecast_valid_at
- retrieved_at
- source
- forecast_model si disponible
- variables météorologiques prévues

### raw_air_quality

- location_id
- valid_at
- retrieved_at
- pm2_5
- pm10
- nitrogen_dioxide
- ozone
- sulphur_dioxide
- carbon_monoxide
- european_aqi

### ingestion_runs

- run_id
- pipeline_name
- started_at
- finished_at
- status
- records_received
- records_inserted
- records_updated
- error_count

## Exigences

- [ ] Utiliser des clés primaires et étrangères.
- [ ] Créer les contraintes d'unicité adaptées.
- [ ] Utiliser des index justifiés par les requêtes.
- [ ] Utiliser TIMESTAMPTZ.
- [ ] Stocker les instants en UTC.
- [ ] Convertir les heures vers Europe/Paris uniquement lors de l'affichage ou de l'agrégation locale.
- [ ] Gérer les changements d'heure été/hiver.
- [ ] Utiliser des transactions SQL.
- [ ] Utiliser des requêtes paramétrées.
- [ ] Implémenter INSERT ON CONFLICT.
- [ ] Garantir l'idempotence.
- [ ] Séparer les rôles PostgreSQL d'ingestion et de lecture.
- [ ] Créer les migrations de schéma.
- [ ] Créer un mécanisme de sauvegarde et restauration.
- [ ] Tester la restauration.

Les prévisions doivent conserver la date de validité et la date de collecte. Ne pas confondre cette dernière avec la date d'émission du modèle si elle n'est pas fournie.

Ne pas mélanger les échantillons météorologiques horaires et ceux de 15 minutes dans les mêmes agrégations sans normalisation.

Critère de validation : exécuter deux fois la même ingestion ne crée aucun doublon indésirable.

# PHASE 6 — APACHE AIRFLOW

Mettre en place une orchestration Airflow 3.x compatible avec les dépendances retenues.

Privilégier une architecture locale légère, avec les composants nécessaires et PostgreSQL pour les métadonnées.

Créer une image Airflow personnalisée contenant les dépendances requises.

Ne pas monter /var/run/docker.sock dans Airflow. Exécuter dbt dans un environnement contrôlé et compatible, par exemple un environnement Python dédié intégré à l'image d'exécution.

## DAGs

1. weather_current_ingestion
2. weather_forecast_ingestion
3. air_quality_ingestion
4. weather_history_backfill
5. data_quality_monitoring
6. database_maintenance

## Exigences

- [ ] Planifier les DAGs.
- [ ] Définir les dépendances entre tâches.
- [ ] Ajouter retries, timeouts et gestion des erreurs.
- [ ] Éviter les exécutions concurrentes incompatibles.
- [ ] Empêcher les backfills automatiques incontrôlés.
- [ ] Configurer les connexions et secrets.
- [ ] Rendre les tâches idempotentes.
- [ ] Ajouter des alertes locales.
- [ ] Gérer les échecs partiels.
- [ ] Ajouter des métriques d'exécution.
- [ ] Documenter le déclenchement manuel.
- [ ] Vérifier l'import de tous les DAGs.
- [ ] Tester au moins deux cycles automatiques consécutifs.

Le pipeline doit permettre de retracer la collecte, la transformation et la validation des données.

Critère de validation : les DAGs s'exécutent automatiquement et les erreurs sont visibles et diagnostiquables.

# PHASE 7 — TRANSFORMATIONS DBT

Utiliser dbt Core avec l'adaptateur PostgreSQL.

## Modèles staging

- stg_locations
- stg_weather_current
- stg_weather_history
- stg_weather_forecast
- stg_air_quality

## Modèles intermediate

- int_weather_hourly
- int_weather_daily
- int_weather_anomalies
- int_air_quality_hourly
- int_forecast_latest

## Modèles marts

- mart_current_weather
- mart_daily_weather
- mart_city_comparison
- mart_weather_forecast
- mart_air_quality
- mart_regional_weather
- mart_weather_extremes
- mart_pipeline_health
- mart_data_freshness

## Exigences

- [ ] Créer sources.yml.
- [ ] Documenter les modèles et les colonnes.
- [ ] Utiliser ref() pour les dépendances.
- [ ] Définir les tests not_null.
- [ ] Définir les tests unique.
- [ ] Définir les tests relationships.
- [ ] Définir les tests accepted_values lorsque pertinents.
- [ ] Ajouter des contrôles de plages physiques plausibles.
- [ ] Ajouter des contrôles de fraîcheur.
- [ ] Détecter les doublons.
- [ ] Gérer explicitement les valeurs manquantes.
- [ ] Utiliser des modèles incrémentaux lorsque cela est pertinent.
- [ ] Ne pas reconstruire systématiquement tout l'historique.
- [ ] Générer la documentation dbt.
- [ ] Vérifier la cohérence des agrégations temporelles.
- [ ] Exécuter dbt build et analyser les erreurs.

Critère de validation : tous les modèles nécessaires sont générés et les tests critiques réussissent.

# PHASE 8 — QUALITÉ DE L'AIR

API officielle :

https://open-meteo.com/en/docs/air-quality-api

## Données

- PM2.5
- PM10
- NO₂
- Ozone
- CO
- SO₂
- Indice européen de qualité de l'air
- Prévisions disponibles auprès de la source

## Tâches

- [ ] Développer un client indépendant.
- [ ] Valider les réponses.
- [ ] Stocker les données avec leur source et leur horodatage.
- [ ] Ajouter les modèles dbt.
- [ ] Ajouter les tests.
- [ ] Créer les indicateurs par ville et région.
- [ ] Afficher les catégories officielles de l'indice européen.
- [ ] Créer les graphiques historiques.
- [ ] Afficher les prévisions disponibles.
- [ ] Mentionner que les données proviennent de modèles atmosphériques.

Ne pas présenter ces estimations comme des mesures officielles de stations locales ni comme des recommandations médicales.

Critère de validation : les données de pollution réelles sont visibles pour les villes couvertes.

# PHASE 9 — BACKEND FASTAPI

Créer une API REST professionnelle.

Technologies proposées :

- FastAPI
- Pydantic
- SQLAlchemy 2
- Psycopg
- Alembic
- Pytest

## Routes minimales

```text
GET /health
GET /ready

GET /api/v1/cities
GET /api/v1/cities/{city_id}

GET /api/v1/weather/current
GET /api/v1/weather/current/{city_id}
GET /api/v1/weather/history/{city_id}
GET /api/v1/weather/forecast/{city_id}
GET /api/v1/weather/compare

GET /api/v1/air-quality
GET /api/v1/air-quality/{city_id}

GET /api/v1/analytics/national
GET /api/v1/analytics/regional
GET /api/v1/analytics/extremes

GET /api/v1/pipeline/status
GET /api/v1/data/freshness

POST /api/v1/assistant/chat
```

La route assistant sera implémentée dans une phase ultérieure.

## Exigences

- [ ] Organiser les routers.
- [ ] Séparer les services et l'accès aux données.
- [ ] Valider toutes les entrées.
- [ ] Définir les schémas de réponse.
- [ ] Utiliser des codes HTTP appropriés.
- [ ] Créer une gestion centralisée des exceptions.
- [ ] Ajouter pagination et filtres.
- [ ] Limiter les plages de dates demandées.
- [ ] Configurer CORS de façon restrictive.
- [ ] Configurer le pooling PostgreSQL.
- [ ] Ajouter un cache lorsque nécessaire.
- [ ] Ajouter des limites de requêtes.
- [ ] Ajouter des logs structurés.
- [ ] Ajouter des identifiants de corrélation.
- [ ] Documenter l'API avec Swagger/OpenAPI.
- [ ] Tester les endpoints.
- [ ] Tester les erreurs et les données absentes.
- [ ] Protéger les routes d'administration et de monitoring sensibles.

Le backend doit lire les données préparées dans PostgreSQL et ne pas déclencher une nouvelle collecte externe pour chaque consultation.

Critère de validation : les routes principales retournent de vraies données stockées, avec leurs unités, leur provenance et leur fraîcheur.

# PHASE 10 — FRONTEND PREMIUM

Je veux une interface visuellement impressionnante, originale et professionnelle.

L'interface Superset ne doit pas être présentée comme le produit final.

## Stack proposée

- Next.js
- React
- TypeScript
- Tailwind CSS
- shadcn/ui
- Lucide Icons
- Apache ECharts
- MapLibre GL JS
- TanStack Query
- Motion pour les animations pertinentes

Utiliser les versions compatibles et un lockfile.

## Direction artistique

Créer une identité visuelle appelée :

**METEO INTELLIGENCE — France**

Style :

- Design premium de type SaaS.
- Bleu nuit, bleu électrique et cyan.
- Mode sombre et mode clair.
- Cartes de données modernes.
- Design bento grid.
- Typographie lisible et professionnelle.
- Animations fluides et discrètes.
- Icônes météorologiques cohérentes.
- Effets de profondeur maîtrisés.
- Excellente hiérarchie visuelle.
- Interface responsive desktop, tablette et mobile.
- Support de la navigation clavier.
- Respect des contrastes et de reduced-motion.

Éviter une interface générique produite automatiquement, les gradients excessifs et les animations qui nuisent aux performances.

## Pages à développer

### 1. Overview

Page d'accueil analytique :

- Carte de France.
- Température moyenne des villes suivies.
- Ville la plus chaude.
- Ville la plus froide.
- Vitesse moyenne du vent.
- Précipitations.
- Qualité de l'air.
- Dernière actualisation.
- Indicateur de fraîcheur des données.
- Tendances nationales.
- Recherche rapide.
- Comparaison des villes.

Ne pas présenter une moyenne non pondérée de 20 villes comme la température moyenne officielle de toute la France.

### 2. City Details

Page détaillée par ville :

- Conditions actuelles.
- Température ressentie.
- Humidité.
- Pression.
- Vent.
- Rafales.
- Précipitations.
- Lever et coucher du soleil.
- Graphique des températures horaires.
- Prévisions sur 7 jours.
- Historique.
- Qualité de l'air.

### 3. Live Map

- Carte interactive de France.
- Marqueurs représentant les villes.
- Couleurs selon les températures.
- Popups informatifs.
- Filtres régionaux.
- Sélection des couches météo.
- Couche de qualité de l'air.
- Zoom et navigation.

Les données ponctuelles ne doivent pas être présentées comme une carte radar réelle. Une interpolation éventuelle doit être clairement identifiée.

Utiliser une source cartographique gratuite compatible avec son usage, ses conditions et son attribution. Prévoir une carte GeoJSON locale comme alternative sans service payant.

### 4. Forecast

- Prévisions horaires.
- Prévisions quotidiennes.
- Températures minimales et maximales.
- Probabilités de pluie.
- Vent et rafales.
- Comparaison entre plusieurs villes.
- Date de mise à jour des prévisions.

### 5. Air Quality

- AQI européen.
- Indicateurs PM2.5 et PM10.
- NO₂ et ozone.
- Classement des villes suivies.
- Tendances horaires.
- Carte environnementale.
- Prévisions disponibles.

### 6. Analytics

- Historique sur 24 heures, 7 jours et 30 jours.
- Comparaison de villes.
- Comparaison régionale.
- Températures extrêmes.
- Tendances.
- Précipitations cumulées lorsque disponibles.
- Export CSV.
- Filtres temporels.
- Statistiques descriptives.

### 7. Data Operations

- État des DAGs Airflow.
- Dernières exécutions.
- Nombre de lignes collectées.
- Dernières erreurs.
- Durée d'exécution.
- Fraîcheur des données.
- Résultats des tests dbt.
- État des services.
- Informations sur les sources.

Ces informations doivent provenir de métriques ou de données réellement enregistrées.

### 8. AI Assistant

- Interface conversationnelle.
- Questions météorologiques en langage naturel.
- Comparaison de villes.
- Analyse des tendances.
- Résumé des données.
- Indication des sources utilisées.
- Date de fraîcheur des informations.

### 9. Settings

- Choix du thème.
- Unités de température.
- Unités de vitesse du vent.
- Ville favorite.
- Préférences d'affichage.
- Langue française et éventuellement anglaise.

## Exigences frontend

- [ ] Créer un design system cohérent.
- [ ] Créer des composants réutilisables.
- [ ] Définir les types TypeScript.
- [ ] Connecter toutes les pages à FastAPI.
- [ ] Ajouter les états de chargement.
- [ ] Ajouter les skeletons.
- [ ] Ajouter les états d'erreur.
- [ ] Ajouter les états sans données.
- [ ] Gérer les données obsolètes.
- [ ] Actualiser automatiquement les informations.
- [ ] Conserver le cache lors de la navigation.
- [ ] Éviter les requêtes inutiles.
- [ ] Tester le responsive.
- [ ] Tester l'accessibilité.
- [ ] Optimiser les performances.
- [ ] Ajouter des tests de composants.
- [ ] Ajouter des tests end-to-end Playwright.
- [ ] Vérifier le build de production.

Critère de validation : une application attractive, utilisable sur ordinateur et mobile, dont les données viennent réellement de notre backend.

# PHASE 11 — INTELLIGENCE ARTIFICIELLE LOCALE

Cette phase doit rester optionnelle pour permettre le fonctionnement de la plateforme sans LLM.

Utiliser Ollama avec un modèle local adapté aux ressources disponibles.

Ne pas imposer de GPU ni utiliser d'API LLM payante.

## Fonctions

L'assistant doit pouvoir répondre à des questions telles que :

- Quelle est la ville la plus chaude actuellement ?
- Compare Lille et Marseille.
- Quelle ville sera la moins pluvieuse demain ?
- Résume les tendances météorologiques des sept derniers jours.
- Quelle est la qualité de l'air à Paris ?
- Quelles sont les dernières données collectées ?
- Détecte les températures inhabituelles dans les villes suivies.

## Exigences

- [ ] Créer une couche indépendante de communication avec Ollama.
- [ ] Implémenter le tool calling.
- [ ] Créer des outils de consultation météorologique.
- [ ] Limiter les outils aux données autorisées.
- [ ] Fournir les résultats réels au modèle.
- [ ] Indiquer les sources et les horodatages.
- [ ] Interdire les écritures SQL déclenchées par le LLM.
- [ ] Éviter l'exécution de SQL arbitraire.
- [ ] Ajouter des timeouts et limites de contexte.
- [ ] Ajouter une protection contre les injections de prompt.
- [ ] Tester les réponses factuelles.
- [ ] Ajouter un mode dégradé lorsque Ollama est indisponible.

L'assistant ne doit jamais inventer une température, une prévision ou une mesure environnementale.

Si les données sont insuffisantes, il doit le signaler.

Critère de validation : l'assistant interroge les données réelles via des outils contrôlés.

# PHASE 12 — SERVEUR MCP

Créer un serveur Model Context Protocol permettant de connecter un agent externe aux données de la plateforme.

## Outils MCP

- list_cities
- get_current_weather
- get_weather_forecast
- get_weather_history
- compare_cities
- get_air_quality
- get_weather_extremes
- get_data_freshness
- get_pipeline_status

## Tâches

- [ ] Utiliser le SDK MCP officiel compatible.
- [ ] Définir les schémas d'entrée et de sortie.
- [ ] Valider les paramètres.
- [ ] Utiliser une couche de services partagée.
- [ ] Limiter les outils à la lecture.
- [ ] Protéger les informations internes sensibles.
- [ ] Configurer le transport adapté à l'usage local.
- [ ] Tester les outils.
- [ ] Documenter la connexion à un client MCP compatible.

Critère de validation : un client MCP peut récupérer les données sans accès direct à la base de données.

# PHASE 13 — MACHINE LEARNING ET ANALYTICS AVANCÉES

Phase avancée, uniquement après validation complète de la plateforme principale.

Ne pas entraîner un modèle artificiellement uniquement pour ajouter un mot-clé au CV.

## Cas d'usage possibles

- Détection d'anomalies météorologiques.
- Analyse des variations inhabituelles de température.
- Détection des anomalies de qualité de l'air.
- Classification des conditions météorologiques.
- Évaluation des erreurs des prévisions.
- Correction statistique des prévisions à partir de véritables observations de référence.

## Exigences

- [ ] Construire un dataset suffisamment documenté.
- [ ] Vérifier la provenance des données.
- [ ] Réaliser une analyse exploratoire.
- [ ] Définir des modèles baseline.
- [ ] Éviter les fuites de données.
- [ ] Utiliser une séparation temporelle train/test.
- [ ] Évaluer les performances avec des métriques pertinentes.
- [ ] Documenter les limites.
- [ ] Versionner les modèles si nécessaire.
- [ ] Exposer les résultats via FastAPI.

Ne pas prétendre développer un système de prévision météorologique plus fiable que Météo-France sans preuve expérimentale.

# PHASE 14 — DOCKER ET INFRASTRUCTURE

Créer un environnement Docker Compose reproductible.

## Services

- PostgreSQL
- Airflow et ses composants nécessaires
- Backend FastAPI
- Frontend Next.js
- Service dbt ou environnement dbt contrôlé
- Redis si son utilisation est justifiée
- Prometheus en profil optionnel
- Grafana en profil optionnel
- Ollama en profil optionnel
- Superset en profil optionnel

## Tâches

- [ ] Créer les Dockerfiles.
- [ ] Utiliser des builds multi-stage lorsque pertinent.
- [ ] Fixer les versions.
- [ ] Ajouter les healthchecks.
- [ ] Configurer les dépendances de démarrage.
- [ ] Utiliser des volumes nommés.
- [ ] Isoler les réseaux.
- [ ] Éviter les privilèges root inutiles.
- [ ] Éviter le mode privileged.
- [ ] Configurer des limites de ressources raisonnables.
- [ ] Ajouter les politiques de redémarrage adaptées.
- [ ] Ne pas exposer PostgreSQL ou Redis publiquement.
- [ ] Limiter les ports de développement à localhost.
- [ ] Configurer des ports distincts de l'ancien projet.
- [ ] Utiliser les profils Docker Compose.
- [ ] Ajouter les scripts de démarrage et d'arrêt.
- [ ] Tester une installation propre.
- [ ] Tester la persistance des données après redémarrage.

Ports proposés, sous réserve de disponibilité :

- Frontend : localhost:3000
- FastAPI : localhost:8001
- Airflow : localhost:8080
- Grafana : localhost:3001
- Prometheus : localhost:9090

PostgreSQL doit rester accessible principalement via le réseau Docker interne.

Critère de validation : démarrage reproductible avec Docker Compose, sans dépendance à des services cloud payants.

# PHASE 15 — OBSERVABILITÉ ET MONITORING

Utiliser Prometheus et Grafana si les ressources locales le permettent.

## Métriques

- Nombre de requêtes API externes.
- Nombre d'erreurs HTTP.
- Latence des appels.
- Nombre de lignes insérées.
- Nombre de doublons évités.
- Durée des DAGs.
- Nombre de DAGs échoués.
- Durée des transformations dbt.
- Fraîcheur des données.
- Nombre de requêtes FastAPI.
- Latence FastAPI.
- Erreurs 4xx et 5xx.
- CPU et mémoire lorsque disponibles.
- État des conteneurs.

## Tâches

- [ ] Exposer les métriques applicatives.
- [ ] Configurer Prometheus.
- [ ] Créer des dashboards Grafana.
- [ ] Créer des alertes locales.
- [ ] Configurer les logs structurés.
- [ ] Éviter les informations sensibles dans les logs.
- [ ] Limiter les labels de métriques à faible cardinalité.
- [ ] Documenter les procédures de diagnostic.

Critère de validation : une panne API, un retard d'ingestion ou un échec du pipeline peut être identifié.

# PHASE 16 — CYBERSÉCURITÉ

- [ ] Stocker les secrets hors du code.
- [ ] Ajouter .env au gitignore.
- [ ] Générer des mots de passe uniques.
- [ ] Séparer les comptes de service.
- [ ] Appliquer le principe du moindre privilège.
- [ ] Utiliser des requêtes SQL paramétrées.
- [ ] Valider les paramètres API.
- [ ] Configurer CORS correctement.
- [ ] Limiter les tailles et fréquences de requêtes.
- [ ] Protéger les interfaces d'administration.
- [ ] Séparer les réseaux internes et externes.
- [ ] Supprimer les privilèges Docker inutiles.
- [ ] Vérifier les dépendances Python.
- [ ] Vérifier les dépendances JavaScript.
- [ ] Scanner les images Docker avec Trivy ou équivalent.
- [ ] Ajouter un scan des secrets.
- [ ] Documenter les vulnérabilités non corrigées.
- [ ] Configurer des en-têtes HTTP de sécurité adaptés.
- [ ] Tester les entrées invalides.
- [ ] Ajouter une procédure de rotation des secrets.
- [ ] Documenter les limites du déploiement local.

Ne jamais présenter un déploiement Docker Compose de développement comme un environnement de production complètement sécurisé.

# PHASE 17 — TESTS ET ASSURANCE QUALITÉ

## Tests Python

- Client API.
- Validation des données.
- Gestion des erreurs.
- Retries.
- Gestion des quotas.
- Conversion des dates.
- Fuseaux horaires.
- Déduplication.
- Ingestion PostgreSQL.
- Calculs et statistiques.

## Tests SQL et dbt

- Unicité.
- Valeurs nulles.
- Intégrité référentielle.
- Fraîcheur.
- Valeurs plausibles.
- Agrégations.
- Idempotence.

## Tests FastAPI

- Endpoints valides.
- Paramètres incorrects.
- Ressources inexistantes.
- Pagination.
- Filtres.
- Erreurs de base de données.
- Indisponibilité des sources.

## Tests frontend

- Composants.
- Navigation.
- Chargement.
- Erreurs.
- Responsive.
- Accessibilité.
- Affichage des graphiques.
- Interactions avec la carte.

## Tests end-to-end

Vérifier le parcours complet :

Open-Meteo → ingestion → PostgreSQL → dbt → FastAPI → interface.

Ajouter notamment un test où l'API externe devient indisponible et où l'application affiche les dernières données disponibles avec un avertissement de fraîcheur.

Viser une couverture de tests d'au moins 80 % sur les modules Python principaux, sans inventer de résultats de couverture.

Critère de validation : les tests critiques réussissent et les résultats sont reproductibles.

# PHASE 18 — CI/CD GITHUB ACTIONS

Créer des workflows adaptés aux quotas gratuits disponibles.

## Pipeline Python

- Installation des dépendances.
- Ruff.
- Vérification du typage.
- Pytest.
- Rapport de couverture.

## Pipeline Data Engineering

- PostgreSQL de test.
- Vérification des migrations.
- Vérification des DAGs.
- dbt compile.
- dbt build.
- Tests d'intégrité.

## Pipeline frontend

- npm ci.
- ESLint.
- Vérification TypeScript.
- Tests.
- Build Next.js.
- Tests Playwright lorsque possible.

## Pipeline sécurité

- Scan des secrets.
- Audit des dépendances.
- Scan des images Docker.

## Pipeline Docker

- Validation Docker Compose.
- Construction des images.
- Smoke tests.

Utiliser des données de test contrôlées dans la CI afin de ne pas dépendre systématiquement des quotas Open-Meteo.

Ajouter Dependabot ou une solution équivalente pour surveiller les dépendances.

Critère de validation : une modification invalide est détectée avant son intégration à la branche principale.

# PHASE 19 — PERFORMANCES ET OPTIMISATION

- [ ] Mesurer les temps de réponse API.
- [ ] Mesurer le temps de chargement frontend.
- [ ] Vérifier les requêtes SQL avec EXPLAIN ANALYZE.
- [ ] Optimiser les index si nécessaire.
- [ ] Optimiser les modèles dbt.
- [ ] Ajouter une pagination efficace.
- [ ] Réduire les requêtes externes redondantes.
- [ ] Mettre en cache les données adaptées.
- [ ] Charger les composants frontend lourds à la demande.
- [ ] Optimiser les graphiques.
- [ ] Mesurer la consommation RAM et CPU.
- [ ] Effectuer des tests de charge locaux.
- [ ] Documenter les résultats et les limites.

Cible indicative : temps de réponse p95 inférieur à 500 ms pour les endpoints simples en lecture locale, dans des conditions de test documentées.

Ne pas inventer les performances : publier uniquement les résultats mesurés.

# PHASE 20 — DOCUMENTATION PROFESSIONNELLE

Créer un README GitHub principal en anglais, avec éventuellement une version française.

## Contenu

- Présentation du projet.
- Problématique.
- Fonctionnalités.
- Captures réelles de l'application.
- Démonstration vidéo.
- Diagramme d'architecture.
- Stack technique.
- Prérequis.
- Instructions d'installation.
- Configuration des variables d'environnement.
- Démarrage Docker.
- Documentation des API.
- Modèle de données.
- Documentation Airflow.
- Documentation dbt.
- Configuration MCP.
- Configuration Ollama.
- Exécution des tests.
- Résultats réels des tests.
- Monitoring.
- Dépannage.
- Sécurité.
- Limites.
- Roadmap.
- Attribution des sources de données.
- Conditions d'utilisation.
- Licence applicable au code original développé pour ce projet.

## Documents complémentaires

```text
docs/architecture.md
docs/data-model.md
docs/api.md
docs/ingestion.md
docs/airflow.md
docs/dbt.md
docs/frontend.md
docs/ai-assistant.md
docs/mcp.md
docs/security.md
docs/monitoring.md
docs/deployment.md
docs/troubleshooting.md
docs/performance.md
docs/testing.md
```

Ajouter des diagrammes Mermaid et des exemples de requêtes reproductibles.

# PHASE 21 — PUBLICATION GITHUB

- [ ] Vérifier que le dépôt ne contient aucun secret.
- [ ] Vérifier que le code est publiable.
- [ ] Vérifier les licences des dépendances et ressources.
- [ ] Vérifier les attributions Open-Meteo et autres fournisseurs.
- [ ] Vérifier que le code de l'ancien dépôt sans licence n'a pas été copié.
- [ ] Choisir une licence adaptée au nouveau code.
- [ ] Nettoyer les fichiers temporaires.
- [ ] Créer des commits cohérents.
- [ ] Créer des GitHub Issues pour les améliorations futures.
- [ ] Ajouter les topics GitHub.
- [ ] Ajouter les badges CI réellement fonctionnels.
- [ ] Créer une première release stable v1.0.0.
- [ ] Ajouter des captures d'écran.
- [ ] Préparer une démonstration vidéo.
- [ ] Rédiger une description professionnelle du projet.
- [ ] Préparer une présentation technique pour les entretiens.

La publication distante ou le push GitHub doit être effectué avec mon accord.

# PHASE 22 — DÉPLOIEMENT AVANCÉ OPTIONNEL

Le projet doit fonctionner intégralement en local avant cette phase.

Possibilités :

- Déploiement sur un serveur personnel déjà disponible.
- Infrastructure as Code avec Terraform.
- Reverse proxy Nginx ou Caddy.
- HTTPS.
- Sauvegardes automatiques.
- Déploiement cloud facultatif.
- Kubernetes uniquement si justifié.

Ne créer aucune ressource cloud facturable sans mon autorisation explicite.

Si aucun hébergement gratuit fiable ne permet de faire fonctionner l'ensemble, privilégier la démonstration locale et une vidéo plutôt qu'un déploiement payant.

# MÉTHODE DE TRAVAIL OBLIGATOIRE

Avant toute modification :

1. Examiner le dépôt et l'environnement.
2. Présenter un plan d'implémentation.
3. Vérifier les compatibilités.
4. Identifier les risques.
5. Commencer par les fonctionnalités essentielles.

Pour chaque phase :

1. Implémenter les fichiers nécessaires.
2. Exécuter les commandes.
3. Exécuter les tests.
4. Analyser les erreurs.
5. Corriger les causes réelles.
6. Relancer les tests.
7. Documenter les résultats.
8. Mettre à jour TASKS.md et PROGRESS.md.
9. Préparer un commit Git cohérent.
10. Passer à la phase suivante après validation.

Si tu as accès au terminal et aux fichiers, réalise directement les modifications au lieu de me demander de copier-coller inutilement du code.

Si tu n'as pas les accès nécessaires, fournis les commandes exactes et les fichiers complets.

Ne pas générer toute l'architecture en une seule fois sans validation intermédiaire.

Ne pas écraser mon travail existant.

Ne pas lancer de commandes destructrices, telles que docker compose down -v, git reset --hard ou une suppression récursive de fichiers importants, sans mon autorisation.

Ne pas contourner les problèmes en supprimant des tests ou des mécanismes de sécurité.

Ne jamais annoncer qu'une phase est terminée si elle ne fonctionne pas réellement.

# PRIORITÉS DE LIVRAISON

MVP obligatoire :

- Données réelles Open-Meteo.
- 20 villes françaises.
- PostgreSQL.
- Ingestion robuste et idempotente.
- Airflow.
- dbt.
- FastAPI.
- Interface Next.js premium.
- Carte interactive.
- Historique.
- Prévisions.
- Qualité de l'air.
- Docker Compose.
- Tests essentiels.
- Documentation.

Version avancée :

- Assistant IA Ollama.
- Serveur MCP.
- Observabilité Prometheus/Grafana.
- CI/CD complète.
- Analytics avancées.

Version optionnelle :

- Machine Learning.
- Terraform.
- Déploiement distant.
- Kubernetes si nécessaire.

# CRITÈRES DE RÉUSSITE FINAUX

Le projet sera considéré comme réussi lorsque :

- Il démarre sur une installation propre avec une procédure documentée.
- Les données sont récupérées automatiquement depuis de véritables API.
- Les 20 villes sont disponibles.
- Les DAGs s'exécutent automatiquement.
- Les transformations dbt sont validées.
- Les doublons sont maîtrisés.
- Les données historiques et les prévisions sont correctement séparées.
- Le backend fournit des résultats valides.
- Le frontend est moderne, responsive et fonctionnel.
- Les erreurs sont gérées proprement.
- Les dates de mise à jour et les sources sont affichées.
- Les données obsolètes sont signalées.
- Les tests critiques réussissent.
- Les secrets ne sont pas publiés.
- Le projet est reproductible.
- La documentation est professionnelle.
- Aucun abonnement payant n'est nécessaire pour le fonctionnement local.

Commence maintenant par auditer le dossier ~/france-weather-intelligence, vérifier l'environnement, créer TASKS.md et PROGRESS.md, puis implémenter la première version fonctionnelle du moteur d'ingestion météorologique.

Avance de manière autonome, progressive, méthodique et vérifiable. Je veux un véritable projet d'ingénierie logicielle et Data Engineering, pas une simple démonstration visuelle.