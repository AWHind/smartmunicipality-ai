# Plan global d'organisation du projet SmartMunicipality-AI

- **Date** : 2026-11-24 · **HEAD** : `df25074` (`main`) · **Base** : `reports/project_structure_audit/global_structure_audit.md`
  (audit global), `reports/project_conformity_audit/conformity_audit.md`, guide du professeur **[G]**,
  plan de groupe **[PG]**, cahier des charges **[CDC]**, guide de mi-parcours **[MP]**.
- **Nature** : **plan uniquement**. Aucun fichier existant modifié, déplacé, renommé ou supprimé ; aucun
  notebook exécuté ; aucun entraînement ni évaluation ; aucun accès au test ; H: et G: non touchés ;
  aucun commit ni push. Seul ce document a été créé.

Légende des actions : **CONSERVER** (inchangé) · **DOCUMENTER** (inchangé, expliqué dans la doc) ·
**CRÉER** · **DÉPLACER** · **RENOMMER** · **SUPPRIMER** (aucune proposée) · **EXCLURE DE GIT**.

---

## 1. État actuel de la structure (résumé vérifié)

| Zone | Contenu actuel | Statut Git / DVC |
|---|---|---|
| `data/` | `training|validation|testing/<6 sources>/{images,masks}` + `processed/{manifest.csv, class_stats.json, masks/}` + `readme.txt`, `SOURCE.md` | DVC (`data.dvc`, `efebef2d….dir`), ignoré par Git |
| `configs/` | `dataset.yaml`, `r1..r4_*.yaml` (suivis), `final_test.yaml` (non suivi) | Git |
| `src/data/` | `audit.py`, `prepare.py`, `leakage.py`, `dataset.py` | Git |
| `src/models/` | `architecture.py`, `train.py`, `metrics.py`, `evaluate.py`, `compare.py`, `run_all.py` (suivis) ; `test.py`, `export_onnx.py`, `onnx_fix_output_shape.py`, `benchmark.py`, `quantize_onnx.py`, `compare_quantized.py` (non suivis) | Git (partiel) |
| `src/utils/` | `config.py`, `visualize.py` | Git |
| `tests/` | 7 fichiers suivis + `test_final_test.py` (non suivi) | Git (partiel) |
| `notebooks/` | `colab_train.ipynb` (31 cellules, aucune sortie) | Git |
| `models/` | `checkpoints/<run>/best.pt` ×4, `onnx/` (FP32 corrigé, INT8, 2 intermédiaires, 3 métadonnées), `staging/` et `production/` vides | DVC (`checkpoints.dvc`, `onnx/*.dvc`, remote G:) ; métadonnée portable dans Git |
| `reports/` | audits données (suivis) ; `final_test/`, `onnx_r1/`, `onnx_r1_shapefix/`, `onnx_r1_benchmark_ac/`, `quantization_r1/`, `dvc_audit/`, `project_*_audit/`, `final_test_ledger.csv` (non suivis) ; `figures/` (ignoré) | Git (partiel) |
| `mlflow/`, `mlruns/` | store MLflow local (registre v1 `candidate`) | ignorés |
| `backend/` | `app/__init__.py` vide, `tests/` vide | Git (1 fichier) |
| `frontend/` | `smartmunicipality-ai-redesign/` (Next.js, **dépôt Git imbriqué**) | non suivi |
| `report/`, `logs/` | vides | — |
| racine | `.github/workflows/ci-tests.yml`, `.gitignore`, `.dvcignore`, `.flake8`, `pytest.ini`, `requirements*.txt`, `data.dvc`, `GUIDE_IMPLEMENTATION_VS_CODE.md` | Git |
| absents | `README.md`, `docker-compose.yml`, Dockerfiles, `.env.example`, `docker-build.yml`, `rapport_technique.pdf`, `docs/` | — |

---

## 2. Problèmes d'organisation identifiés

| # | Problème | Effet pour le professeur | Traitement proposé |
|---|---|---|---|
| P1 | Code et résultats des étapes récentes non commités | L'historique ne montre pas comment les résultats ont été produits | Commits thématiques (étape 2) |
| P2 | Aucun README ni point d'entrée | Impossible de comprendre le projet sans guide | `README.md` + `docs/` (étape 1) |
| P3 | Pipeline réparti entre scripts, notebook, rapports, sans vue d'ensemble | Difficile de suivre l'ordre des étapes | `docs/pipeline.md` + diagramme dans le README |
| P4 | Une seule notebook (orchestration Colab), aucune notebook de compréhension | Le parcours scientifique n'est pas lisible « en notebooks » | 5 notebooks de lecture des résultats existants (étape 3) |
| P5 | Scripts « historiques » remplacés (`evaluate.py --split test`, `compare.py`, `run_all --evaluate`, cellule 14 de la notebook) | Confusion : deux façons d'évaluer le test, risque de réévaluation | Documentation explicite + garde-fou (décision) |
| P6 | Rapports nombreux, sans index | On ne sait pas quel rapport lire | `reports/README.md` (index) |
| P7 | Frontend dans un dépôt Git imbriqué, double lockfile, dépendances en ligne | Non livrable tel quel ; démo hors ligne incertaine | Intégration à plat (décision) |
| P8 | Backend, Docker, CI exécutée, Registry Production absents | Exigences [G] § 5 non couvertes | Étapes 4-8 |
| P9 | Remote DVC `models` seulement local | `dvc pull` des modèles impossible ailleurs | Décision + documentation |
| P10 | Figure de rapport contenant des images du dataset non exclue de Git | Licence non commerciale | Règle `.gitignore` (décision) |
| P11 | Guide interne de 288 Ko à la racine | Encombre la racine | `docs/` (optionnel) |

---

## 3. Structure cible complète

```
smartmunicipality-ai/
├── README.md                              CRÉER   point d'entrée (présentation, pipeline, démarrage, résultats)
├── rapport_technique.pdf                  CRÉER   livrable [G] (compilé depuis report/)
├── docker-compose.yml                     CRÉER   backend + frontend (+ mlflow ui optionnel)
├── .env.example                           CRÉER   variables sans secret
├── .gitignore  .dvcignore  .flake8  pytest.ini          CONSERVER (.gitignore : 1 règle à ajouter, décision)
├── requirements.txt  requirements.lock.txt              CONSERVER (entraînement / analyse)
├── data.dvc                               CONSERVER
├── .github/workflows/
│   ├── ci-tests.yml                       CONSERVER puis ÉTENDRE (backend, eslint)
│   └── docker-build.yml                   CRÉER
├── .dvc/config                            CONSERVER (décision : déclarer le remote `models`)
├── data/                                  CONSERVER (DVC, structure d'origine)
├── configs/
│   ├── dataset.yaml                       CONSERVER
│   ├── r1_unet_wce_dice.yaml … r4_unet_dice.yaml        CONSERVER
│   └── final_test.yaml                    CONSERVER (à commiter)
├── src/
│   ├── data/      audit.py  prepare.py  leakage.py  dataset.py                CONSERVER
│   ├── models/    architecture.py  train.py  metrics.py  run_all.py           CONSERVER
│   │              evaluate.py  compare.py                                     CONSERVER + DOCUMENTER (historiques)
│   │              test.py                                                     CONSERVER (évaluation finale ; ne pas renommer)
│   │              export_onnx.py  onnx_fix_output_shape.py  benchmark.py      CONSERVER (à commiter)
│   │              quantize_onnx.py  compare_quantized.py                      CONSERVER (à commiter)
│   └── utils/     config.py  visualize.py                                     CONSERVER
├── notebooks/
│   ├── README.md                          CRÉER   ordre de lecture, règles (ne pas réexécuter l'entraînement/test)
│   ├── 00_colab_training_orchestration    = colab_train.ipynb  CONSERVER (nom actuel ; voir § 5)
│   ├── 01_data_overview.ipynb             CRÉER   (lecture seule des audits)
│   ├── 02_preprocessing_and_masks.ipynb   CRÉER   (train/val uniquement)
│   ├── 03_training_experiments.ipynb      CRÉER   (lecture MLflow / historiques)
│   ├── 04_results_and_model_selection.ipynb CRÉER (lecture reports/final_test, aucun recalcul)
│   └── 05_onnx_and_quantization.ipynb     CRÉER   (lecture reports/onnx_*, quantization_r1)
├── models/
│   ├── checkpoints.dvc  checkpoints/      CONSERVER
│   ├── onnx/*.dvc  onnx/                  CONSERVER (intermédiaires d'audit hors Git)
│   ├── staging/                           CONSERVER (vide ; usage via MLflow alias)
│   └── production/                        CRÉER (contenu) modèle servi + metadata.json (DVC)
├── reports/
│   ├── README.md                          CRÉER   index des rapports
│   └── (tous les rapports existants)      CONSERVER
├── mlflow/  mlruns/                       CONSERVER (locaux, ignorés ; documentés)
├── backend/
│   ├── Dockerfile                         CRÉER   multi-stage (python slim, sans torch)
│   ├── requirements.txt  requirements-dev.txt  CRÉER
│   ├── app/
│   │   ├── __init__.py                    CONSERVER
│   │   ├── main.py                        CRÉER   FastAPI, routes, CORS, gestion d'erreurs
│   │   ├── schemas.py                     CRÉER   Pydantic strict (Health, Metadata, Prediction, Error)
│   │   ├── inference.py                   CRÉER   chargement ONNX, prétraitement identique, post-traitement
│   │   └── config.py                      CRÉER   chemins modèle/métadonnées par variables d'environnement
│   └── tests/
│       ├── conftest.py  test_api.py  test_inference.py   CRÉER
├── frontend/                              DÉPLACER (sources de smartmunicipality-ai-redesign/, décision)
│   ├── Dockerfile  .dockerignore          CRÉER   multi-stage (node build → serveur)
│   ├── package.json  package-lock.json    (depuis le sous-dossier ; un seul lockfile)
│   ├── eslint.config.mjs                  CRÉER
│   └── app/  components/  lib/  hooks/  public/   (depuis le sous-dossier)
├── tests/                                 CONSERVER (tests du pipeline ML)
├── docs/
│   ├── pipeline.md                        CRÉER   pipeline détaillé + diagramme
│   ├── architecture.md                    CRÉER   architecture API / frontend / modèles
│   ├── reproducibility.md                 CRÉER   dvc pull, MLflow UI, environnements, ce qui n'est pas rejouable
│   ├── results_summary.md                 CRÉER   synthèse chiffrée (citée depuis les rapports, pas recalculée)
│   ├── decisions.md                       CRÉER   journal des décisions (choix libres, écarts au CDC, sélection R1, INT8…)
│   └── GUIDE_IMPLEMENTATION_VS_CODE.md    DÉPLACER (optionnel, décision)
└── report/
    ├── main.tex                           CRÉER   rapport LaTeX
    └── figures/                           CRÉER   figures sans images du dataset (ou autorisées)
```

`logs/` : **CONSERVER** (vide, ignoré) — utilisé plus tard par l'API si besoin.

---

## 4. Explication par dossier et fichier

### Données et traçabilité

| Élément | Rôle | Contenu | Existe | Action | Dépendances |
|---|---|---|---|---|---|
| `data/` | Dataset Pothole Mix v2 brut + préparé | splits d'origine, `processed/` | oui | CONSERVER | `data.dvc`, `manifest.csv` (chemins absolus relatifs au dépôt), MLflow `dvc_data_md5`, test final |
| `data.dvc` | Pointeur DVC des données | `efebef2d….dir`, 13 024 fichiers | oui | CONSERVER | tags `data-raw-v1`, `data-processed-v1` |
| `data/SOURCE.md`, `readme.txt` | Provenance, licences | DOI, licences | oui | CONSERVER + citer dans README | rapport |
| `.dvc/config` / `config.local` | Remotes | `storage` (Colab/H:), `models` (G:, local) | oui | CONSERVER ; décision sur `models` | modèles DVC |

### Audit et preprocessing

| Élément | Rôle | Existe | Action | Dépendances |
|---|---|---|---|---|
| `src/data/audit.py` | Inventaire, contrôle des masques, doublons, planches | oui | CONSERVER | `reports/data_audit.json`, `near_duplicates*` |
| `src/data/prepare.py` | Masques RGB → indices, `manifest.csv` | oui | CONSERVER | `configs/dataset.yaml`, `data/processed/` |
| `src/data/leakage.py` | Drapeaux de risque de fuite | oui | CONSERVER | `reports/*_risk_flags.csv`, `leakage_summary.json`, test final |
| `src/data/dataset.py` | Dataset PyTorch (resize, normalisation, augmentation train) | oui | CONSERVER | train, test final, export ONNX, futur backend (recette identique) |
| `configs/dataset.yaml` | Splits, sources, palette, classes, couleurs | oui | CONSERVER | tous les scripts |

### Entraînement et expériences

| Élément | Rôle | Existe | Action | Dépendances |
|---|---|---|---|---|
| `src/models/architecture.py` | U-Net / DeepLabV3+ (smp) | oui | CONSERVER | train, évaluation, export |
| `src/models/train.py` | Entraînement + MLflow + reprise | oui | CONSERVER | configs `r*`, MLflow, H: |
| `src/models/run_all.py` | Enchaînement R1-R4 sur Colab | oui | CONSERVER + DOCUMENTER (`--evaluate` historique) | notebook |
| `configs/r1..r4_*.yaml` | Hyperparamètres des 4 expériences | oui | CONSERVER | MLflow params |
| `src/models/metrics.py` | Confusion, mIoU, Dice, précision, rappel | oui | CONSERVER | train, test final, quantification |
| `notebooks/colab_train.ipynb` | Orchestration Colab | oui | CONSERVER + DOCUMENTER (cellule 14 obsolète) | train, run_all |

### Évaluation et résultats

| Élément | Rôle | Existe | Action | Dépendances |
|---|---|---|---|---|
| `src/models/test.py` | **Évaluation finale unique** (bootstrap, périmètres) | oui (non suivi) | CONSERVER, ne pas renommer, commiter | SHA dans MLflow, `reports/final_test/` |
| `configs/final_test.yaml` | Checkpoints + SHA, paramètres figés | oui (non suivi) | CONSERVER, commiter | `test.py` |
| `src/models/evaluate.py`, `compare.py` | Ancienne voie d'évaluation (+ export/registre) | oui | CONSERVER + DOCUMENTER « remplacé par test.py pour le test » | `run_all.py`, notebook cellule 14 |
| `reports/final_test/`, `final_test_ledger.csv` | Résultats officiels | oui (non suivis) | CONSERVER, commiter (figure licence : décision) | MLflow `final_test.*` |

### Modèles, ONNX, quantification, Registry

| Élément | Rôle | Existe | Action | Dépendances |
|---|---|---|---|---|
| `models/checkpoints/` + `.dvc` | Poids R1-R4 | oui | CONSERVER | test final, export |
| `models/onnx/R1_unet_resnet34_shapefix.onnx` (+ `.dvc`) | Référence FP32 | oui | CONSERVER | backend, registre |
| `models/onnx/R1_unet_resnet34_int8.onnx` (+ `.dvc`) | Variante INT8 | oui | CONSERVER | backend (option) |
| `models/onnx/R1_unet_resnet34.onnx`, `…_fp32_qpreproc.onnx` | Intermédiaires d'audit | oui | CONSERVER hors Git | SHA256SUMS des rapports |
| `models/onnx/*metadata*.json` | Contrat E/S et provenance | oui | portable : CONSERVER (Git) ; 2 autres : hors Git | `/model/metadata` |
| `src/models/export_onnx.py`, `onnx_fix_output_shape.py`, `benchmark.py`, `quantize_onnx.py`, `compare_quantized.py` | Chaîne ONNX/INT8 | oui (non suivis) | CONSERVER, commiter | rapports `onnx_*`, `quantization_r1` |
| `models/production/` | Modèle servi par Docker | vide | CRÉER le contenu (copie DVC) | décision FP32/INT8, backend |
| Registre MLflow `smartmunicipality-roads` | Versions + alias | v1 `candidate` | à compléter (version ONNX, `staging` → `production`) | `mlflow/` |

### MLOps, backend, frontend, Docker, CI

| Élément | Rôle | Existe | Action | Dépendances |
|---|---|---|---|---|
| `mlflow/`, `mlruns/` | Store local | oui | CONSERVER, documenter l'UI | sauvegardes G: |
| `backend/app/{main,schemas,inference,config}.py` | API exigée [G] § 5.1 | non | CRÉER | `models/production`, recette de `dataset.py` |
| `backend/tests/` | Tests API + inférence | dossier vide | CRÉER le contenu | CI |
| `backend/Dockerfile`, `requirements*.txt` | Image API | non | CRÉER | compose |
| `frontend/` | Interface React | sous-dossier imbriqué | DÉPLACER (décision) + adapter | contrat API |
| `docker-compose.yml`, `.env.example` | Lancement 1 commande | non | CRÉER | backend, frontend |
| `.github/workflows/ci-tests.yml` | Lint + tests | oui | ÉTENDRE | remote GitHub |
| `.github/workflows/docker-build.yml` | Build images | non | CRÉER | Dockerfiles |

### Documentation et rapports

| Élément | Rôle | Existe | Action |
|---|---|---|---|
| `README.md` | Point d'entrée [G] p. 7, p. 10 ; [MP] p. 7 | non | CRÉER |
| `docs/*.md` | Pipeline, architecture, reproductibilité, résultats, décisions | non | CRÉER |
| `reports/README.md` | Index des rapports | non | CRÉER |
| `report/main.tex` → `rapport_technique.pdf` | Rapport LaTeX [G] | non | CRÉER |
| `GUIDE_IMPLEMENTATION_VS_CODE.md` | Guide interne | oui | CONSERVER (ou DÉPLACER vers `docs/`, décision) |

---

## 5. Notebooks proposés

Principe : les **scripts exécutent** le pipeline ; les **notebooks expliquent** en **lisant les artefacts
existants** (JSON, CSV, MLflow, figures). Aucune notebook ne réentraîne, ne réévalue ni ne charge le split
test. Les sorties enregistrées ne doivent contenir **aucune image du dataset** non autorisée (licence) —
ou être vidées avant commit (décision).

| Ordre | Notebook | Statut | Objectif | Contenu (lecture seule) | Sources lues |
|---|---|---|---|---|---|
| 00 | `colab_train.ipynb` | existe | Orchestration réelle de l'entraînement sur Colab | inchangé ; en-tête « exécutée sur Colab, ne pas réexécuter localement ; cellule 14 obsolète » (décision : documenter ou modifier) | — |
| 01 | `01_data_overview.ipynb` | à créer | Comprendre le dataset | sources, volumes, tailles, classes, déséquilibre, EXIF, licences | `reports/data_audit.json`, `data/processed/class_stats.json`, `manifest.csv` (colonnes) |
| 02 | `02_preprocessing_and_masks.ipynb` | à créer | Montrer le prétraitement | décodage palette → indices, resize, normalisation, augmentation (train), recette = backend ; **train/val uniquement** | `configs/dataset.yaml`, `src/data/dataset.py` (import), 2-3 images train |
| 03 | `03_training_experiments.ipynb` | à créer | Comparer R1-R4 pendant l'entraînement | configs, courbes, meilleures époques, temps ; aucune relance | MLflow (lecture), `mlruns/.../history.json` |
| 04 | `04_results_and_model_selection.ipynb` | à créer | Sélection sur validation et résultats du test | tableaux, IC bootstrap, différences appariées, par source ; **aucun recalcul** | `reports/final_test/*.csv|json`, figures existantes |
| 05 | `05_onnx_and_quantization.ipynb` | à créer | Industrialisation du modèle | parité, benchmark (secteur), INT8 vs FP32 | `reports/onnx_r1*/`, `reports/quantization_r1/` |

Renommer `colab_train.ipynb` en `00_…` n'est **pas** recommandé sans décision : il est cité dans le guide
interne et l'historique Git ; le `notebooks/README.md` suffit à fixer l'ordre.

---

## 6. Pipeline complet

```mermaid
flowchart TD
  subgraph DATA["Données (terminé)"]
    A[Pothole Mix v2<br/>data/ · data.dvc · remote H:] --> B[Audit & EDA<br/>src/data/audit.py]
    B --> C[Préparation<br/>src/data/prepare.py<br/>manifest + masques indexés]
    C --> D[Contrôle de fuite<br/>src/data/leakage.py]
  end
  subgraph ML["Modélisation (terminé)"]
    D --> E[Entraînement R1–R4<br/>src/models/train.py · Colab/Kaggle]
    E -. params, métriques, artefacts .-> M[(MLflow<br/>mlflow/ · mlruns/)]
    E --> F[Sélection sur VALIDATION<br/>R1 U-Net/R34]
    F --> G[Test final UNIQUE<br/>src/models/test.py<br/>reports/final_test/]
    G -. métriques final_test_* .-> M
  end
  subgraph OPT["Industrialisation du modèle (terminé)"]
    F --> H[Export ONNX FP32 + parité<br/>export_onnx.py · shapefix]
    H --> I[Quantification INT8<br/>quantize_onnx.py · compare_quantized.py]
    H --> J[DVC modèles<br/>models/*.dvc · remote G:]
    I --> J
    F --> R1[Registry v1 « candidate »]
    R1 -.-> M
  end
  subgraph APP["Application (à faire)"]
    J --> K[Registry Staging → Production<br/>models/production/]
    K --> L[API FastAPI<br/>backend/ · ONNX Runtime]
    L --> N[Frontend React<br/>frontend/]
    L --> O[Docker Compose]
    N --> O
    O --> P[CI/CD GitHub Actions]
  end
  classDef done fill:#d4edda,stroke:#2e7d32;
  classDef todo fill:#fdecea,stroke:#c62828;
  class A,B,C,D,E,F,G,H,I,J,R1 done;
  class K,L,N,O,P todo;
```

Relations clés :
- **Dataset ↔ DVC** : `data.dvc` fige la version ; chaque run MLflow porte `dvc_data_md5`.
- **Audit → preprocessing** : l'audit a fixé la palette, la règle EXIF et les drapeaux de fuite utilisés ensuite.
- **Training ↔ MLflow** : params, métriques par époque, artefacts ; `best.pt` porte `mlflow_run_id`.
- **Validation → sélection** : R1 choisi avant le test (`selection_by_validation.json`).
- **Final Test** : fait une fois, figé (registre + SHA) ; ne doit plus jamais être relancé.
- **ONNX / INT8** : dérivés du `best.pt` de R1 (SHA vérifié) ; versionnés par DVC.
- **Registry → API** : la version en `production` désigne le fichier copié dans `models/production/`, monté par Docker.
- **API → Frontend → Docker → CI** : contrat JSON partagé ; CI = lint, tests, build des images.

**Rendre le pipeline visible** : diagramme Mermaid dans `README.md` (rendu natif par GitHub) ;
`docs/pipeline.md` (détail + commandes réellement utilisées + ce qui n'est pas rejouable) ;
`reports/README.md` (quel rapport correspond à quelle étape) ; `notebooks/README.md` (ordre de lecture) ;
rapport LaTeX (même diagramme exporté en image).

---

## 7. Table de correspondance existant → cible

| Fichier / dossier existant | Emplacement cible | Action |
|---|---|---|
| `data/**`, `data.dvc` | identique | CONSERVER |
| `configs/*.yaml` | identique | CONSERVER (commiter `final_test.yaml`) |
| `src/data/*.py` | identique | CONSERVER |
| `src/models/{architecture,train,metrics,run_all}.py` | identique | CONSERVER |
| `src/models/{evaluate,compare}.py` | identique | CONSERVER + DOCUMENTER |
| `src/models/test.py` | identique | CONSERVER (ne pas renommer) |
| `src/models/{export_onnx,onnx_fix_output_shape,benchmark,quantize_onnx,compare_quantized}.py` | identique | CONSERVER (commiter) |
| `src/utils/*.py` | identique | CONSERVER |
| `tests/*.py` | identique | CONSERVER (black sur `test_final_test.py`) |
| `notebooks/colab_train.ipynb` | identique | CONSERVER + DOCUMENTER |
| `models/**` | identique | CONSERVER |
| `reports/**` | identique | CONSERVER (+ `reports/README.md`) |
| `reports/final_test/figures/qualitative_fixed_rule.png` | identique | EXCLURE DE GIT (décision) |
| `mlflow/`, `mlruns/` | identique | CONSERVER (ignorés) |
| `backend/app/__init__.py`, `backend/tests/` | identique | CONSERVER (compléter) |
| `frontend/smartmunicipality-ai-redesign/{app,components,lib,hooks,public,package.json,…}` | `frontend/…` | DÉPLACER (décision) |
| `frontend/smartmunicipality-ai-redesign/{.git,node_modules,.next-dev,.env.local,pnpm-lock.yaml}` | — | NE PAS DÉPLACER (rester hors du dépôt principal ; pas de suppression proposée) |
| `GUIDE_IMPLEMENTATION_VS_CODE.md` | `docs/` | DÉPLACER (optionnel, décision) |
| `report/`, `logs/` | identique | CONSERVER |

---

## 8. Fichiers à conserver absolument sans modification

- `data/**` (images, masques, `processed/manifest.csv`, `class_stats.json`), `data.dvc`, tags Git de données.
- `configs/dataset.yaml`, `configs/r1..r4_*.yaml`, `configs/final_test.yaml`.
- `src/models/test.py`, `src/models/train.py`, `src/data/dataset.py`, `src/data/prepare.py`, `src/data/leakage.py`, `src/models/metrics.py`, scripts ONNX/quantification.
- `models/checkpoints/**`, `models/onnx/**`, `models/*.dvc`, `models/onnx/*.dvc`.
- `reports/final_test/**`, `reports/final_test_ledger.csv`, `reports/onnx_r1*/**`, `reports/quantization_r1/**`, `reports/dvc_audit/**`, `reports/*risk_flags.csv`, `reports/data_audit.json`, tous les `SHA256SUMS.json`.
- `mlflow/`, `mlruns/` (runs, métriques, registre), `.dvc/cache`, `.dvc/config.local` (sauf décision sur le remote).
- `H:\Mon Drive\**` ; `G:\Mon Drive\smartmunicipality-g\**`.
- Historique Git existant.

---

## 9. Éléments à créer

`README.md` · `docs/{pipeline,architecture,reproducibility,results_summary,decisions}.md` ·
`reports/README.md` · `notebooks/README.md` · notebooks `01`–`05` · `backend/{Dockerfile,requirements.txt,requirements-dev.txt}` ·
`backend/app/{main,schemas,inference,config}.py` · `backend/tests/{conftest,test_api,test_inference}.py` ·
`frontend/{Dockerfile,.dockerignore,eslint.config.mjs}` · `docker-compose.yml` · `.env.example` ·
`.github/workflows/docker-build.yml` · contenu de `models/production/` · `report/main.tex` · `rapport_technique.pdf`.

---

## 10. Éléments à déplacer ou réorganiser

| Élément | Destination | Risques | Dépendances | Recommandation |
|---|---|---|---|---|
| Sources du frontend (sous-dossier) | `frontend/` | perte de l'historique du dépôt imbriqué ; fuite de `.env.local` si copié ; deux lockfiles ; dépendances Supabase/Vercel | décision d'intégration ; contrat API | Copie à plat **sans** `.git`, `node_modules`, `.next-dev`, `.env.local` ; garder un lockfile ; conserver le dépôt d'origine comme archive |
| `GUIDE_IMPLEMENTATION_VS_CODE.md` | `docs/` | liens relatifs internes | aucune | Optionnel |
| `data/**` | — | casse DVC, manifest, MLflow, test final | — | **Ne pas déplacer** |
| `src/models/test.py` | — | casse SHA/MLflow/rapports | — | **Ne pas renommer** |
| `colab_train.ipynb` | — | références dans la doc et l'historique | — | **Ne pas renommer** ; ordre via `notebooks/README.md` |

Aucune **suppression** n'est proposée.

---

## 11. Plan de réalisation par étapes

| Étape | Contenu | Prérequis | Vérification | Indépendance |
|---|---|---|---|---|
| **0 — Décisions** | Répondre au § 12 | — | accord écrit | — |
| **1 — Documentation de structure** | `README.md` (version 1 : présentation, pipeline Mermaid, organisation, résultats cités), `docs/pipeline.md`, `docs/decisions.md`, `reports/README.md`, `notebooks/README.md` | 0 | relecture ; aucun fichier existant modifié | indépendante |
| **2 — Consolidation Git** | black sur `test_final_test.py` ; règle `.gitignore` (figure) ; commits thématiques ; remote GitHub ; push ; CI | 0, 1 | flake8/black/pytest verts ; Actions vertes | indépendante du code applicatif |
| **3 — Notebooks pédagogiques 01-05** | lecture des artefacts uniquement ; sorties sans image du dataset | 1 | exécution sur train/val/rapports seulement ; relecture | indépendante |
| **4 — Backend FastAPI** | `backend/` (ORT, Pydantic, 4 endpoints, 400/503, tests, Dockerfile) | 0 (format, modèle) | pytest API ; `/docs` ; parité prétraitement backend ↔ `dataset.py` sur images val | indépendante du frontend |
| **5 — Registry et `models/production`** | version ONNX, `staging` → `production`, copie DVC | 4 | alias visibles ; SHA identiques | dépend de 4 |
| **6 — Frontend** | intégration à plat, contrat, webcam, latence client, barres, ESLint, mode hors ligne, Dockerfile | 0, 4 | build + lint + démo locale | dépend de 4 (contrat) |
| **7 — Docker Compose** | `docker-compose.yml`, `.env.example` | 4, 6 | `docker compose up --build` sur clone propre | dépend de 4, 6 |
| **8 — CI/CD complète** | ESLint, tests API, `docker-build.yml` | 2, 7 | Actions vertes | dépend de 2, 7 |
| **9 — Rapport et soutenance** | `report/main.tex`, `rapport_technique.pdf`, README final, répétition | 1-8 | relecture, démo chronométrée | dernière |

À aucune étape : nouvelle évaluation du test, modification des données, des checkpoints, des résultats
ou du modèle sélectionné.

---

## 12. Décisions nécessaires avant toute modification

1. **Dépôt de référence** : ce dépôt, `Desktop\projet mlops\SmartMunicipality-AI`, ou fusion.
2. **Frontend** : copie à plat dans `frontend/` (recommandé) ou sous-module ; Supabase/Vercel conservés ou désactivés pour la démo ; lockfile retenu (npm ou pnpm).
3. **Format de réponse de l'API** : masque encodé (PNG/RLE) et/ou polygones par composante + statistiques par classe.
4. **Modèle servi** : ONNX FP32 (référence) ou INT8.
5. **Remote DVC `models`** : déclaration versionnée dans `.dvc/config` ou documentation seule.
6. **Figure avec images du dataset** : exclusion de Git.
7. **Cellule 14 de `colab_train.ipynb`** et voies d'évaluation historiques (`evaluate.py --split test`, `run_all --evaluate`) : documenter seulement, ou ajouter un garde-fou.
8. **Notebooks 01-05** : à créer (oui/non) ; politique des sorties (vidées ou conservées sans image du dataset).
9. **`docs/`** : créer ; y déplacer le guide interne (oui/non).
10. **Cahier des charges** : v2 alignée ou justification des écarts dans le rapport.
11. **Monitoring/dérive** : hors périmètre ou à prévoir.
