# 09 — Parcours de démonstration, 10 minutes

Tout se passe sur le **staging local**, sans entraînement. Le document [`docs/09_demonstration.md`](../../docs/09_demonstration.md) reste la référence pour
la préparation (terminaux, lot d'exemple) ; celui-ci donne l'ordre demandé et un plan B à chaque étape.

> Commandes enchaînées le 14/12/2026 (46 s) ; l'oral n'a pas été répété. Les durées sont des objectifs, sauf celles marquées « mesurée ».

## Préparation

```powershell
cd "$HOME\Desktop\projet deep"
.\.venv\Scripts\Activate.ps1
docker ps --filter name=sm-staging
```

| Onglet | Adresse | État pendant l'audit |
|---|---|---|
| Application | http://localhost:3200 | répond |
| Swagger | http://127.0.0.1:8200/docs | répond |
| MLflow | http://127.0.0.1:5001 | répond |
| Prefect | http://127.0.0.1:4200 | **à démarrer**, deux terminaux, voir [04](04_dictionnaire_fichiers_et_commandes.md#démarrer-une-interface) |
| Grafana | http://127.0.0.1:3201 | répond |
| Prometheus | http://127.0.0.1:9290/alerts | répond |
| CI | https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853 | exécution verte |

## 1. Architecture — 45 s (0:00)

| | |
|---|---|
| **Écran** | slide 5 |
| **Fichier** | [`docs/00_architecture.md`, l. 3](../../docs/00_architecture.md#L3) |
| **Commande** | aucune |
| **URL** | — |
| **Dire** | « Une photo entre à gauche, une alerte sort à droite. Entre les deux, tout est versionné et testé. Une personne décide de tout entraînement. » |
| **Attendu** | le jury a le plan en tête |
| **Plan B** | aperçu Markdown du schéma dans VS Code (`Ctrl+Maj+V`, avec l'extension Mermaid), ou PDF des slides |

## 2. Données et DVC, sans entraîner — 1 min (0:45)

| | |
|---|---|
| **Écran** | VS Code et terminal |
| **Fichier** | [`data.dvc`](../../data.dvc), puis `train` ([`dvc.yaml`, l. 26–52](../../dvc.yaml#L26-L52)) |
| **Commande** | `dvc dag`, puis `dvc status` |
| **URL** | — |
| **Dire** | « 3,9 Go de données tiennent dans un fichier de 5 lignes. La ligne `frozen` empêche tout réentraînement accidentel. » |
| **Attendu** | le graphe en 5 s (mesurée), puis « Data and pipelines are up to date » en 8 à 22 s (mesurée) |
| **Plan B** | montrer [`dvc.lock`](../../dvc.lock) et [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) |

> Lancer `dvc status` avant de parler, pour ne pas attendre en silence. Jamais `dvc repro` sans `--dry`.

## 3. MLflow et R1 — 1 min (1:45)

| | |
|---|---|
| **Écran** | expérience `smartmunicipality-roads`, puis *Models* |
| **Fichier** | `problems` ([`src/models/promote.py`, l. 39–51](../../src/models/promote.py#L39-L51)) |
| **Commande** | `python -m src.models.promote status` |
| **URL** | http://127.0.0.1:5001, puis http://127.0.0.1:5001/#/models |
| **Dire** | « Quatre configurations comparées. R1 est choisi sur la validation. L'alias `production` désigne ce modèle ; ce n'est pas un déploiement. » |
| **Attendu** | R1 à 0,5412 ; alias `candidate`, `production`, `staging` sur la v1 |
| **Plan B** | [`docs/images/mlflow_runs.png`](../../docs/images/mlflow_runs.png) et [`docs/images/mlflow_registry.png`](../../docs/images/mlflow_registry.png) |

## 4. API et Swagger — 45 s (2:45)

| | |
|---|---|
| **Écran** | Swagger, route `POST /predict` |
| **Fichier** | `create_app` ([`backend/app/main.py`, l. 263–569](../../backend/app/main.py#L263-L569)) |
| **Commande** | `curl.exe http://127.0.0.1:8200/health` |
| **URL** | http://127.0.0.1:8200/docs |
| **Dire** | « La documentation est produite par le code. Sans jeton, l'API refuse. » |
| **Attendu** | `"model_loaded":true` ; *Try it out* sur `/predict` avec une image, sans jeton : 401 |
| **Plan B** | [`docs/openapi.json`](../../docs/openapi.json) dans VS Code |

> `/health` affiche `"environment":"production"` : préciser qu'il s'agit du niveau de sécurité, dans une pile de staging.

## 5. Prédiction avec le modèle existant — 1 min 30 (3:30)

| | |
|---|---|
| **Écran** | page *Road Damage* |
| **Fichier** | `SegmentationEngine.predict_array` ([`backend/app/inference.py`, l. 321–362](../../backend/app/inference.py#L321-L362)) |
| **Commande** | aucune : choisir une photo, cliquer sur *Analyze* |
| **URL** | http://localhost:3200/dashboard/road-damage |
| **Dire** | « R1 classe chaque pixel. Les zones sont des zones suspectes, à vérifier sur place. » |
| **Attendu** | zones et statistiques en 1 s environ ; « Saved as inspection #… » |
| **Plan B** | connexion impossible : même page sur http://localhost:3000, en précisant qu'elle n'est pas surveillée ; sinon captures de la répétition |

> Se connecter **avant** la soutenance. Analyser une photo nouvelle : une photo déjà vue renvoie l'ancienne inspection.

## 6. Docker et staging — 1 min (5:00)

| | |
|---|---|
| **Écran** | terminal, puis VS Code |
| **Fichier** | [`backend/Dockerfile`](../../backend/Dockerfile), puis `check` ([`deploy/deploy.py`, l. 94–111](../../deploy/deploy.py#L94-L111)) |
| **Commande** | `docker ps --filter name=sm-staging`, puis `python deploy/deploy.py staging status` |
| **URL** | http://localhost:5000/v2/_catalog |
| **Dire** | « Cinq conteneurs, images lues dans un registre, étiquetées par le commit. Une version non saine est refusée. » |
| **Attendu** | 5 lignes `healthy` ; historique `03ae31f`, `1ad86c8` |
| **Plan B** | [`docs/06_deploiement.md`, l. 146](../../docs/06_deploiement.md#L146) |

## 7. Prefect — 1 min (6:00)

| | |
|---|---|
| **Écran** | *Deployments*, puis *Runs* |
| **Fichier** | `SCHEDULES` ([`src/flows/serve.py`, l. 16–21](../../src/flows/serve.py#L16-L21)), puis `refusal` ([`src/flows/retraining.py`, l. 77–85](../../src/flows/retraining.py#L77-L85)) |
| **Commande** | aucune pendant la démonstration |
| **URL** | http://127.0.0.1:4200 |
| **Dire** | « Quatre flows planifiés. Le système demande un réentraînement ; une personne l'autorise. » |
| **Attendu** | quatre déploiements `planifie` |
| **Plan B** | [`docs/images/prefect_deployments.png`](../../docs/images/prefect_deployments.png) et [`docs/images/prefect_runs.png`](../../docs/images/prefect_runs.png) |

## 8. Prometheus et Grafana — 1 min 15 (7:00)

| | |
|---|---|
| **Écran** | tableau « SmartMunicipality-AI », puis *Alerts* |
| **Fichier** | [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) |
| **Commande** | aucune |
| **URL** | http://127.0.0.1:3201, puis http://127.0.0.1:9290/alerts |
| **Dire** | « La prédiction que nous venons de faire est comptée ici. C'est le staging, pas une production. » |
| **Attendu** | API et modèle en service, compteur en hausse sous 15 à 30 s, 8 règles vertes |
| **Plan B** | [`docs/images/grafana.png`](../../docs/images/grafana.png) et [`docs/images/prometheus_alertes.png`](../../docs/images/prometheus_alertes.png) |

> Peu d'analyses récentes donnent des courbes presque vides. Élargir la période à 24 heures.

## 9. Drift et alertes — 1 min (8:15)

| | |
|---|---|
| **Écran** | terminal, puis VS Code |
| **Fichier** | `compare_group` ([`src/monitoring/drift.py`, l. 94–102](../../src/monitoring/drift.py#L94-L102)) |
| **Commande** | `python -m src.monitoring.drift --log monitoring/drift/exemple_journal.jsonl --reference monitoring/drift/reference.csv --out "$env:TEMP\drift_demo.json"` |
| **URL** | http://127.0.0.1:9290/alerts, règle `DriftDetecte` |
| **Dire** | « La moitié de ces images ont été assombries exprès. Le système le voit. Nous ne l'avons pas encore essayé sur de vraies photos. » |
| **Attendu** | `data_drift : drift` et `prediction_drift : warning`, en 3 s (mesurée) |
| **Plan B** | [`docs/images/prometheus_alertes.png`](../../docs/images/prometheus_alertes.png), alerte déjà déclenchée |

> Cette commande n'envoie rien à Grafana : l'alerte reste verte, c'est normal. Pour la faire passer au rouge en direct,
> suivre l'étape 8 de [`docs/09_demonstration.md`](../../docs/09_demonstration.md), puis la remise en état.

## 10. CI/CD, rollback et limites — 45 s (9:15)

| | |
|---|---|
| **Écran** | exécution GitHub, puis slide 14 |
| **Fichier** | [`.github/workflows/cd.yml`, l. 38–41](../../.github/workflows/cd.yml#L38-L41), [`deploy/deploy.py`, l. 131](../../deploy/deploy.py#L131) |
| **Commande** | aucune : ne pas lancer de rollback, il change la version en service |
| **URL** | https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853 |
| **Dire** | « Sept jobs verts à chaque push. Le déploiement GitHub est prêt mais éteint. Le retour arrière a été joué : 2 min 21 en automatique, 16 s à la main. Il manque un serveur, de vraies photos étiquetées et un réentraînement réel. » |
| **Attendu** | fin à 10:00, limites dites par vous et non par le jury |
| **Plan B** | résultats de [`docs/06_deploiement.md`, l. 117](../../docs/06_deploiement.md#L117) |

## Si le temps manque

Garder les étapes 1, 3, 5, 8 et 10, soit 5 min 15. Montrer les autres sur les slides.

## Après la démonstration

Arrêter MLflow et Prefect avec `Ctrl+C`. Laisser tourner Docker. Le parcours ci-dessus n'a rien déployé ni entraîné ; il a
seulement ajouté une inspection au compte de démonstration.
