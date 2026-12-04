# Suivi du cahier des charges

Le [cahier des charges intégral](docs/cahier-des-charges.md) conserve les tâches et critères d’acceptation. Le tableau indique le travail constaté dans le dépôt. Les commandes et résultats historiques sont consignés dans [PROGRESS.md](PROGRESS.md).

| Phase | État | Acquis et critères restant à valider |
| --- | --- | --- |
| 1. Initialisation | Partielle | Audit WSL, environnement Python, exclusions Git, secrets, ADR et dépendances des conteneurs en place. Restent Ruff, Pytest, typage, outillage frontend et premier historique Git. |
| 2. Géographie | Socle validé | 20 villes, 13 régions, JSON validé et dimension PostgreSQL. Ajouter un test d’extension du registre jusqu’à la base. |
| 3. Client météo | Partielle | Conditions, prévisions, unités, validation, retries et appels réels vérifiés. Compléter la matrice variables/résolutions, les tests de panne et les métriques. |
| 4. Historique et quotas | Partielle | Backfill ERA5 réentrant et réservations persistantes pour le collecteur PostgreSQL. Restent rétention configurable, planification et adaptation automatique de cadence. |
| 5. Entrepôt | Partielle | Migrations, rôles, données raw distinctes, restauration et déduplication testées. Créer ingestion_runs et vérifier ses compteurs lors des échecs partiels. |
| 6. Airflow | À développer | Image Airflow 3.x, métadonnées dédiées, six DAG, dbt isolé, limites de concurrence, alertes et deux cycles automatiques consécutifs. Le processus périodique actuel couvre uniquement les conditions actuelles. |
| 7. dbt | Partielle | Sources géographie/historique, staging, agrégats journaliers et régionaux. Compléter les sources et modèles prévus pour les conditions, prévisions, air, anomalies, comparaisons, extrêmes, santé et fraîcheur. Ajouter tests de fraîcheur et documentation des colonnes. |
| 8. Qualité de l’air | Partielle | CAMS Europe, indice européen, six polluants, PostgreSQL et route par ville. Restent agrégats régionaux, planification et affichage. |
| 9. FastAPI | Partielle | Santé, données actuelles, historique, prévisions, air par ville et agrégat régional. Aligner le contrat /api/v1 avec les routes existantes /v1, puis ajouter /ready, villes, comparaison, analytics national/extrêmes, fraîcheur et état du pipeline. Vérifier filtres, pagination et erreurs. |
| 10. Frontend Next.js | À développer | Overview, City Details, Live Map, Forecast, Air Quality, Analytics, Data Operations, AI Assistant et Settings. Valider responsive, accessibilité, cache, erreurs, fraîcheur, Playwright et build de production. |
| 11. Ollama | Avancée | Assistant local facultatif, outils de lecture, provenance, timeouts, vérification factuelle et mode dégradé. |
| 12. MCP | Avancée | SDK officiel, neuf outils de lecture, validation des paramètres et test depuis un client. |
| 13. Machine learning | Optionnelle | Après le MVP, choisir un cas appuyé par les données, comparer à une baseline avec séparation temporelle et documenter les limites. |
| 14. Docker | Partielle | PostgreSQL, collecteur, dbt et FastAPI isolés. Intégrer Airflow et Next.js, vérifier les ressources et rejouer le démarrage du MVP sur un volume neuf. |
| 15. Observabilité | Avancée | Métriques, tableaux Grafana, alertes et diagnostic via profils optionnels. |
| 16. Sécurité | Partielle | Secrets locaux, rôles distincts et ports liés à localhost. Restent audits de dépendances, scan d’images et de secrets, rotation et validation des protections HTTP. |
| 17. QA | Partielle | Tests Python, contrôles dbt, smoke tests API et restauration. Mesurer la couverture et vérifier le parcours complet avec panne externe jusqu’à l’interface. |
| 18. CI/CD | À développer | GitHub Actions pour Python, PostgreSQL, Airflow, dbt, frontend, Docker et sécurité. Ajouter le suivi des dépendances. |
| 19. Performance | À mesurer | p95 API, plans SQL, chargement frontend, CPU/RAM et conditions de mesure reproductibles. |
| 20. Documentation | Partielle | README, architecture, ADR, opérations PostgreSQL, API et dbt. Compléter les guides, captures réelles, démonstration et licence du code. |
| 21. Publication GitHub | En attente | Revue des secrets, licences et attributions, commits cohérents et préparation de release. Accord utilisateur requis avant publication distante. |
| 22. Déploiement avancé | Optionnelle | À évaluer après validation locale et selon l’hébergement disponible. |

## Ordre de livraison du MVP

1. Finaliser les journaux d’exécution en base et intégrer Airflow avec un premier cycle collecte → transformation → validation, puis vérifier deux cycles et étendre aux six DAG.
2. Compléter les marts et aligner le contrat FastAPI sur les vues analytiques.
3. Brancher Next.js et la carte sur les routes validées, puis tester le parcours de bout en bout.
4. Valider installation propre, sécurité, CI et documentation de démonstration avant les modules avancés.

Pour exécuter ce plan, suivre les [sprints ordonnés et critères d’acceptation](docs/sprints.md). La tâche ouverte et son état sont calculés par `python3 scripts/sprint.py status` à partir du [journal de revue](docs/revues-sprints.json).
