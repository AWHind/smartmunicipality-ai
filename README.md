# SmartMunicipality-AI

Plateforme d'inspection de la voirie par segmentation sémantique : un modèle **U-Net / ResNet-34**
détecte les **fissures** et les **nids-de-poule** sur des photos de chaussée. Une API **FastAPI**
(ONNX Runtime, CPU) sert le modèle, et une application **Next.js** permet d'analyser des images, de
suivre les inspections (statuts, sévérité, équipes) et de consulter statistiques et carte.

> Projet académique — voir [Licence](#licence). Le jeu de données n'est pas distribué avec ce dépôt.

---

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Structure du dépôt](#structure-du-dépôt)
- [Résultats du modèle](#résultats-du-modèle)
- [Prérequis](#prérequis)
- [Données et modèles (DVC)](#données-et-modèles-dvc)
- [Pipeline DVC](#pipeline-dvc)
- [Orchestration (Prefect)](#orchestration-prefect)
- [Démarrage local](#démarrage-local)
- [Docker Compose](#docker-compose)
- [Déploiement, staging et production](#déploiement-staging-et-production)
- [Monitoring et drift](#monitoring-et-drift)
- [Image Docker d'entraînement (CPU)](#image-docker-dentraînement-cpu)
- [Tests et qualité](#tests-et-qualité)
- [Intégration continue](#intégration-continue)
- [Sécurité et confidentialité](#sécurité-et-confidentialité)
- [Limites connues](#limites-connues)
- [Licence](#licence)

---

## Fonctionnalités

**Modèle et MLOps**
- Pipeline de préparation des données : audit, détection de fuites et de quasi-doublons entre splits.
- Quatre configurations entraînées et comparées (U-Net et DeepLabV3+, pertes WCE / Dice).
- Sélection sur la **validation**, puis évaluation finale unique sur le **test** avec intervalles de
  confiance bootstrap.
- Export **ONNX** vérifié (parité PyTorch / ONNX), quantification **INT8** évaluée, benchmark de latence.
- Versionnement des données et des modèles avec **DVC**, suivi des expériences et registre avec **MLflow**.
- Pipeline **DVC** en quatre stages (`dvc.yaml`) : préparation, entraînement, évaluation, export ONNX.
- Orchestration **Prefect** : ingestion, contrôle du pipeline, drift, demandes de réentraînement.
- Surveillance **Prometheus / Grafana** avec alertes, détection de drift des données et des prédictions.
- Déploiement staging puis production depuis un registre Docker, avec retour arrière automatique.

**API (backend/)**
- `POST /predict` et `/predict/visualize` : segmentation, régions, statistiques par classe, image annotée.
- Inspections persistantes (SQLite ou PostgreSQL) : historique, statuts, sévérité manuelle,
  déduplication par SHA-256, masques et images annotées rendus à partir des fichiers enregistrés.
- Authentification **Supabase** (JWT vérifiés par JWKS) et isolation stricte des données par utilisateur.
- Sévérité **suggérée** explicable (règle documentée), distincte de la sévérité validée manuellement.
- Équipes d'intervention et affectations avec historique (schéma de base v4).
- Position GPS lue dans l'EXIF uniquement sur demande ; les copies stockées sont débarrassées du bloc GPS.

**Application web (frontend/)**
- Analyse d'images en temps réel (régions, masque, image annotée, comparaison).
- Tableau de bord, historique, revue des inspections, analytique, carte des positions réelles.
- Profil Supabase, gestion des équipes, vérification de cohérence de l'authentification.

---

## Architecture

```
            Navigateur
                │
                ▼
┌──────────────────────────────┐   jeton Supabase    ┌──────────────────────────────┐
│  Frontend Next.js 16         │ ─────────────────▶ │  API FastAPI                 │
│  (React 19, SWR, Leaflet)    │ ◀───────────────── │  ONNX Runtime CPU (R1 FP32)  │
└──────────────┬───────────────┘   JSON / PNG        └──────────────┬───────────────┘
               │ Auth (session)                                     │ SQLAlchemy
               ▼                                                    ▼
        Supabase Auth                                SQLite / PostgreSQL + stockage fichiers
```

Le pipeline d'entraînement (`src/`, PyTorch) est indépendant du service : l'API ne charge que le
modèle ONNX exporté, sans PyTorch.

Schéma complet (données, modèle, orchestration, CI/CD, surveillance) et choix techniques :
[`docs/00_architecture.md`](docs/00_architecture.md). Toute la documentation : [`docs/`](docs/README.md).

---

## Structure du dépôt

```
.
├── dvc.yaml, dvc.lock      Pipeline DVC : stages et empreintes enregistrées
├── params.yaml             Paramètres du pipeline (modèle R1)
├── src/                    Pipeline ML : données, modèles, entraînement, évaluation, export ONNX
│   ├── pipeline/           Adaptateurs appelés par dvc.yaml
│   ├── flows/              Flows Prefect : ingestion, pipeline, drift, demandes de réentraînement
│   └── monitoring/         Détection de drift et données de référence
├── tests/                  Tests du pipeline ML (données synthétiques)
├── configs/                Configurations des expériences (R1–R4) et de l'évaluation finale
├── notebooks/              Exploration des données, entraînement sur Google Colab
├── models/                 Métadonnées ONNX ; poids versionnés par DVC (*.dvc)
├── reports/                Audits, évaluation finale, export, quantification, benchmark, pipeline DVC
├── backend/                API FastAPI (app/), tests, Dockerfile — voir backend/README.md
├── frontend/
│   └── smartmunicipality-ai-redesign/   Application Next.js, tests Vitest, Dockerfile
├── docker-compose.yml      Lancement de l'API et du frontend
├── docker-compose.monitoring.yml   Ajoute Prometheus, Pushgateway et Grafana
├── docker-compose.deploy.yml  Staging / production : images lues dans un registre
├── deploy/                 Déploiement et retour arrière (deploy.py), exemples de configuration
├── monitoring/             Configuration Prometheus et Grafana, référence du drift
├── docker-compose.train.yml   Environnement d'entraînement, séparé de l'application
├── docker/train/           Dockerfile d'entraînement et dépendances Linux verrouillées
├── .github/workflows/      Intégration continue (ci-tests.yml) et déploiement (cd.yml)
├── docs/                   Documentation technique et OpenAPI (openapi.json)
├── data.dvc                Référence DVC du jeu de données (non versionné dans Git)
└── .env.example            Variables de Docker Compose (valeurs publiques uniquement)
```

---

## Résultats du modèle

Modèle retenu : **R1 — U-Net / ResNet-34, perte WCE + Dice**, choisi sur la validation
(mIoU des classes d'intérêt : 0,5412). Évaluation finale sur le test (504 images, périmètre `all`) :

| Modèle | mIoU (fissure, nid) | Dice | IoU fissure | IoU nid-de-poule |
|---|---|---|---|---|
| **R1 U-Net/R34 WCE+Dice** | **0,5323** [0,5140 ; 0,5512] | 0,6943 | 0,5044 | 0,5602 |
| R2 DeepLabV3+/R50 WCE+Dice | 0,5396 [0,5200 ; 0,5605] | 0,6982 | 0,4682 | 0,6110 |
| R3 U-Net/R34 WCE | 0,5060 [0,4917 ; 0,5212] | 0,6699 | 0,4467 | 0,5653 |
| R4 U-Net/R34 Dice | 0,5106 [0,4813 ; 0,5424] | 0,6760 | 0,5152 | 0,5060 |

Intervalles de confiance à 95 % par bootstrap apparié (B = 10 000). Le test n'a servi qu'une fois
et n'a pas modifié le choix du modèle. Détails : [`reports/final_test/report.md`](reports/final_test/report.md).

Quantification INT8 (ONNX Runtime, QDQ statique) : mIoU 0,5355 → 0,5322 (−0,0033) ; le service
utilise le modèle **FP32**. Détails : [`reports/quantization_r1/`](reports/quantization_r1/) et
[`reports/onnx_r1_benchmark_ac/`](reports/onnx_r1_benchmark_ac/).

---

## Prérequis

| Outil | Version |
|---|---|
| Python | 3.13 |
| Node.js | 22 (≥ 20.9) |
| DVC | pour récupérer données et modèles |
| Docker Desktop / Docker Engine | avec Compose v2 (optionnel) |
| Projet Supabase | URL et clé *publishable* (authentification) |

---

## Données et modèles (DVC)

Les données (`data/`), les checkpoints PyTorch et les modèles ONNX sont versionnés par **DVC** ; Git
ne contient que leurs références (`data.dvc`, `models/**/*.dvc`).

Deux remotes sont déclarés dans `.dvc/config` : `storage` (données) et `models` (checkpoints et ONNX).
Ce sont des dossiers Google Drive **privés** : il faut d'abord en demander l'accès en lecture. Les
chemins de `.dvc/config` sont ceux de Google Colab ; sur une autre machine, chacun indique les siens
dans `.dvc/config.local`, ignoré par Git.

**1. Installer l'environnement** (Windows, Python 3.13)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

L'index supplémentaire est nécessaire : `torch==2.15.0+cpu` n'est pas publié sur PyPI. Le fichier
`requirements.lock.txt` est propre à Windows (il contient `pywin32`).

**2. Indiquer l'emplacement des remotes sur cette machine** (une seule fois)

```powershell
dvc remote modify --local storage url "<chemin>/smartmunicipality-dvc"
dvc remote modify --local models url "<chemin>/dvc-models"
dvc remote list
```

**3. Récupérer les modèles, puis les données**

```powershell
# Modèle servi par l'API (98 Mo) : suffisant pour lancer l'application
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc

# Autres modèles : 4 checkpoints PyTorch (401 Mo) et ONNX INT8 (25 Mo)
dvc pull models/checkpoints.dvc models/onnx/R1_unet_resnet34_int8.onnx.dvc

# Données (3,9 Go, plus autant dans le cache DVC)
dvc pull data.dvc

# Contrôle de ces fichiers : « Data and pipelines are up to date. »
dvc status data.dvc models/checkpoints.dvc models/onnx/R1_unet_resnet34_shapefix.onnx.dvc models/onnx/R1_unet_resnet34_int8.onnx.dvc
```

Les sorties du pipeline DVC se récupèrent à part (voir [Pipeline DVC](#pipeline-dvc)). Sans elles,
`dvc status` sans argument signale `prepare`, `train` et `export_onnx` comme `deleted`.

> ⚠️ Ne pas mélanger données et modèles dans un même `dvc pull` : avec DVC 3.67.1, une telle commande
> a récupéré une partie des fichiers seulement, sans signaler d'erreur. Éviter aussi `dvc pull` sans
> argument, qui réunit les deux remotes. Toujours finir par `dvc status`.

Les modèles sont **déjà entraînés** : aucun entraînement n'est nécessaire pour utiliser le projet. Sans
le modèle ONNX, l'API démarre en mode dégradé (`/health` : `model_loaded: false`, `/predict` : 503).

**Jeu de données** : Pothole Mix v2 (A. Ranieri, E. Moscoso Thompson, S. Biasotti — CNR),
DOI [10.17632/kfth5g2xk3.2](https://data.mendeley.com/datasets/kfth5g2xk3/2). Licence non
commerciale avec attribution ; certains sous-ensembles sont réservés à un usage académique. Aucune
image du jeu de données n'est publiée dans ce dépôt.

---

## Pipeline DVC

`dvc.yaml` décrit quatre stages, paramétrés par `params.yaml` ; `dvc.lock` enregistre l'empreinte de
leurs entrées et de leurs sorties.

| Stage | Sortie | État |
|---|---|---|
| `prepare` | `artifacts/processed/` (masques, manifeste, statistiques) | gelé : données déjà préparées |
| `train` | `models/pipeline/best.pt` (checkpoint R1) | gelé : modèle déjà entraîné, **importé** |
| `evaluate` | `reports/pipeline/metrics.json` | actif : 496 images de **validation** |
| `export_onnx` | `models/pipeline/model.onnx`, `reports/pipeline/parity.json` | actif |

```powershell
dvc dag                        # graphe des stages
dvc status                     # écarts avec dvc.lock
dvc repro --dry                # ce qui serait exécuté, sans rien lancer
dvc repro                      # n'exécute que les stages actifs dont une entrée a changé
```

Un stage gelé (`frozen: true`) n'est jamais exécuté par `dvc repro`, même avec `--force` :
**aucun entraînement ne peut démarrer par accident**.

Résultats enregistrés : mIoU de validation **0,5412** (identique à celui du checkpoint) ; export ONNX
conforme, sans aucun pixel différent de PyTorch sur 12 images de validation. Le fichier obtenu est
identique, octet par octet, au modèle FP32 servi par l'API.

Sur une autre machine, les sorties du pipeline se récupèrent après les données et les modèles :

```powershell
dvc pull prepare               # remote storage : 4 342 petits fichiers, environ 40 minutes
dvc pull train export_onnx     # remote models
dvc status
```

Les sorties sont sur les remotes (`dvc push` effectué) et leur récupération a été **testée avec succès**
dans un nouveau clone du commit `795e244`, avec un cache DVC vide : tous les fichiers récupérés sont
identiques aux originaux.

> ⚠️ **Limites de ce test** : il a été fait sur le même PC. Restent à valider une autre machine, un autre
> compte Google Drive, le téléchargement de `best.pt` et `model.onnx` depuis Internet (probablement déjà
> en local ici) et la récupération des données originales (3,9 Go). Détails :
> [`docs/05_dvc_et_mlflow.md`](docs/05_dvc_et_mlflow.md#test-de-récupération-dans-un-clone).

Détails : [`docs/01_pipeline_ml_bout_en_bout.md`](docs/01_pipeline_ml_bout_en_bout.md) et
[`docs/05_dvc_et_mlflow.md`](docs/05_dvc_et_mlflow.md).

---

## Orchestration (Prefect)

Quatre flows (`src/flows/`) planifient les scripts existants, sans les réécrire :

| Flow | Planification (UTC) | Rôle |
|---|---|---|
| `ingestion` | chaque jour, 2 h | Contrôle les nouveaux lots (sources, paires image / masque, palette, dimensions, doublons exacts avec les trois splits), puis accepte ou refuse chaque lot. Un lot accepté déclenche aussitôt `retraining` |
| `drift` | chaque jour, 5 h | Compare les dernières prédictions de l'API à la référence, publie le résultat et alerte. Un drift déclenche aussitôt `retraining` |
| `pipeline` | lundi, 3 h | Vérifie que `train` et `prepare` sont gelés et que le checkpoint est intact ; relance `evaluate` et `export_onnx` **seulement** si DVC les signale comme périmés |
| `retraining` | le 1er du mois, 4 h | Si de nouveaux lots sont acceptés, écrit une **demande** de réentraînement et attend une décision |

**Installation et lancement** (PowerShell, environnement virtuel activé) :

```powershell
pip install -r requirements-orchestration.txt -c requirements.lock.txt

# Terminal 1 : serveur et interface, http://127.0.0.1:4200
$env:DO_NOT_TRACK = "1"; $env:PREFECT_SERVER_ANALYTICS_ENABLED = "false"
prefect server start

# Terminal 2 : planification des quatre flows (à laisser ouvert)
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
python -m src.flows.serve
```

Chaque flow peut aussi être lancé seul, sans serveur : `python -m src.flows.ingestion`,
`python -m src.flows.pipeline --check-only` (ne relance rien), `python -m src.flows.retraining`,
`python -m src.flows.drift` (conteneur de l'API démarré).

**Déposer un lot** : copier les fichiers dans `orchestration/incoming/<lot>/<source>/images` et `masks`
(même format que le jeu d'origine), puis créer un fichier vide `READY` dans `<lot>/`. Toutes les sorties
des flows vont dans `orchestration/`, ignoré par Git. Seule exception : un stage DVC périmé met à jour
ses propres sorties (`models/pipeline/model.onnx`, `reports/pipeline/`, `dvc.lock`). `data/` n'est jamais
modifié.

**Réentraînement : jamais automatique.** Un entraînement exige à la fois `ALLOW_TRAINING=1` et
l'identifiant exact de la demande, saisi par une personne (`python -m src.flows.retraining --approve <id>`),
ainsi qu'un GPU. La planification ne transmet jamais d'identifiant : elle ne peut pas entraîner, même avec
`ALLOW_TRAINING=1`. Le modèle candidat serait isolé dans `orchestration/candidates/<id>/`, avec sa propre
base MLflow, sans toucher à R1–R4 et sans promotion automatique.

**Erreurs** : nouvelles tentatives pour les accès aux fichiers et le verrou DVC, délai maximal avec arrêt
des sous-processus, aucun autre stage lancé après un échec, un lot en erreur n'empêche pas les autres
d'être contrôlés. Chaque échec est visible dans l'interface et enregistré dans `orchestration/failures/`.

![Exécutions dans l'interface Prefect](docs/images/prefect_runs.png)

**Limites** : la planification ne tourne que si les deux terminaux restent ouverts. Les quasi-doublons
(image recadrée ou recompressée) ne sont pas détectés à l'ingestion. Le réentraînement réel n'a pas été
exécuté : son parcours est testé avec des doublures sans apprentissage.

Procédure complète de mise à jour du modèle : [`docs/08_reentrainement.md`](docs/08_reentrainement.md).

---

## Démarrage local

### API

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows ; Linux/macOS : source .venv/bin/activate
pip install -r backend/requirements-dev.txt

# Variables minimales (voir backend/README.md pour la liste complète)
#   AUTH_MODE=supabase  SUPABASE_URL=https://<ref>.supabase.co
#   DATABASE_URL=sqlite:///<chemin>/smartmunicipality.db  STORAGE_DIR=<dossier>
uvicorn backend.app.main:app --port 8000
```

Documentation interactive (Swagger) : <http://localhost:8000/docs>. Le même contrat est versionné dans
[`docs/openapi.json`](docs/openapi.json) ; un test vérifie qu'il correspond au code.

### Frontend

```bash
cd frontend/smartmunicipality-ai-redesign
cp .env.example .env.local        # puis renseigner l'URL de l'API et les valeurs Supabase publiques
npm ci
npm run dev
```

Application : <http://localhost:3000>.

---

## Docker Compose

```bash
cp .env.example .env              # renseigner SUPABASE_URL et SUPABASE_PUBLISHABLE_KEY
docker compose up --build
```

- Interface : <http://localhost:3000> — API (poste local uniquement) : <http://127.0.0.1:8000/docs>.
- Le navigateur n'appelle que le frontend : les requêtes `/api/backend/...` sont relayées par le
  serveur Next.js vers `http://backend:8000` sur le réseau Docker interne. Aucune URL d'API n'est
  incorporée au build et le CORS n'intervient pas pour l'application.
- Configuration de production : authentification obligatoire, `/predict` protégé, conteneurs en
  lecture seule, utilisateurs non root.
- Données (base SQLite et fichiers) : par défaut, volume `sm_data` avec une base neuve propre à
  Docker (`docker compose down -v` la supprime). Pour utiliser un dossier existant, définir
  `SM_DATA_DIR` dans `.env` — jamais pendant qu'une autre API locale utilise la même base.
- Si les ports 3000 / 8000 sont occupés, modifier `FRONTEND_PORT`, `BACKEND_PORT` et
  `PUBLIC_FRONTEND_ORIGIN` dans `.env` (voir `.env.example`) ; aucune reconstruction n'est nécessaire.

**Prérequis** : le fichier `models/onnx/R1_unet_resnet34_shapefix.onnx` (`dvc pull`) est copié dans
l'image backend au build ; sans lui, le build échoue. Le frontend télécharge les polices Google au
build (accès réseau requis).

**Healthchecks** : le backend n'est `healthy` que si le modèle ONNX est chargé (empreinte SHA-256
vérifiée) ; le frontend ne démarre qu'une fois le backend `healthy`, puis répond sur `/`.

**Déploiement manuel et vérification**

```bash
docker compose build                          # images smartmunicipality-{backend,frontend}:compose
docker compose up -d
docker compose ps                             # backend et frontend « healthy »
curl http://127.0.0.1:8000/health             # API : model_loaded=true, environment=production
curl http://localhost:3000/api/backend/health # même réponse, via le relais du frontend
docker compose logs --tail 50 backend
docker compose stop                           # arrêt sans suppression (les données restent)
```

Pour une pile de test isolée à côté d'une installation existante, utiliser un autre nom de projet et
d'autres ports, par exemple `FRONTEND_PORT=3100 BACKEND_PORT=8100 docker compose -p smartmunicipality-test up -d`.

---

## Déploiement, staging et production

```bash
python deploy/deploy.py staging deploy --tag <version>
python deploy/deploy.py production deploy --tag <version>   # refusé si cette version n'est pas saine en staging
python deploy/deploy.py production rollback                 # version saine précédente
```

Les deux environnements sont des piles Docker séparées, alimentées par un registre (GHCR ou local). Une version
qui ne passe pas les contrôles est remplacée automatiquement par la précédente. Guide pas à pas :
[`docs/06_deploiement.md`](docs/06_deploiement.md).

---

## Monitoring et drift

```bash
# .env : choisir GRAFANA_ADMIN_PASSWORD (obligatoire)
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build -d
```

Grafana : <http://127.0.0.1:3001> ; Prometheus : <http://127.0.0.1:9090/alerts>. Huit alertes couvrent l'API, le
modèle, la latence et le drift. **La surveillance est active sur la pile staging locale, pas sur l'application du
port 3000** ([état réel](docs/07_monitoring.md#état-réel-14122026)). Mesures, seuils, essais et limites : [`docs/07_monitoring.md`](docs/07_monitoring.md).

---

## Image Docker d'entraînement (CPU)

`docker/train/Dockerfile` fournit l'environnement d'entraînement sous Linux x86_64 : Python 3.13,
PyTorch 2.15.0 (CPU) et les versions de `requirements.lock.txt` adaptées à Linux
(`docker/train/requirements.linux.lock.txt`). Les modèles étant déjà entraînés, cette image n'est pas
nécessaire pour utiliser l'application.

```bash
# Construction, depuis la racine du dépôt : environ 740 Mo compressés, 3,3 Go sur le disque
docker build -f docker/train/Dockerfile --build-arg GIT_COMMIT=$(git rev-parse --short HEAD) -t smartmunicipality-train:cpu .

# Contrôles, sans entraînement
docker run --rm --network none smartmunicipality-train:cpu             # affiche les versions installées
docker run --rm --network none smartmunicipality-train:cpu pip check   # dépendances cohérentes
docker run --rm --network none smartmunicipality-train:cpu python -m src.pipeline.train_stage   # refusé
```

- **Aucun entraînement par défaut** : la commande par défaut affiche seulement les versions, et le stage
  `train` refuse de démarrer sans `ALLOW_TRAINING=1`. ⚠️ Un appel direct à `python -m src.models.train`
  n'est pas soumis à cette protection.
- **Contenu** : le code (`src/`), les configurations et les fichiers DVC. Ni données, ni modèles, ni
  `.env`, ni historique Git. L'utilisateur du conteneur n'est pas root.
- **`docker-compose.train.yml`** monte `data/`, `artifacts/processed/` et `.git` en lecture seule
  (`dvc pull` requis) et écrit les sorties dans des volumes Docker séparés : les modèles et la base
  MLflow du projet ne sont jamais modifiés.

**Limites** : image construite et contrôlée en variante CPU seulement. Ni un entraînement dans le
conteneur, ni le service Compose, ni la variante GPU (`--build-arg TORCH_VARIANT=cu132`) n'ont été
testés.

---

## Tests et qualité

```bash
# Pipeline ML et API
python -m black --check src tests backend deploy .github/scripts
python -m flake8 src tests backend deploy .github/scripts
python -m pytest backend/tests -q
python -m pytest -q -rs                           # pipeline ML et flows (tests/) : sans entraînement
                                                  # (requirements-orchestration.txt requis)

# Frontend
cd frontend/smartmunicipality-ai-redesign
npm run lint && npm run typecheck && npm test && npm run build
```

Les tests utilisent des bases temporaires, des jetons signés pour l'occasion et des réponses
simulées : ils n'appellent ni Supabase ni une base réelle. Les tests sur le modèle réel sont ignorés
si le fichier ONNX est absent.

**Aucun entraînement dans les tests du pipeline ML**, ni en CI ni en local par défaut :

- l'orchestration de `train.py` et `run_all.py` (dossiers de run, checkpoints, reprise, MLflow, copies)
  est exécutée avec un modèle à poids aléatoires **figés**, une perte constante et un optimiseur qui ne
  modifie aucun poids ; les tests des pertes et des architectures calculent seulement un gradient ;
- un garde-fou (`tests/conftest.py`, vérifié par `tests/test_no_training.py`) fait échouer tout pas
  d'optimiseur réel et tout lancement d'entraînement dans un sous-processus ;
- le code de l'évaluation finale est testé sur des données synthétiques et des poids aléatoires,
  jamais sur le vrai jeu de test.

Deux tests n'ont de sens qu'avec un apprentissage réel (égalité des poids appris après une reprise,
surapprentissage d'un lot). Ils entraînent un petit modèle synthétique dans un dossier temporaire, sans
toucher à R1–R4 : ils sont ignorés par défaut, **toujours en CI**, et ne se lancent que volontairement
en local (PowerShell) :

```powershell
$env:ALLOW_TRAINING_TESTS = "1"; python -m pytest -q -m real_training; Remove-Item Env:ALLOW_TRAINING_TESTS
```

---

## Intégration continue

Le workflow [`.github/workflows/ci-tests.yml`](.github/workflows/ci-tests.yml) s'exécute sur chaque
push (toutes les branches), chaque pull request et à la demande (`workflow_dispatch`). Jeton en lecture seule,
aucune publication d'image et aucun déploiement.

| Job | Contrôles |
|---|---|
| `ml` | Black, Flake8, Pytest du pipeline et des flows Prefect sur données synthétiques (CPU), **sans aucun entraînement** : doublures sans apprentissage ; les 2 tests qui entraînent réellement un modèle synthétique sont toujours ignorés en CI |
| `backend` | Black, Flake8 (y compris `.github/scripts`), Pytest de l'API (bases temporaires) |
| `frontend` | `npm ci`, version de Next.js installée = déclarée, ESLint, TypeScript, Vitest, build Next.js |
| `docker` | Vérification des Dockerfiles, build des images de l'API et du frontend, Next.js de l'image = déclaré, utilisateur non root et healthcheck, test de fumée sur un réseau Docker éphémère (relais `/api/backend`, 401 sans jeton, 413 au-delà de la limite) ; build et contrôle de l'image d'entraînement CPU (versions, `pip check`, refus d'entraîner) |
| `compose` | `docker compose config`, invariants de l'architecture (`.github/scripts/check_compose.py`), refus d'une configuration sans Supabase ; configuration de la surveillance et tests des alertes (`promtool`) |
| `report` | Tableau récapitulatif ; échec si un job obligatoire échoue **ou est ignoré** ; tests ignorés signalés |

Chaque job de tests publie un résumé (réussis, échoués, ignorés et leur raison) dans l'onglet
*Summary* de l'exécution.

**Déploiement continu** : [`cd.yml`](.github/workflows/cd.yml) construit et publie les images, puis déploie en
staging et en production (après approbation). Il est **désactivé** tant que la variable `CD_ENABLED` ne vaut pas
`true`, et n'a pas encore été exécuté sur GitHub ; les mêmes étapes ont été essayées en local. Mise en service :
[`docs/06_deploiement.md`](docs/06_deploiement.md#automatisation-github-actions).

Résultats des jobs sur GitHub et en local :
[`docs/06_deploiement.md`](docs/06_deploiement.md#ci--résultats-du-14122026).

**Limites liées aux artefacts DVC** : le modèle ONNX et les données sont versionnés par DVC sur des
remotes privés, inaccessibles depuis GitHub Actions. En conséquence :

- les tests qui exigent le vrai modèle ou les données sont **ignorés** en CI (raison affichée :
  « modèle ONNX absent (dvc pull) ») et ne sont validés qu'en local ;
- le job `docker` construit l'image backend avec un fichier ONNX **factice**, que l'API refuse par
  contrôle d'empreinte : il valide le build, la configuration et le relais, **pas l'inférence**.

Pour valider l'inférence en CI, il faudrait un remote DVC distant (S3, Azure, Google Drive, SSH…)
dont les identifiants sont fournis par des *secrets* GitHub (jamais dans le YAML), puis
`dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc` avant les tests.

---

## Sécurité et confidentialité

- Aucun secret dans le dépôt : seuls des fichiers `.env.example` avec des valeurs publiques ou vides.
- Le frontend n'utilise que la clé Supabase *publishable* ; aucune clé *service role* n'est requise.
- En production (`APP_ENV=production`), l'API refuse de démarrer si l'authentification n'est pas
  configurée, si l'inférence est publique ou si CORS autorise `*`.
- Journaux JSON de l'API sans image, nom de fichier, position, identité, adresse IP ni jeton ; métriques
  Prometheus désactivées par défaut et servies sur un port interne séparé (`METRICS_PORT`), jamais par
  l'API. Détails : [`backend/README.md`](backend/README.md#journaux-et-métriques-appmonitoringpy).
- Les positions GPS ne sont jamais estimées : elles proviennent uniquement de l'EXIF, sur demande.

---

## Limites connues

- La sévérité suggérée est une règle à seuils fixes, non calibrée sur des données terrain.
- Pas de validation croisée : les splits publiés avec le jeu de données sont fixes
  ([justification](docs/03_experiences_R1_R4.md#validation-croisée)).
- Le déploiement automatique et la publication sur GHCR n'ont pas été exécutés ; le staging est local.
- Les alertes s'affichent dans Prometheus et Grafana, sans envoi d'e-mail ni de message.
- Le drift n'a été essayé que sur des images de validation, pas sur de vraies photos de production.
- La détection de déchets n'est pas disponible (aucun modèle servi).
- Les illustrations de l'interface (`public/images`) ne sont pas incluses : l'interface affiche un
  fond neutre à leur place.
- Les remotes DVC sont privés : les données et modèles ne sont pas téléchargeables publiquement.

---

## Licence

Copyright © 2026 AW_Hind. **Tous droits réservés** — voir [LICENSE](LICENSE).

Le jeu de données Pothole Mix et les dépendances tierces restent soumis à leurs licences respectives.
