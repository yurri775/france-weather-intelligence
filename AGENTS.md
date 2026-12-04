# Travail par sprints

Pour les tâches du cahier des charges, consulter docs/sprints.md et lancer `python3 scripts/sprint.py` depuis WSL avant de commencer. TASKS.md suit les phases et PROGRESS.md contient les résultats détaillés. Le journal docs/revues-sprints.json pilote l’ordre de réalisation.

1. Implémenter uniquement la tâche ouverte et exécuter ses contrôles. Les tâches d’un sprint peuvent nécessiter plusieurs sessions.
2. Soumettre le résultat avec la commande ci-dessous et les preuves réellement obtenues.
3. Confier la revue à un agent superviseur indépendant. Il lit le critère du sprint, inspecte le livrable et reproduit les contrôles depuis le dépôt. Il communique un verdict, les commandes, les résultats et les éventuels écarts. Une preuve absente ou un contrôle impossible laisse la tâche en revue ou entraîne un rejet.
4. Reporter le verdict du superviseur dans le journal avec son identité et ses preuves. Un rejet rouvre la même tâche. Après correction, soumettre une nouvelle revue. Seule une acceptation rend la tâche suivante disponible.
5. Mettre PROGRESS.md à jour avec les résultats. Pour les tâches optionnelles, consigner le choix de périmètre et faire vérifier cette décision. Respecter les autorisations du cahier pour la publication ou les ressources payantes.

Commandes de suivi dans WSL (remplacer les exemples de preuves par les résultats observés).

```sh
python3 scripts/sprint.py status
python3 scripts/sprint.py submit S1.1 --actor developpeur --evidence "Livrable, commandes et résultats"
python3 scripts/sprint.py reject S1.1 --actor superviseur --evidence "Critère en échec et résultat reproduit"
```

La commande `accept` utilise les mêmes arguments que `reject`. Les identités sont déclaratives. Le script contrôle l’ordre et enregistre la revue indépendante effectuée par l’équipe.
