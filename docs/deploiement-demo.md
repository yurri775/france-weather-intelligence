# Déploiement versionné, panne Open-Meteo et restauration

Fiche de preuve des parcours DevOps exécutés localement le 25 décembre 2026 dans WSL avec Docker Compose. Les mesures sont celles des sorties réelles des scripts ; les journaux complets restent dans `data/demo/` (répertoire ignoré par Git). La vidéo de démonstration se filme avec les commandes de [docs/demo-video.md](demo-video.md).

## Versionnement par commit

- Chaque image applicative (API, collecteur, dbt, frontend) est construite avec le SHA du commit déployé. Le dépôt Git est exporté dans `data/releases/<sha>` par `git archive`, puis les images reçoivent le tag `<sha-court>` et le label OCI `org.opencontainers.image.revision=<sha>`.
- Le SHA est injecté dans `WEATHER_VERSION`. L’API l’expose via `GET /version` (`{"version":"<sha>","service":"api"}`) et l’en-tête `X-Weather-Version`. Le pied de page Next.js l’affiche dans `data-testid="deployed-version"`.
- Aucun tag `latest` n’est utilisé : les valeurs locales par défaut sont explicites (`:local`) et `scripts/deploy.py` passe des tags par SHA à Compose.
- Chaque déploiement utilise un projet Compose isolé (`-p <projet>`) et son propre volume PostgreSQL. L’état et l’historique sont enregistrés dans `data/deployments/<projet>.json`.

## Déploiement A → B → retour arrière A

Commits de l’exercice :

- **A** : `f7f5640539cf5f92763c5186c5eb607d5d30b0d6`
- **B** : `a56e595d97ca8c9f8b3b6e5263e991a860d7a098`

Commande exécutée :

```bash
python3 scripts/check-deployment.py \
  --ref-a f7f5640539cf5f92763c5186c5eb607d5d30b0d6 \
  --ref-b a56e595d97ca8c9f8b3b6e5263e991a860d7a098
```

Résultat : **ROLLBACK EXERCISE PASSED in 154.27 s** sur le projet jetable `weather-rollback-a02154f9`, avec collecte Open-Meteo réelle pour Paris.

| Étape | Version API, en-tête et pied de page | Vérification métier | Durée |
| --- | --- | --- | ---: |
| Déploiement A | SHA A sur `/version`, `X-Weather-Version` et page HTTP 200 | Paris 10,8 °C, statut `fresh` | 60,13 s |
| Déploiement B (même volume) | SHA B sur `/version`, en-tête et page HTTP 200 | Paris 10,8 °C, statut `fresh` | 47,16 s |
| Retour arrière vers A | SHA A sur `/version`, en-tête et page HTTP 200 | Paris 10,8 °C, statut `fresh` | 43,06 s |

L’empreinte des neuf tables brutes (`dim_location`, `weather_current`, `weather_history`, `forecast_snapshot`, `forecast_hourly`, `forecast_daily`, `air_quality`, `ingestion_runs`, `open_meteo_usage`) est enregistrée après A puis comparée après B et après le retour à A : elle reste identique. Le volume PostgreSQL n’est pas supprimé entre les étapes. Le nettoyage final ne vise que le projet `weather-rollback-a02154f9`.

## Panne Open-Meteo, signal de fraîcheur et reprise

Le scénario contrôlé est exécuté uniquement dans les tests/CI (`scripts/check-weather-outage.py`, `ingestion/tests/check_weather_outage.py`, `frontend/tests/outage.spec.ts`). L’application opérationnelle continue d’utiliser les données réelles Open-Meteo ; aucun mock n’est branché dans l’application.

Le script crée une base de test temporaire, démarre une API dédiée avec couverture et rejoue trois phases sur Paris :

1. **Open-Meteo répond** : le collecteur insère un relevé à **7,8 °C**. L’API et le tableau de bord affichent le relevé avec le badge **« À jour »**.
2. **Open-Meteo est indisponible** : trois tentatives expirent (`attempt=1`, `attempt=2`, `attempt=3`, `TimeoutError`). Le collecteur échoue proprement (`failed=1`, zéro écriture). Le dernier relevé valide reste servi ; son âge est avancé d’une heure dans la base de test ; l’API et le tableau de bord affichent le même relevé avec le badge **« Relevé ancien »**. La lecture n’est pas remplacée par une valeur inventée.
3. **Open-Meteo revient** : le collecteur reçoit HTTP 200 et insère un nouveau relevé à **9,2 °C** (`inserted=1`, `failed=0`). La base contient alors deux relevés Paris (`2|9.2` vérifié en SQL) et l’interface repasse au badge **« À jour »**.

Résultat mesuré :

- Les six exécutions Playwright (desktop Chromium et Pixel 7 pour chacune des trois phases) passent.
- La couverture FastAPI sur le scénario de panne est de **84 %** (`TOTAL 581 statements, 76 missed`, branches incluses).
- La base et le conteneur de test sont supprimés à la fin ; la base opérationnelle n’est pas modifiée.

## Restauration PostgreSQL dans une base séparée

Commande exécutée sur l’entrepôt local réel :

```bash
python3 scripts/check-restore.py --output data/demo/restore.json
```

Résultat :

- Base cible séparée : `weather_restore_a68596ff` (archive `4 320 244` octets), supprimée en fin de contrôle. La base source reste disponible.
- Observations restaurées : **4 501** relevés actuels et **24 984** heures ERA5.
- Journal d’ingestion restauré : **537** exécutions, dernière `weather_current_ingestion|success|20`.
- Droits `weather_reader` : lecture des observations, du journal et des analytiques confirmée ; écriture refusée.
- Empreintes des neuf tables brutes identiques entre la source et la base restaurée.

| Opération | Durée mesurée |
| --- | ---: |
| `pg_dump -Fc` | 1,98 s |
| `createdb` | 0,92 s |
| `pg_restore --single-transaction --exit-on-error` | 4,50 s |
| **Total du contrôle (connexions, contrôles et empreintes inclus)** | **34,28 s** |

Le même parcours a été vérifié sur le scénario CI avec données de test contrôlées : `deploy.py --fixture-city paris` sur le projet isolé `weather-ci-sim-424126`, puis `check-restore.py --project ...` (1 relevé, 1 exécution, empreintes identiques, durée totale 5,94 s).

## Intégration continue

Le workflow [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) est déclenché sur `push` vers `main`, sur `pull_request` et manuellement. Il contient six jobs :

| Job | Contenu |
| --- | --- |
| `python` | `make quality` (Ruff, mypy, Pytest) puis `make coverage` |
| `frontend` | `npm ci`, ESLint, TypeScript, build Next.js |
| `data` | PostgreSQL de test, `dbt compile`, migrations, fixtures dbt, fixtures API, journal d’ingestion, import des six DAGs Airflow |
| `outage` | Installation de Chromium, build des images, rejeu frais → périmé → reprise avec Playwright |
| `docker` | Validation Compose, build des images par SHA, déploiement avec données fixture, restauration séparée, scans Trivy des quatre images, nettoyage du projet jetable |
| `security` | Gitleaks sur l’historique et les fichiers publiables, `pip-audit`, `npm audit` |

`.github/dependabot.yml` surveille les dépendances pip, npm, Docker et GitHub Actions. Les composants ont été vérifiés localement (voir ci-dessous). L’exécution GitHub Actions elle-même et son lien sont consignés après le push autorisé.

## Contrôles locaux complémentaires

| Contrôle | Résultat |
| --- | --- |
| `make quality` | Ruff et mypy OK, 32 tests OK |
| `make coverage` | 32 tests, couverture ingestion 55 % |
| `npm --prefix frontend run lint`, `typecheck`, `build` | OK |
| `bash scripts/check-dbt-staging.sh` | 67 contrôles dbt OK dont 19 modèles et 48 tests |
| `bash scripts/check-api-fixtures.sh` | OK (données absentes, fraîcheur, HTTP 503) |
| `bash scripts/check-run-log.sh` | OK (journal, révisions et provenance) |
| `bash scripts/check-dags.sh` | 6 DAGs importés sans erreur |
| `python3 scripts/check-security-runtime.py` | CORS, en-têtes, 429/Retry-After, rotation des 4 rôles et reconnexion API/dbt OK |
| Gitleaks 8.30.1 | Aucune fuite dans l’historique et les fichiers publiables |
| `pip-audit` 2.10.1 / `npm audit` | Aucune vulnérabilité connue |
| Trivy 0.77.0 | Scan local historique documenté dans [docs/security.md](security.md) ; le workflow rejoue le scan des images estampillées à chaque push |

## Limites et périmètre

- Compose reste la cible de déploiement locale. Terraform, Kubernetes et un hébergement distant ne sont pas implémentés dans ce lot.
- Les scans Trivy des images construites par le workflow dépendent du run GitHub Actions.
- La vidéo de 3 minutes n’est pas générée par le dépôt : le scénario et les commandes prêtes à filmer sont dans [docs/demo-video.md](demo-video.md).
