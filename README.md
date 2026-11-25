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
- [Démarrage local](#démarrage-local)
- [Docker Compose](#docker-compose)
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

---

## Structure du dépôt

```
.
├── src/                    Pipeline ML : données, modèles, entraînement, évaluation, export ONNX
├── tests/                  Tests du pipeline ML (données synthétiques)
├── configs/                Configurations des expériences (R1–R4) et de l'évaluation finale
├── notebooks/              Entraînement sur Google Colab
├── models/                 Métadonnées ONNX ; poids versionnés par DVC (*.dvc)
├── reports/                Audits, évaluation finale, export, quantification, benchmark
├── backend/                API FastAPI (app/), tests, Dockerfile — voir backend/README.md
├── frontend/
│   └── smartmunicipality-ai-redesign/   Application Next.js, tests Vitest, Dockerfile
├── docker-compose.yml      Lancement de l'API et du frontend
├── .github/workflows/      Intégration continue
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

```bash
pip install dvc
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc   # modèle servi par l'API
```

> Les remotes DVC du projet sont des stockages privés. Les modèles référencent le remote `models`,
> à déclarer localement avant `dvc pull` (`dvc remote add --local models <emplacement>`), ce qui
> suppose d'avoir accès au stockage. Sans le modèle, l'API démarre en mode dégradé (`/health` :
> `model_loaded: false`, `/predict` : 503).

**Jeu de données** : Pothole Mix v2 (A. Ranieri, E. Moscoso Thompson, S. Biasotti — CNR),
DOI [10.17632/kfth5g2xk3.2](https://data.mendeley.com/datasets/kfth5g2xk3/2). Licence non
commerciale avec attribution ; certains sous-ensembles sont réservés à un usage académique. Aucune
image du jeu de données n'est publiée dans ce dépôt.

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

Documentation interactive : <http://localhost:8000/docs>.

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

- Interface : <http://localhost:3000> — API : <http://localhost:8000/docs>.
- Configuration de production : authentification obligatoire, `/predict` protégé, conteneurs en
  lecture seule, utilisateurs non root.
- Les données sont conservées dans le volume `sm_data` (base SQLite neuve) ; `docker compose down -v`
  les supprime.
- Si les ports 8000 / 3000 sont occupés, modifier `BACKEND_PORT`, `FRONTEND_PORT` et les URL
  correspondantes dans `.env` (voir `.env.example`).

---

## Tests et qualité

```bash
# Pipeline ML et API
python -m black --check src tests backend
python -m flake8 src tests backend
python -m pytest backend/tests -q

# Frontend
cd frontend/smartmunicipality-ai-redesign
npm run lint && npm run typecheck && npm test && npm run build
```

Les tests utilisent des bases temporaires, des jetons signés pour l'occasion et des réponses
simulées : ils n'appellent ni Supabase ni une base réelle. Les tests sur le modèle réel sont ignorés
si le fichier ONNX est absent.

---

## Intégration continue

Le workflow [`.github/workflows/ci-tests.yml`](.github/workflows/ci-tests.yml) exécute :

| Job | Contrôles |
|---|---|
| `ml` | Black, Flake8, Pytest du pipeline (données synthétiques, CPU) |
| `backend` | Black, Flake8, Pytest de l'API |
| `frontend` | ESLint, TypeScript, Vitest, build Next.js |
| `compose` | Validation de `docker-compose.yml` |

Le modèle ONNX n'étant pas dans Git, les tests qui en dépendent sont ignorés en CI et les images
Docker ne sont pas construites par la CI.

---

## Sécurité et confidentialité

- Aucun secret dans le dépôt : seuls des fichiers `.env.example` avec des valeurs publiques ou vides.
- Le frontend n'utilise que la clé Supabase *publishable* ; aucune clé *service role* n'est requise.
- En production (`APP_ENV=production`), l'API refuse de démarrer si l'authentification n'est pas
  configurée, si l'inférence est publique ou si CORS autorise `*`.
- Les positions GPS ne sont jamais estimées : elles proviennent uniquement de l'EXIF, sur demande.

---

## Limites connues

- La sévérité suggérée est une règle à seuils fixes, non calibrée sur des données terrain.
- La détection de déchets n'est pas disponible (aucun modèle servi).
- Les illustrations de l'interface (`public/images`) ne sont pas incluses : l'interface affiche un
  fond neutre à leur place.
- Les remotes DVC sont privés : les données et modèles ne sont pas téléchargeables publiquement.

---

## Licence

Copyright © 2026 AW_Hind. **Tous droits réservés** — voir [LICENSE](LICENSE).

Le jeu de données Pothole Mix et les dépendances tierces restent soumis à leurs licences respectives.
