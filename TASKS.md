# Suivi du cahier des charges

Le [cahier des charges intégral](docs/cahier-des-charges.md) conserve les tâches et critères d’acceptation. Le tableau indique le travail constaté dans le dépôt. Les commandes et résultats historiques sont consignés dans [PROGRESS.md](PROGRESS.md).

| Phase | État | Acquis et critères restant à valider |
| --- | --- | --- |
| 1. Initialisation | Partielle | Audit WSL, environnement Python, exclusions Git, secrets, ADR et dépendances des conteneurs en place. Restent Ruff, Pytest, typage, outillage frontend et premier historique Git. |
| 2. Géographie | Socle validé | 20 villes, 13 régions, JSON validé et dimension PostgreSQL. Ajouter un test d’extension du registre jusqu’à la base. |
| 3. Client météo | Partielle | Conditions, prévisions, unités, validation, retries et appels réels vérifiés. Compléter la matrice variables/résolutions, les tests de panne et les métriques. |
| 4. Historique et quotas | Partielle | Backfill ERA5 réentrant et réservations persistantes pour le collecteur PostgreSQL. Restent rétention configurable, planification et adaptation automatique de cadence. |
| 5. Entrepôt | Partielle | Migrations, rôles, données raw distinctes, restauration et déduplication testées. Créer ingestion_runs et vérifier ses compteurs lors des échecs partiels. |
| 6. Airflow | Validée | Six DAGs planifiés, échec et reprise vérifiés, aperçu de rétention testé et deux cycles automatiques collecte, transformation dbt et validation reliés au journal PostgreSQL. |
| 7. dbt | Validée | Staging, modèles intermédiaires et neuf marts validés. Tests de fraîcheur par source et par ville, documentation HTML et intégration Airflow vérifiés. La route régionale est restée disponible pendant les builds testés. |
| 8. Qualité de l’air | Partielle | CAMS Europe, indice européen, six polluants, PostgreSQL et route par ville. Restent agrégats régionaux, planification et affichage. |
| 9. FastAPI | Routes de lecture validées | Routes météo, air, villes, comparaison, analyses nationales et régionales, extrêmes, état du pipeline et fraîcheur vérifiées sur les marts en S4.1 et S4.2. Compatibilité /v1, /ready et HTTP 503 validés. S6.3 a validé les protections HTTP locales. Les mesures de performance relèvent de S6.4 et la route assistant de S8.1. |
| 10. Frontend Next.js | Partielle | Accueil et fiches villes validés en S5.1. Carte interactive validée en S5.2 avec les 20 villes, le clavier, les filtres régionaux, l’EAQI et le fond local. Restent les pages prévisions, air, analyses, opérations et paramètres, puis les vérifications de bout en bout. |
| 11. Ollama | Avancée | Assistant local facultatif, outils de lecture, provenance, timeouts, vérification factuelle et mode dégradé. |
| 12. MCP | Avancée | SDK officiel, neuf outils de lecture, validation des paramètres et test depuis un client. |
| 13. Machine learning | Optionnelle | Après le MVP, choisir un cas appuyé par les données, comparer à une baseline avec séparation temporelle et documenter les limites. |
| 14. Docker | Partielle | S6.1 a vérifié le démarrage depuis des volumes neufs, le redémarrage et la restauration dans deux projets isolés. Next.js est vérifié depuis WSL. Les images sont estampillées par SHA, le déploiement A → B → retour arrière est vérifié sur volume conservé. Les mesures de ressources restent à effectuer. |
| 15. Observabilité | Avancée | Métriques, tableaux Grafana, alertes et diagnostic via profils optionnels. |
| 16. Sécurité | Validée en local | S6.3 a vérifié les rôles, la rotation PostgreSQL, les protections HTTP et les scans des dépendances, des images et des secrets. Les alertes résiduelles et les limites de Compose sont consignées dans [la revue de sécurité](docs/security.md). |
| 17. QA | Parcours validés | S6.1 a vérifié l’installation et la restauration. S6.2 a validé les parcours Playwright sur ordinateur et mobile, les contrôles d’accessibilité, la mesure de couverture et la panne externe jusqu’à l’avertissement de fraîcheur. Le scénario de panne couvre désormais le relevé conservé, le badge « Relevé ancien » puis la reprise fraîche. |
| 18. CI/CD | Implémentée localement | Workflow GitHub Actions pour Python, PostgreSQL, Airflow, dbt, frontend, Docker et sécurité, plus Dependabot. Tous les composants ont été rejoués localement ; le premier run distant est à confirmer après push. Voir [la fiche de démonstration](docs/deploiement-demo.md). |
| 19. Performance | À mesurer | p95 API, plans SQL, chargement frontend, CPU/RAM et conditions de mesure reproductibles. |
| 20. Documentation | Partielle | README, architecture, ADR, opérations PostgreSQL, API et dbt. Compléter les guides, captures réelles, démonstration et licence du code. |
| 21. Publication GitHub | En attente | Revue des secrets, licences et attributions, commits cohérents et préparation de release. Accord utilisateur requis avant publication distante. |
| 22. Déploiement avancé | Optionnelle | À évaluer après validation locale et selon l’hébergement disponible. |

## Ordre de livraison du MVP

1. Finaliser les journaux d’exécution en base et intégrer Airflow avec un premier cycle collecte → transformation → validation, puis vérifier deux cycles et étendre aux six DAG.
2. Compléter les marts et aligner le contrat FastAPI sur les vues analytiques.
3. Brancher Next.js et la carte sur les routes validées, puis tester le parcours de bout en bout.
4. Poursuivre la validation du MVP après l’installation propre de S6.1 avec les tests de bout en bout, la sécurité, la CI et la documentation de démonstration.

Pour exécuter ce plan, suivre les [sprints ordonnés et critères d’acceptation](docs/sprints.md). La tâche ouverte et son état sont calculés par `python3 scripts/sprint.py status` à partir du [journal de revue](docs/revues-sprints.json).
