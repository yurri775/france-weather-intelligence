# France Weather Intelligence

**Un tableau de bord météo pour 20 villes françaises. Une chaîne de données complète, de la collecte au suivi Airflow.**

Explorez les conditions actuelles, comparez le ressenti entre deux villes et suivez la qualité de l’air, les prévisions et les tendances historiques. Chaque relevé indique sa source et son heure de validité. Le tableau de bord signale les données anciennes quand la collecte prend du retard.

[Démarrer en local](#demarrage-rapide) · [Voir la démonstration](#demonstration) · [Explorer l’architecture](#architecture) · [Consulter la documentation](#documentation)

![Tableau de bord France Weather Intelligence avec relevé actuel, fraîcheur et carte des villes suivies](docs/screenshots/dashboard.jpg)

*Capture du tableau de bord local alimenté par des données Open-Meteo. Le réseau couvre 20 villes dans les 13 régions métropolitaines.*

## Ce que vous pouvez explorer

| Vue | À découvrir |
| --- | --- |
| **Accueil et fiches villes** | Température, ressenti, vent, humidité et comparaison entre villes. |
| **Carte interactive** | Marqueurs cliquables, filtre régional et affichage par température, ressenti ou indice de qualité de l’air. Fonds de carte, relief, satellite et couverture nuageuse selon la couche sélectionnée. |
| **Prévisions** | Détail horaire sur 24, 48 ou 168 heures et synthèse quotidienne sur sept jours. |
| **Qualité de l’air** | Classement selon l’indice européen, évolution horaire et détail des polluants. |
| **Analyses** | Tendances ERA5, moyennes des villes suivies par région et extrêmes de température. |
| **Opérations et paramètres** | Fraîcheur par ville, exécutions Airflow, validation dbt, thème et préférences d’affichage. |

Les conditions, le ressenti et les prévisions sont des estimations issues de modèles. Pour comparer une valeur avec une autre application météo, vérifiez l’emplacement, l’heure de validité et la source affichée.

<a id="demonstration"></a>

## Démonstration

| Carte interactive | Fiche de Paris |
| --- | --- |
| [![Carte des relevés météo et des villes suivies](docs/screenshots/carte.jpg)](docs/screenshots/carte.jpg) | [![Fiche météo Paris avec relevé, ressenti et prévisions horaires](docs/screenshots/paris.jpg)](docs/screenshots/paris.jpg) |

1. Sur l’accueil, cherchez **Paris** et ouvrez sa fiche. Repérez le ressenti, l’heure de validité et la source.
2. Sur **Live Map**, filtrez les villes par région, changez l’indicateur affiché, puis ouvrez une ville depuis son marqueur.
3. Sur **Analyses**, comparez une région à l’ensemble des villes suivies. Sur **Opérations**, retrouvez la fraîcheur des données et la dernière validation dbt.

<a id="demarrage-rapide"></a>

## Démarrage rapide

**Prérequis** · WSL, Docker avec Compose v2, OpenSSL, Python 3.11+ et Node.js 20.9+. Le premier chargement récupère les données de l’API publique Open-Meteo et nécessite une connexion Internet.

Depuis WSL, clonez le dépôt et initialisez les données.

```bash
git clone https://github.com/yurri775/france-weather-intelligence.git
cd france-weather-intelligence

bash scripts/init-env.sh
docker compose up -d --wait postgres
docker compose run --build --rm collector --history
docker compose run --rm collector --forecast
docker compose run --rm collector --air-quality
docker compose run --rm collector
docker compose run -T --rm dbt build
```

Démarrez Airflow, l’API et le tableau de bord.

```bash
bash scripts/start-airflow-weather.sh
docker compose --profile live up -d --build --wait api
python3 scripts/init-dashboard-airflow.py
npm --prefix frontend ci
npm --prefix frontend run dev
```

| Service | Adresse locale |
| --- | --- |
| Tableau de bord | [127.0.0.1:3000](http://127.0.0.1:3000) |
| API et Swagger | [127.0.0.1:8001/docs](http://127.0.0.1:8001/docs) |
| Airflow | [127.0.0.1:8082](http://127.0.0.1:8082) |

Le premier import historique charge 30 jours UTC complets jusqu’à J−7. Aux démarrages suivants, relancez Airflow, FastAPI et Next.js. Les données collectées restent dans le volume PostgreSQL. Pour les identifiants locaux et les ports, voir le [guide Airflow](docs/airflow.md) et le [guide frontend](frontend/README.md).

## Architecture

```mermaid
flowchart LR
    OM["Open-Meteo"] --> COL["Collecteurs Python"]
    AF["Airflow"] --> COL
    COL --> RAW["PostgreSQL · données brutes"]
    AF --> DBT["dbt · tests et modèles"]
    RAW --> DBT
    DBT --> MARTS["PostgreSQL · vues analytiques"]
    MARTS --> API["FastAPI · lecture"]
    API --> UI["Next.js · tableau de bord"]
```

Airflow planifie la collecte et vérifie les transformations. FastAPI expose les relevés, les prévisions, les agrégats et l’état du pipeline. Les pages Next.js interrogent l’entrepôt via FastAPI. Les lectures du tableau de bord ne déclenchent pas de collecte chez le fournisseur.

## Vérifier l’installation

| Contrôle | Commande depuis WSL |
| --- | --- |
| Qualité Python · Ruff, mypy et Pytest | `make quality` |
| Couverture des collecteurs | `make coverage` |
| Installation complète, persistance et restauration PostgreSQL | `python3 scripts/check-installation.py` |
| Panne du fournisseur jusqu’à l’avertissement de fraîcheur | `python3 scripts/check-weather-outage.py` |
| Déploiement versionné A → B → retour A avec données conservées | `python3 scripts/check-deployment.py --ref-a <sha-a> --ref-b <sha-b>` |
| Restauration dans une base séparée, droits et durée mesurée | `python3 scripts/check-restore.py --output data/demo/restore.json` |
| Import des six DAG Airflow dans l’image épinglée | `bash scripts/check-dags.sh` |
| Droits SQL, protections HTTP et rotation des secrets | `python3 scripts/check-security-runtime.py` |

Les parcours Playwright sur ordinateur et mobile, ainsi que l’installation de Chromium, sont détaillés dans le [guide frontend](frontend/README.md). L’installation complète se déroule sur des volumes et ports temporaires. [Sauvegarde et restauration PostgreSQL](docs/postgresql.md#backup-and-restore).

## Déploiement versionné et démonstration

Chaque image applicative est estampillée avec le SHA du commit déployé. L’API expose `/version` et `X-Weather-Version`, le pied de page du tableau de bord affiche la même révision et les images portent le label OCI `org.opencontainers.image.revision`. Aucun tag `latest` n’est utilisé : les valeurs locales par défaut sont explicites (`:local`) et le déploiement produit des tags par SHA.

```bash
python3 scripts/deploy.py deploy --ref <sha-a> --project demo --api-port 0 --frontend-port 0 \
  --seed-city paris --city paris
python3 scripts/deploy.py status --project demo
python3 scripts/deploy.py rollback --project demo --city paris
python3 scripts/deploy.py cleanup --project demo
```

`deploy.py` construit les images depuis un contexte `git archive` du commit, travaille dans un projet Compose isolé et réutilise son volume PostgreSQL pendant le déploiement et le retour arrière. `cleanup` ne supprime que les conteneurs, réseaux et volume du projet de démonstration indiqué. Le parcours automatisé `check-deployment.py` compare l’empreinte des neuf tables brutes avant et après chaque étape. La fiche [Déploiement, panne et restauration](docs/deploiement-demo.md) consigne les mesures réelles, le scénario de panne Open-Meteo, la restauration séparée et le workflow [GitHub Actions](.github/workflows/ci.yml).

## Documentation

| Sujet | Guide |
| --- | --- |
| Concevoir et exploiter la chaîne de données | [Architecture](docs/architecture.md) · [PostgreSQL](docs/postgresql.md) · [dbt](docs/dbt.md) · [Airflow](docs/airflow.md) |
| Intégrer le produit | [Contrat FastAPI](docs/api.md) · [Frontend et Playwright](frontend/README.md) |
| Vérifier le périmètre et les résultats | [Sécurité locale](docs/security.md) · [Cahier des charges](docs/cahier-des-charges.md) · [Phases](TASKS.md) · [Sprints](docs/sprints.md) · [Journal de progression](PROGRESS.md) |
| Déployer, revenir en arrière et restaurer | [Déploiement, panne et restauration](docs/deploiement-demo.md) · [Script vidéo](docs/demo-video.md) · [Workflow GitHub Actions](.github/workflows/ci.yml) |

Exécutez `python3 scripts/sprint.py status` pour voir la tâche ouverte et son état de revue. Les tests de la plateforme couvrent une installation locale sous WSL. Les limites de déploiement et les alertes d’images résiduelles sont détaillées dans la [revue de sécurité](docs/security.md).

<details>
<summary>Utiliser uniquement le collecteur SQLite</summary>

Python 3.11+, SQLite et les données de fuseaux horaires du système sont nécessaires.

```bash
python3 -m venv --without-pip .venv
.venv/bin/python -m ingestion.weather.current --city paris
make ingest
make test
```

Sans `--city`, le collecteur parcourt toute la liste. Répétez `--city` pour sélectionner plusieurs villes. La base par défaut est `data/weather.sqlite3`, modifiable avec `--database`. Le code de sortie 1 indique un échec partiel et conserve les écritures réussies. Le code 2 indique une erreur locale de configuration ou de stockage.

Le registre se trouve dans [`ingestion/config/cities.json`](ingestion/config/cities.json). Pour contrôler son extension de bout en bout avec PostgreSQL, lancez `bash scripts/check-run-log.sh` lorsque l’entrepôt est disponible.

</details>

## Données et attributions

Données météo, historiques et qualité de l’air fournies par Open-Meteo sous CC BY 4.0. L’utilisation du service public suit les conditions du fournisseur. [Documentation Open-Meteo](https://open-meteo.com/en/docs) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Conditions d’utilisation](https://open-meteo.com/en/terms).

La carte utilise MapLibre et affiche les attributions propres à chaque couche, notamment OpenStreetMap/OpenFreeMap, OpenTopoMap, NASA GIBS et EUMETSAT. La carte locale utilise Natural Earth. Le fond satellite NASA GIBS correspond au jour UTC précédent. [Couches et attributions du tableau de bord](frontend/README.md).
