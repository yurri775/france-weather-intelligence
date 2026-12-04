# Plan des sprints

Le [suivi des phases](../TASKS.md) décrit les acquis. Les tâches ci-dessous sont ordonnées pour livrer le MVP, puis les extensions du [cahier des charges](cahier-des-charges.md). Les sprints sont définis par leur résultat. Les identifiants restent stables pour conserver le lien avec les décisions de revue.

## S0 · Établir le point de départ

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S0.1 | Référence de fonctionnement du dépôt actuel | Rejouer les tests Python et dbt, vérifier /health, 20 villes distinctes dans les conditions actuelles et 13 régions totalisant 20 villes pour le 25 novembre 2026. |

## S1 · Fiabiliser les collectes et préparer Airflow · phases 1 à 5, 8 et 17

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S1.1 | Journal PostgreSQL ingestion_runs | Sur une base de test, appliquer la migration, exécuter une collecte réussie, une relance identique et un échec partiel. Comparer statuts, horaires et compteurs aux lignes réellement reçues, écrites et rejetées. |
| S1.2 | Chaîne qualité Python et registre géographique extensible | Depuis un environnement neuf, lancer Ruff, typage et Pytest. Ajouter une ville dans une configuration de test et la retrouver en base sans modifier le collecteur. |
| S1.3 | Contrat des quatre collecteurs | Vérifier variables, résolutions, unités, provenance, valeurs nulles et logs. Rejouer les tests 429, Retry-After, timeout et panne partielle avec conservation du dernier échantillon valide. |
| S1.4 | Quotas, reprise et rétention configurables | Vérifier deux collecteurs concurrents sous un budget réduit, le ralentissement et la reprise. Interrompre un backfill, le reprendre et tester la rétention sur une base jetable. |

## S2 · Orchestrer les traitements · phases 6 et 14

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S2.1 | Environnement Airflow 3.x local | Démarrer depuis un volume de test neuf, contrôler la santé des services, la base de métadonnées et les permissions des conteneurs. Vérifier l’absence du socket Docker. |
| S2.2 | Premier DAG de collecte météo | Observer deux cycles automatiques consécutifs, relier chaque exécution au journal et vérifier l’idempotence. Vérifier qu’un seul ordonnanceur déclenche cette collecte. |
| S2.3 | DAG de prévisions, d’air et de backfill | Importer et déclencher les trois DAG. Vérifier fenêtres, reprises, quotas et persistance après redémarrage. |
| S2.4 | DAG qualité et maintenance | Contrôler l’import des six DAG prévus. Provoquer un échec de test et vérifier l’alerte, les retries bornés, la visibilité de l’erreur et la reprise. |

## S3 · Compléter les transformations · phase 7

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S3.1 | Modèles staging et intermediate du cahier | Exécuter dbt build. Vérifier grain, unités, déduplication et sélection des dernières prévisions. Tester heures manquantes et changement d’heure. |
| S3.2 | Marts météo et qualité de l’air | Comparer les résultats ville, région, comparaison et extrêmes à des requêtes indépendantes sur une période connue. Vérifier chaque modèle demandé. |
| S3.3 | Marts santé et fraîcheur, intégration Airflow | Vérifier dbt build, fraîcheur et génération des docs. Observer deux cycles collecte → transformation → validation puis rendre une source obsolète en test et constater le signal. |

## S4 · Finaliser le contrat de lecture · phase 9

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S4.1 | Routes /api/v1 pour villes, météo et air, ainsi que /ready | Comparer OpenAPI à la liste du cahier. Tester filtres, pagination, erreurs et compatibilité des routes /v1 déjà utilisées. |
| S4.2 | Comparaison, analytics, pipeline et fraîcheur | Vérifier les réponses contre les marts, y compris agrégats nationaux et régionaux, extrêmes et statuts dégradés. Tester l’indisponibilité de PostgreSQL. |

## S5 · Rendre le MVP utilisable dans le navigateur · phase 10

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S5.1 | Projet Next.js, design system, Overview et City Details | Build de production, lint et typage réussis. Vérifier la navigation et comparer température, unité, source et date à la réponse FastAPI. |
| S5.2 | Live Map | Sélectionner une ville sur la carte et au clavier, vérifier la fiche associée pour les 20 villes sur ordinateur et mobile. |
| S5.3 | Pages Forecast, Air Quality et Analytics | Vérifier périodes, graphiques et catégories contre les données API. Tester chargement, erreur, données absentes et obsolètes. |
| S5.4 | Data Operations et Settings | Vérifier les métriques contre les journaux, puis tester le thème, les unités et la persistance des préférences. La page AI Assistant est livrée en S8.1. |

## S6 · Valider et documenter le MVP · phases 14, 16, 17, 19 et 20

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S6.1 | Installation complète, sauvegarde et restauration | Partir d’un volume neuf isolé et suivre le README. Valider services, migrations, persistance, restauration et coexistence avec l’ancien projet. |
| S6.2 | Tests de bout en bout et accessibilité | Exécuter Playwright sur ordinateur et mobile, mesurer la couverture Python et tester une panne externe jusqu’à l’avertissement de fraîcheur visible à l’écran. |
| S6.3 | Revue de sécurité | Tester rôles, secrets, rotation, CORS et validations. Exécuter les scans dépendances, images et secrets, puis consigner les écarts et les corrections. |
| S6.4 | Performances et documentation de démonstration | Mesurer p95, ressources, chargement et requêtes SQL. Vérifier l’installation documentée, les attributions, les captures et la démonstration sur données réelles. |

## S7 · Industrialiser et préparer la publication · phases 15, 18, 20 et 21

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S7.1 | CI et suivi des dépendances | Vérifier les jobs Python, data, frontend, Docker et sécurité. Montrer un changement invalide détecté. Obtenir l’accord utilisateur avant tout push. |
| S7.2 | Profil Prometheus/Grafana | Vérifier les métriques et reproduire localement un retard et une panne qui déclenchent une alerte consultable. |
| S7.3 | Dossier de release | Revoir licences, attributions, commits, vidéo et présentation. Distinguer préparation locale et publication distante, soumise à accord explicite. |

## S8 · Extensions après validation du MVP · phases 11 à 13 et 22

| ID | Livrable | Contrôle d’acceptation du superviseur |
| --- | --- | --- |
| S8.1 | Ollama local et page AI Assistant | Tester les questions du cahier sur données réelles, les sources et les horodatages, les outils en lecture et le mode dégradé sans Ollama. |
| S8.2 | Serveur MCP | Appeler les neuf outils avec un client indépendant, tester les entrées invalides et vérifier l’absence de droit d’écriture. |
| S8.3 | Étude ML optionnelle | Si retenue, documenter provenance, baseline, séparation temporelle et métriques. Sinon, consigner la décision de périmètre de l’utilisateur. |
| S8.4 | Déploiement avancé optionnel | Si retenu, valider le déploiement autorisé et sa restauration. Sinon, consigner le choix de démonstration locale. Tout service facturable nécessite un accord explicite. |
