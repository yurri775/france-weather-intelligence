# Démonstration vidéo · 3 minutes

Scénario reproductible pour enregistrer la démonstration : versionnement par commit, déploiement A → B, retour arrière A, panne Open-Meteo avec reprise, puis restauration PostgreSQL mesurée. Les commandes s’exécutent depuis le dépôt local dans WSL. L’enregistrement écran se fait avec l’outil de ton choix (OBS, Game Bar, etc.) ; aucune capture n’est générée par le dépôt.

Commits de démonstration :

- **A** = `f7f5640539cf5f92763c5186c5eb607d5d30b0d6`
- **B** = `a56e595d97ca8c9f8b3b6e5263e991a860d7a098`

## Avant l’enregistrement · préconstruire les images

Les commandes ci-dessous construisent les images des deux commits et nettoient uniquement le projet de démonstration `demo-video`. Elles ne touchent pas la pile locale habituelle.

```bash
cd /home/yurri/france-weather-intelligence

python3 scripts/deploy.py deploy --ref f7f5640539cf5f92763c5186c5eb607d5d30b0d6 \
  --project demo-video --api-port 0 --frontend-port 0
python3 scripts/deploy.py cleanup --project demo-video

python3 scripts/deploy.py deploy --ref a56e595d97ca8c9f8b3b6e5263e991a860d7a098 \
  --project demo-video --api-port 0 --frontend-port 0
python3 scripts/deploy.py cleanup --project demo-video
```

Vérifier que les ports `18001` et `13000` sont libres (sinon remplacer par deux ports libres dans toutes les commandes). La pile locale peut rester allumée : la démonstration utilise un projet Compose isolé.

## Découpage 3 minutes

### 0:00–0:15 · Contexte

```bash
git log --oneline -3
git status --short
```

Montrer les commits A et B et l’arborescence `.github/workflows/ci.yml`.

### 0:15–0:55 · Déployer A (versionné par SHA)

```bash
python3 scripts/deploy.py deploy --ref f7f5640539cf5f92763c5186c5eb607d5d30b0d6 \
  --project demo-video --api-port 18001 --frontend-port 13000 \
  --seed-city paris --city paris

curl -fsS http://127.0.0.1:18001/version; echo
curl -fsSI http://127.0.0.1:18001/version | grep -i '^x-weather-version'
docker image inspect france-weather-intelligence-api:f7f5640539cf \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Dans le navigateur, ouvrir `http://127.0.0.1:13000`, montrer le pied de page avec la version A et la fiche Paris. Le script affiche aussi `Verified API version …, page HTTP 200, paris … °C (fresh)`.

### 0:55–1:30 · Déployer B sur le même volume

```bash
python3 scripts/deploy.py deploy --ref a56e595d97ca8c9f8b3b6e5263e991a860d7a098 \
  --project demo-video --api-port 18001 --frontend-port 13000 --city paris

curl -fsS http://127.0.0.1:18001/version; echo
docker compose -p demo-video exec -T postgres psql -XAtq -U weather_admin -d weather \
  -c 'SELECT count(*) FROM raw.weather_current;'
```

Rafraîchir le navigateur : la version du pied de page passe à B, Paris reste affiché, le compteur d’observations n’a pas disparu.

### 1:30–2:05 · Retour arrière vers A

```bash
python3 scripts/deploy.py rollback --project demo-video --city paris
curl -fsS http://127.0.0.1:18001/version; echo
```

Rafraîchir le navigateur : le pied de page revient à A et Paris reste disponible. Le volume PostgreSQL du projet `demo-video` n’a pas été recréé.

### 2:05–2:40 · Panne Open-Meteo et reprise

```bash
python3 scripts/check-weather-outage.py
```

Montrer les trois étapes : relevé frais à 7,8 °C, puis `Collector stale: ('failed', 0, 0, 0, 1)` avec conservation du dernier relevé et badge « Relevé ancien », puis reprise avec nouveau relevé à 9,2 °C et badge « À jour ». Le script exécute les tests Playwright desktop et mobile et affiche la couverture FastAPI (84 %). Pour gagner du temps en montage, accélérer ou couper les longues lignes de build.

### 2:40–3:00 · Restauration PostgreSQL mesurée

```bash
python3 scripts/check-restore.py --output data/demo/restore.json
```

Le script utilise l’entrepôt local réel, crée une base séparée `weather_restore_*`, vérifie les empreintes des neuf tables brutes, les observations, le journal d’ingestion et les droits `weather_reader`, puis affiche les durées `pg_dump`, `createdb`, `pg_restore` et le total.

Terminer éventuellement hors caméra par le nettoyage du seul projet de démonstration :

```bash
python3 scripts/deploy.py cleanup --project demo-video
```

> `cleanup` supprime les conteneurs, réseaux et le volume du projet isolé `demo-video`. Ne jamais l’utiliser sur le projet de la pile locale habituelle.

## Raccourci de montage

L’exécution complète dure environ 3 à 4 minutes avec les attentes de démarrage. Pour tenir exactement 3 minutes, enregistrer les segments dans l’ordre ci-dessus puis accélérer les phases de démarrage PostgreSQL/API/frontend (par exemple ×4) ou couper les lignes de construction déjà en cache. Ne pas accélérer les sorties de vérification `Verified…`, `ROLLBACK…`, les trois étapes de panne ni les durées de restauration.
