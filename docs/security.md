# Revue de sécurité locale

PostgreSQL et la base de métadonnées Airflow restent sur deux réseaux Docker internes. L’API du projet et l’interface Airflow écoutent sur `127.0.0.1`. Le collecteur et le scheduler qui récupèrent les données météo disposent d’un accès sortant. L’API, le collecteur, dbt et les services Airflow retirent les capacités Linux et désactivent l’élévation de privilèges. Le conteneur PostgreSQL du projet conserve les droits nécessaires à l’initialisation et le serveur tourne sous `postgres`.

| Compte | Accès |
| --- | --- |
| `weather_admin` | Initialisation, migrations et maintenance PostgreSQL |
| `weather_reader` | Lecture des observations et des vues. L’API utilise ce compte. |
| `weather_writer` | Collecte et mises à jour autorisées dans raw. Les droits limitent les colonnes modifiables. |
| `weather_dbt` | Lecture des sources et gestion des schémas de transformation |
| `weather-dashboard` | Consultation de l’état Airflow avec le rôle viewer |
| `admin` (Airflow) | Administration et lancement manuel des DAG |

Les scripts d’initialisation génèrent des valeurs distinctes. Les secrets résident dans `.env`, `.env.airflow` et, pour le dashboard Airflow, `frontend/.env.local`. Ces fichiers sont ignorés par Git et protégés par le mode 600 dans WSL. Les requêtes métier utilisent des paramètres SQL et l’API valide les filtres, la pagination, les villes et les plages de dates.

Le navigateur lit le tableau de bord Next.js, qui appelle FastAPI côté serveur. Les appels directs depuis une autre origine ne reçoivent aucun en-tête d’autorisation CORS. L’API limite à 4 096 octets le chemin et la chaîne de requête cumulés (HTTP 414). Le plafond par défaut est de 1 200 requêtes par fenêtre de 60 secondes et par processus, sondes comprises. `WEATHER_API_REQUESTS_PER_MINUTE` permet de l’ajuster. HTTP 429 est accompagné de `Retry-After`. L’API et Next.js limitent l’intégration en iframe, le type MIME, le référent et l’accès à la caméra, au micro et à la géolocalisation. Leur CSP couvre aussi les URL de base, les formulaires et les objets embarqués.

## Contrôles dans WSL

```sh
make quality
python3 scripts/check-security-runtime.py
python3 scripts/check-installation.py
npm --prefix frontend run test:dashboard -- -g 'security headers|mobile search'
python3 scripts/check-secrets.py
npm --prefix frontend audit --json
pip-audit -r backend/requirements.txt -f json
```

Le contrôle de sécurité utilise un projet Docker jetable. Il vérifie les ports et les droits des rôles, la lecture autorisée, l’écriture refusée au lecteur, le CORS, les réponses 405/414/422/429, les en-têtes et la rotation de quatre mots de passe. Après rotation, il vérifie les anciens et nouveaux mots de passe en TCP sur le réseau interne, puis relance l’API et dbt avec les nouvelles valeurs. Sur l’installation Airflow jetable, la lecture d’un DAG a retourné 401 sans jeton et 200 avec le compte viewer. Une mise à jour par ce compte a retourné 403.

Gitleaks 8.30.1 n’a signalé aucune fuite dans l’historique local et les fichiers publiables du répertoire de travail. La configuration limite l’exception à deux noms de champs publics Open-Meteo que la règle de clés génériques avait signalés sur la fiche ville. npm audit et pip-audit 2.10.1 n’ont remonté aucun avis pour les dépendances résolues de l’application. Le workflow GitHub Actions rejoue ces trois contrôles et scanne les images taguées par commit avec Trivy (sévérité `CRITICAL`, correctifs disponibles uniquement).

## Images Docker

Trivy 0.77.0, base téléchargée le 9 décembre 2026. Les comptages incluent les occurrences par paquet. Trivy signale que le SBOM tiers de l’image Airflow peut limiter la détection.

| Image | Critiques avant → après | Élevées avant → après |
| --- | ---: | ---: |
| PostgreSQL 16.13 → 16.16 sur Debian Trixie | 16 → 2 | 230 → 102 |
| API, Python 3.13.18 sur Debian Bookworm → Trixie | 2 → 0 | 35 → 61 |
| Collecteur, Python 3.13.18 sur Debian Bookworm → Trixie | 2 → 0 | 35 → 61 |
| dbt, image Debian 11 → build local Debian Trixie | 37 → 0 | 1 734 → 64 |
| Airflow 3.4.0, image slim avec environnement dbt mis à jour | 7 → 6 | 512 → 511 |

```sh
docker compose pull postgres
docker compose --profile live --profile tools build api collector dbt
docker compose --env-file .env.airflow -f airflow.compose.yml build
for image in postgres:16.16-trixie france-weather-intelligence-api:local \
    france-weather-intelligence-collector:local france-weather-intelligence-dbt:local \
    france-weather-intelligence-frontend:local france-weather-airflow:3.4.0-dbt1.9-python3.13
do
  trivy image --image-src docker --scanners vuln --format json \
    --output "trivy-${image%%:*}.json" "$image"
done
```

Les alertes critiques PostgreSQL concernent `libxml2` (CVE-2026-6653, sans version corrigée dans la base du scan) et la bibliothèque Go embarquée par `gosu` (CVE-2025-68121). Cette dernière relève de la reconstruction du binaire fourni par l’image amont. Pour Airflow, les six alertes concernent `libxml2`, `linux-libc-dev` (CVE-2026-139281, CVE-2026-143060, CVE-2026-143150, CVE-2026-99362) et `openssh-client` (CVE-2026-60002). Le scan indique des correctifs pour trois des avis des en-têtes Linux. La base et le planificateur restent isolés localement. Les alertes élevées restantes incluent notamment des paquets Debian (glibc, OpenSSL, zstd), des composants Python des images et `sqlparse` dans dbt. La branche dbt 1.9 est désormais hors maintenance régulière, comme l’indique le journal de build. La migration vers une branche maintenue reste à vérifier avec les modèles et les DAG. Les versions et références de toutes les occurrences peuvent être reproduites avec les rapports JSON ci-dessus. Refaire le scan à chaque mise à jour des images et avant toute mise en ligne.

## Rotation

1. Sauvegarder la base et arrêter les services consommateurs pendant la fenêtre de maintenance, notamment l’API, la collecte et Airflow si celui-ci utilise l’entrepôt.
2. Ouvrir `docker compose exec postgres psql -U weather_admin -d weather`. Utiliser `\password weather_reader`, `\password weather_writer`, `\password weather_dbt` et `\password weather_admin` avec quatre nouvelles valeurs distinctes. La commande demande les valeurs sans les placer dans l’historique.
3. Reporter les valeurs correspondantes dans le fichier `.env` protégé, puis recréer les services qui en dépendent. Modifier `.env` seul ne change pas les mots de passe dans un volume déjà initialisé.
4. Redémarrer avec les commandes du README et vérifier `/ready`, une exécution dbt et le prochain cycle Airflow. La rotation d’essai inclut le refus des anciens mots de passe pour les quatre rôles.
5. Pour changer le mot de passe de la base Airflow, réaliser la même opération sur le compte `airflow` et mettre à jour `AIRFLOW_DB_PASSWORD` dans `.env.airflow` avant de recréer les services Airflow. Renouveler les secrets de signature en recréant ces services ensemble et renouveler les sessions. Garder l’ancienne clé Fernet disponible pendant la rotation via le mécanisme de rotation des clés d’Airflow afin de préserver les données déjà chiffrées.

Compose reste destiné au développement local. Il faut configurer TLS, les identités et permissions d’administration, un gestionnaire de secrets, des sauvegardes testées et une protection réseau avant une exposition externe. Le plafond FastAPI est local à un processus, et la CSP actuelle n’impose aucune politique de provenance des scripts. Les alertes d’images restantes font partie de la revue préalable à une mise en ligne.
