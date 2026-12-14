# 08 — Carte complète du dépôt

395 fichiers suivis par Git, tous présents dans les tableaux ci-dessous. Pour ouvrir un fichier dans VS Code : `Ctrl+P`, puis
coller son chemin.

## Vue en arbre

```text
projet deep/
├── dvc.yaml, params.yaml, dvc.lock, data.dvc    pipeline, réglages, empreintes
├── configs/            réglages des expériences R1 à R4
├── src/
│   ├── data/           préparer et contrôler les images
│   ├── models/         réseau, entraînement, évaluation, ONNX, registre
│   ├── pipeline/       étapes appelées par dvc.yaml
│   ├── flows/          quatre flows Prefect
│   ├── monitoring/     détection du drift
│   └── utils/          configuration, figures
├── backend/            API FastAPI : app/, tests/, Dockerfile
├── frontend/smartmunicipality-ai-redesign/
│                       interface Next.js : app/, components/, lib/, hooks/, tests/
├── tests/              tests du pipeline, des flows et du déploiement
├── docker-compose*.yml piles Docker
├── deploy/             script de déploiement et modèles de réglages
├── monitoring/         Prometheus, Grafana, référence du drift
├── .github/            CI, CD et leurs scripts
├── notebooks/          exploration, entraînement Colab
├── models/             empreintes et métadonnées des modèles
├── reports/            résultats, à ne jamais modifier
└── docs/               documentation, captures, slides
```

## Les 20 fichiers les plus importants à connaître

| # | Fichier | À savoir en une phrase |
|---|---|---|
| 1 | [`dvc.yaml`](../../dvc.yaml) | quatre étapes, dont deux gelées |
| 2 | [`params.yaml`](../../params.yaml) | tous les réglages de R1 |
| 3 | [`src/data/dataset.py`](../../src/data/dataset.py) | 512 × 512, normalisation, augmentations |
| 4 | [`src/models/architecture.py`](../../src/models/architecture.py) | U-Net et DeepLabV3+ |
| 5 | [`src/models/train.py`](../../src/models/train.py) | pertes, boucle d'entraînement, MLflow |
| 6 | [`src/models/metrics.py`](../../src/models/metrics.py) | calcul du mIoU |
| 7 | [`src/pipeline/train_stage.py`](../../src/pipeline/train_stage.py) | refuse d'entraîner sans accord |
| 8 | [`src/models/promote.py`](../../src/models/promote.py) | pose l'alias `production` après contrôles |
| 9 | [`backend/app/main.py`](../../backend/app/main.py) | routes et erreurs de l'API |
| 10 | [`backend/app/inference.py`](../../backend/app/inference.py) | charge R1 et prédit |
| 11 | [`backend/app/config.py`](../../backend/app/config.py) | modèle servi et son empreinte |
| 12 | [`backend/app/auth.py`](../../backend/app/auth.py) | vérifie le jeton |
| 13 | [`backend/app/monitoring.py`](../../backend/app/monitoring.py) | journaux et métriques |
| 14 | [`…/components/detection/detection-workspace.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx) | envoi et affichage d'une photo |
| 15 | [`docker-compose.yml`](../../docker-compose.yml) | API et interface |
| 16 | [`deploy/deploy.py`](../../deploy/deploy.py) | déploie, contrôle, revient en arrière |
| 17 | [`src/flows/serve.py`](../../src/flows/serve.py) | horaires des flows |
| 18 | [`src/flows/retraining.py`](../../src/flows/retraining.py) | demande, accord, refus |
| 19 | [`src/monitoring/drift.py`](../../src/monitoring/drift.py) | test statistique du drift |
| 20 | [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml) | sept jobs à chaque push |

Juste après : [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml), [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml), [`tests/conftest.py`](../../tests/conftest.py) et
[`reports/final_test/report.md`](../../reports/final_test/report.md).

## À ne jamais montrer ni ouvrir à l'écran

| Élément | Raison |
|---|---|
| `.env`, `deploy/.env.staging`, `.env.local` du frontend | mots de passe et réglages privés |
| `.dvc/config.local` | chemins privés de ce poste |
| `data/` | licence restrictive du jeu de données ; photos de lieux réels |
| `mlflow/mlflow.db` et `mlflow/backups/` | base des expériences : passer par l'interface |
| `models/checkpoints/`, `*.onnx`, `*.pt` | fichiers binaires, rien à voir |
| Volumes Docker `sm_data` | photos et inspections des utilisateurs |

**Restes locaux, ignorés par Git et sans rôle** : `mlflow.db` à la racine (ancienne base), `venv/`, `logs/`, `report/`,
`GUIDE_IMPLEMENTATION_VS_CODE.md`. Les ignorer, sans les supprimer avant la soutenance.

**Fichiers personnels ou protégés** : le PDF du cahier, les deux fichiers `*.before-next-upgrade`, et
`configs/dataset.yaml`, `src/data/prepare.py`, `src/utils/config.py`, à ne pas modifier.

## Tous les fichiers

**Type** : code essentiel, configuration, tests, documentation, artefact (résultat, à ne pas modifier).
**Contrôle** pendant l'audit : `lu` (en entier ou presque), `extraits`, `index` (liste des fonctions et descriptions
seulement), `nom` (contenu **non** inspecté). Les liens avec `*` ouvrent le dossier.


### Racine

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`README.md`](../../README.md) | documentation | Porte d'entrée : installation, usage, architecture, limites | renvoie vers `docs/` | montrer | lu |
| [`dvc.yaml`](../../dvc.yaml) | code essentiel | Les quatre étapes du pipeline | lance `src/pipeline/` et `src/data/prepare.py` ; lit `params.yaml` | montrer | lu |
| [`params.yaml`](../../params.yaml) | code essentiel | Tous les réglages de R1 | lu par `dvc.yaml`, `src/pipeline/`, `src/flows/retraining.py` | montrer | lu |
| [`dvc.lock`](../../dvc.lock) | artefact | Empreintes enregistrées des étapes ; écrit par DVC, jamais à la main | résultat de `dvc.yaml` | connaître | extraits |
| [`data.dvc`](../../data.dvc) | artefact | Empreinte des 13 024 fichiers de données | pointe vers `data/` | montrer | lu |
| [`docker-compose.yml`](../../docker-compose.yml) | code essentiel | Services API et web, réseau, volume | base des autres fichiers Compose | montrer | lu |
| [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml) | configuration | Remplace la construction par des images du registre | utilisé par `deploy/deploy.py` | connaître | lu |
| [`docker-compose.monitoring.yml`](../../docker-compose.monitoring.yml) | configuration | Ajoute Prometheus, Pushgateway, Grafana | lit `monitoring/` | montrer | lu |
| [`docker-compose.train.yml`](../../docker-compose.train.yml) | configuration | Environnement d'entraînement, jamais lancé | `docker/train/` | connaître | lu |
| [`requirements.txt`](../../requirements.txt) | configuration | Dépendances directes du pipeline | verrouillées dans `requirements.lock.txt` | connaître | nom |
| [`requirements.lock.txt`](../../requirements.lock.txt) | configuration | Versions exactes, Windows | `.venv` | connaître | extraits |
| [`requirements-orchestration.txt`](../../requirements-orchestration.txt) | configuration | Ajoute Prefect | `src/flows/` | connaître | extraits |
| [`requirements-evidently.txt`](../../requirements-evidently.txt) | configuration | Environnement séparé pour Evidently | `src/monitoring/evidently_report.py` | connaître | extraits |
| [`.env.example`](../../.env.example) | configuration | Noms des variables, sans secret | modèle de `.env` | connaître | extraits |
| [`.gitignore`](../../.gitignore) | configuration | Exclut données, modèles, bases, `.env` | Git | connaître | lu |
| [`.gitattributes`](../../.gitattributes) | configuration | Fins de ligne | Git | connaître | nom |
| [`.dvcignore`](../../.dvcignore) | configuration | Fichiers ignorés par DVC | DVC | connaître | nom |
| [`.dvc/config`](../../.dvc/config) | configuration | Deux remotes DVC | `data.dvc`, `models/*.dvc` | montrer | lu |
| [`.dvc/.gitignore`](../../.dvc/.gitignore) | configuration | Garde cache et réglages locaux hors de Git | DVC | connaître | nom |
| [`.flake8`](../../.flake8) | configuration | Style Python | CI | connaître | extraits |
| [`pytest.ini`](../../pytest.ini) | configuration | Dossier et réglages des tests | `tests/` | connaître | lu |
| [`.vscode/*`](../../.vscode) (2 fichiers) | configuration | Réglages conseillés de l'éditeur | VS Code | connaître | lu |
| [`LICENSE`](../../LICENSE) | documentation | Tous droits réservés | README | connaître | nom |

### configs — réglages des expériences

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`configs/dataset.yaml`](../../configs/dataset.yaml) | configuration | Sources, splits, couleurs, classes. **Fichier protégé** | `src/data/prepare.py`, `audit.py` | connaître | lu |
| [`configs/r1_unet_wce_dice.yaml`](../../configs/r1_unet_wce_dice.yaml) | code essentiel | Configuration du modèle retenu | même contenu que `params.yaml`, vérifié par un test | montrer | lu |
| [`configs/r2_deeplabv3plus_wce_dice.yaml`](../../configs/r2_deeplabv3plus_wce_dice.yaml)<br>[`configs/r3_unet_wce.yaml`](../../configs/r3_unet_wce.yaml)<br>[`configs/r4_unet_dice.yaml`](../../configs/r4_unet_dice.yaml) | configuration | Les trois autres expériences | `src/models/train.py` | connaître | lu |
| [`configs/final_test.yaml`](../../configs/final_test.yaml) | configuration | Protocole du test final, figé avant l'évaluation | `src/models/test.py` | connaître | extraits |

### src/data — préparation

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`src/data/prepare.py`](../../src/data/prepare.py) | code essentiel | Masques couleur → classes, manifeste. **Fichier protégé** | étape `prepare` | montrer | lu |
| [`src/data/dataset.py`](../../src/data/dataset.py) | code essentiel | Redimensionnement, normalisation, augmentations | `train.py`, `evaluate.py` ; jumeau : `backend/app/inference.py` | montrer | lu |
| [`src/data/audit.py`](../../src/data/audit.py) | code essentiel | Inventaire, contrôles, quasi-doublons | écrit dans `reports/` | connaître | lu |
| [`src/data/leakage.py`](../../src/data/leakage.py) | code essentiel | Repère les images proches entre splits | `reports/leakage_summary.json` | connaître | lu |

### src/models — modèle

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`src/models/architecture.py`](../../src/models/architecture.py) | code essentiel | Construit U-Net ou DeepLabV3+ ; 18 lignes | `train.py`, `evaluate.py` | montrer | lu |
| [`src/models/train.py`](../../src/models/train.py) | code essentiel | Entraînement, pertes, reprise, suivi MLflow | lancé jadis sur Colab | montrer, **ne pas lancer** | lu |
| [`src/models/metrics.py`](../../src/models/metrics.py) | code essentiel | IoU, Dice, précision, rappel | évaluation, test final | montrer | lu |
| [`src/models/evaluate.py`](../../src/models/evaluate.py) | code essentiel | Évalue un checkpoint | étape `evaluate` | connaître | lu |
| [`src/models/export_onnx.py`](../../src/models/export_onnx.py) | code essentiel | PyTorch → ONNX, avec parité | étape `export_onnx` | connaître | lu |
| [`src/models/onnx_fix_output_shape.py`](../../src/models/onnx_fix_output_shape.py) | code essentiel | Corrige la forme déclarée de la sortie | étape `export_onnx` | connaître | extraits |
| [`src/models/quantize_onnx.py`](../../src/models/quantize_onnx.py) | code essentiel | Version INT8, non servie | `reports/quantization_r1/` | connaître | extraits |
| [`src/models/compare_quantized.py`](../../src/models/compare_quantized.py) | code essentiel | Compare FP32 et INT8 | `reports/quantization_r1/` | connaître | extraits |
| [`src/models/benchmark.py`](../../src/models/benchmark.py) | code essentiel | Latence PyTorch et ONNX | `reports/onnx_r1_benchmark_ac/` | connaître | extraits |
| [`src/models/compare.py`](../../src/models/compare.py) | code essentiel | Tableaux de comparaison des runs | `reports/` | connaître | extraits |
| [`src/models/test.py`](../../src/models/test.py) | code essentiel | Test final, à usage unique | `configs/final_test.yaml`, `reports/final_test/` | connaître, **ne pas lancer** | lu |
| [`src/models/run_all.py`](../../src/models/run_all.py) | code essentiel | Enchaîne R1 à R4 sur Colab | `train.py` | connaître, **ne pas lancer** | lu |
| [`src/models/register_onnx_mlflow.py`](../../src/models/register_onnx_mlflow.py) | code essentiel | Enregistre les modèles ONNX dans MLflow | registre MLflow | connaître | lu |
| [`src/models/promote.py`](../../src/models/promote.py) | code essentiel | Pose et retire l'alias `production` | registre MLflow, `backend/app/config.py` | montrer | lu |

### src/pipeline — étapes DVC

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`src/pipeline/__init__.py`](../../src/pipeline/__init__.py) | code essentiel | Contrôles communs : empreinte, cohérence des réglages | les trois étapes | connaître | lu |
| [`src/pipeline/train_stage.py`](../../src/pipeline/train_stage.py) | code essentiel | Refuse d'entraîner sans autorisation | `dvc.yaml`, `train.py` | montrer | lu |
| [`src/pipeline/evaluate_stage.py`](../../src/pipeline/evaluate_stage.py) | code essentiel | Métriques de validation | `reports/pipeline/metrics.json` | connaître | lu |
| [`src/pipeline/export_stage.py`](../../src/pipeline/export_stage.py) | code essentiel | Export et parité | `reports/pipeline/parity.json` | connaître | lu |

### src/flows — orchestration Prefect

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`src/flows/__init__.py`](../../src/flows/__init__.py) | code essentiel | Outils : sous-processus, échecs, écriture JSON | tous les flows | connaître | lu |
| [`src/flows/serve.py`](../../src/flows/serve.py) | code essentiel | Planification des quatre flows | les quatre fichiers ci-dessous | montrer | lu |
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py) | code essentiel | Contrôle les nouveaux lots | `orchestration/`, puis `retraining.py` | montrer | lu |
| [`src/flows/pipeline.py`](../../src/flows/pipeline.py) | code essentiel | Contrôle hebdomadaire du pipeline DVC | `dvc.yaml` | connaître | lu |
| [`src/flows/drift.py`](../../src/flows/drift.py) | code essentiel | Compare les prédictions récentes à la référence | `src/monitoring/`, Pushgateway | montrer | lu |
| [`src/flows/retraining.py`](../../src/flows/retraining.py) | code essentiel | Demande de réentraînement, accord, garde-fous | `train.py` si approuvé | montrer | lu |

### src/monitoring, src/utils

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py) | code essentiel | Test statistique et verdict | `reference.csv`, flow drift | montrer | lu |
| [`src/monitoring/reference.py`](../../src/monitoring/reference.py) | code essentiel | Fabrique la référence du drift | code de l'API, images de validation | connaître | lu |
| [`src/monitoring/evidently_report.py`](../../src/monitoring/evidently_report.py) | code essentiel | Rapport visuel | environnement `.venv-evidently` | connaître | lu |
| [`src/utils/config.py`](../../src/utils/config.py) | code essentiel | Lecture YAML, commit, version des données, MLflow. **Fichier protégé** | presque tout `src/` | connaître | lu |
| [`src/utils/visualize.py`](../../src/utils/visualize.py) | code essentiel | Figures et superpositions | `train.py`, `compare.py` | connaître | index |
| [`src/__init__.py`](../../src/__init__.py)<br>[`src/data/__init__.py`](../../src/data/__init__.py)<br>[`src/models/__init__.py`](../../src/models/__init__.py)<br>[`src/monitoring/__init__.py`](../../src/monitoring/__init__.py)<br>[`src/utils/__init__.py`](../../src/utils/__init__.py) | configuration | Rendent les dossiers importables | Python | connaître | index |
| [`src/README.md`](../../src/README.md) | documentation | Rôle de chaque module | `src/` | connaître | nom |

### backend — API

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`backend/app/main.py`](../../backend/app/main.py) | code essentiel | Application, routes, erreurs, limites | tous les fichiers de `app/` | montrer | lu |
| [`backend/app/inference.py`](../../backend/app/inference.py) | code essentiel | Chargement du modèle, prédiction, zones | `config.py`, modèle ONNX | montrer | lu |
| [`backend/app/config.py`](../../backend/app/config.py) | code essentiel | Modèle servi et empreinte | `inference.py`, `promote.py` | montrer | lu |
| [`backend/app/auth.py`](../../backend/app/auth.py) | code essentiel | Vérifie les jetons Supabase | `main.py`, `inspections.py` | montrer | lu |
| [`backend/app/security.py`](../../backend/app/security.py) | code essentiel | Refuse une configuration dangereuse | `main.py` | connaître | lu |
| [`backend/app/inspections.py`](../../backend/app/inspections.py) | code essentiel | Enregistrement, historique, statistiques | `db.py`, `storage.py` | connaître | lu |
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py) | code essentiel | Journaux JSON et métriques | Prometheus, flow drift | montrer | lu |
| [`backend/app/schemas.py`](../../backend/app/schemas.py) | code essentiel | Forme des réponses de prédiction | Swagger, frontend | montrer | lu |
| [`backend/app/inspection_schemas.py`](../../backend/app/inspection_schemas.py) | code essentiel | Forme des réponses d'inspection | `inspections.py` | connaître | index |
| [`backend/app/db.py`](../../backend/app/db.py)<br>[`backend/app/db_models.py`](../../backend/app/db_models.py) | code essentiel | Connexion et tables | SQLAlchemy | connaître | lu |
| [`backend/app/migrate.py`](../../backend/app/migrate.py) | code essentiel | Changement de schéma, toujours manuel | base SQLite | connaître | extraits |
| [`backend/app/storage.py`](../../backend/app/storage.py) | code essentiel | Fichiers rangés par empreinte | `inspections.py` | connaître | lu |
| [`backend/app/severity.py`](../../backend/app/severity.py) | code essentiel | Gravité suggérée par règle | `inspections.py` | connaître | extraits |
| [`backend/app/teams.py`](../../backend/app/teams.py) | code essentiel | Équipes et affectations | `db_models.py` | connaître | extraits |
| [`backend/app/gps.py`](../../backend/app/gps.py)<br>[`backend/app/privacy.py`](../../backend/app/privacy.py) | code essentiel | Lecture de la position ; effacement | `inspections.py` | connaître | lu |
| [`backend/app/__init__.py`](../../backend/app/__init__.py) | configuration | Rend le dossier importable | Python | connaître | index |
| [`backend/Dockerfile`](../../backend/Dockerfile)<br>[`backend/Dockerfile.dockerignore`](../../backend/Dockerfile.dockerignore) | configuration | Image de l'API en deux étapes | Compose, CI | montrer | lu |
| [`backend/requirements.txt`](../../backend/requirements.txt)<br>[`backend/requirements-dev.txt`](../../backend/requirements-dev.txt) | configuration | Dépendances de l'API et des tests | Dockerfile, CI | connaître | nom |
| [`backend/README.md`](../../backend/README.md) | documentation | Variables, routes, métriques, migrations | `backend/app/` | connaître | lu |

### Tests Python

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`backend/tests/test_api.py`](../../backend/tests/test_api.py) | tests | Routes, erreurs, Swagger | `main.py` | montrer | index |
| [`backend/tests/test_auth.py`](../../backend/tests/test_auth.py) | tests | Jetons et isolation | `auth.py` | montrer | index |
| [`backend/tests/test_inference.py`](../../backend/tests/test_inference.py) | tests | Empreinte, parité, validation | `inference.py` | connaître | index |
| [`backend/tests/test_monitoring.py`](../../backend/tests/test_monitoring.py) | tests | Journaux, confidentialité, métriques, latence | `monitoring.py` | connaître | index |
| [`backend/tests/test_openapi_doc.py`](../../backend/tests/test_openapi_doc.py) | tests | `docs/openapi.json` à jour | `main.py` | connaître | lu |
| [`backend/tests/test_annotated.py`](../../backend/tests/test_annotated.py)<br>[`backend/tests/test_inspections.py`](../../backend/tests/test_inspections.py)<br>[`backend/tests/test_migrate.py`](../../backend/tests/test_migrate.py)<br>[`backend/tests/test_p3.py`](../../backend/tests/test_p3.py)<br>[`backend/tests/test_privacy.py`](../../backend/tests/test_privacy.py)<br>[`backend/tests/test_security.py`](../../backend/tests/test_security.py)<br>[`backend/tests/test_severity.py`](../../backend/tests/test_severity.py)<br>[`backend/tests/test_teams.py`](../../backend/tests/test_teams.py) | tests | Fonctions de l'application | fichiers de même nom | connaître | index |
| [`tests/conftest.py`](../../tests/conftest.py) | tests | Données artificielles et interdiction d'entraîner | tous les tests ML | montrer | lu |
| [`tests/test_metrics.py`](../../tests/test_metrics.py) | tests | Métriques sur un exemple simple | `metrics.py` | montrer | index |
| [`tests/test_dvc_pipeline.py`](../../tests/test_dvc_pipeline.py) | tests | Pipeline, gel, refus | `dvc.yaml`, `src/pipeline/` | connaître | index |
| [`tests/test_flows.py`](../../tests/test_flows.py) | tests | Quatre flows | `src/flows/` | connaître | index |
| [`tests/test_deploy.py`](../../tests/test_deploy.py) | tests | Déploiement et retour arrière, Docker simulé | `deploy/deploy.py` | montrer | extraits |
| [`tests/test_drift.py`](../../tests/test_drift.py)<br>[`tests/test_promote.py`](../../tests/test_promote.py)<br>[`tests/test_no_training.py`](../../tests/test_no_training.py) | tests | Drift, promotion, garde-fou | `src/monitoring/`, `promote.py`, `conftest.py` | connaître | index |
| [`tests/__init__.py`](../../tests/__init__.py)<br>[`tests/test_dataset.py`](../../tests/test_dataset.py)<br>[`tests/test_final_test.py`](../../tests/test_final_test.py)<br>[`tests/test_leakage.py`](../../tests/test_leakage.py)<br>[`tests/test_models.py`](../../tests/test_models.py)<br>[`tests/test_pipeline.py`](../../tests/test_pipeline.py)<br>[`tests/test_run_all.py`](../../tests/test_run_all.py) | tests | Données, modèles, entraînement simulé, test final | `src/` | connaître | index |

### Déploiement, conteneurs et CI

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`deploy/deploy.py`](../../deploy/deploy.py) | code essentiel | Déploie, contrôle, revient en arrière | Compose, registre, `cd.yml` | montrer | lu |
| [`deploy/staging.env.example`](../../deploy/staging.env.example)<br>[`deploy/production.env.example`](../../deploy/production.env.example)<br>[`deploy/.gitignore`](../../deploy/.gitignore) | configuration | Modèles de réglages, sans secret | `deploy.py` | connaître | extraits |
| [`docker/train/*`](../../docker/train) (3 fichiers) | configuration | Image d'entraînement CPU | `docker-compose.train.yml`, CI | connaître | extraits |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml) | code essentiel | Sept jobs à chaque push | tous les tests | montrer | lu |
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml) | configuration | Déploiement automatique, **désactivé** | `deploy.py`, GHCR | montrer | lu |
| [`.github/scripts/check_compose.py`](../../.github/scripts/check_compose.py)<br>[`.github/scripts/check_monitoring.py`](../../.github/scripts/check_monitoring.py) | configuration | Règles que Compose doit respecter | job `compose` | connaître | extraits |
| [`.github/scripts/docker_smoke.py`](../../.github/scripts/docker_smoke.py) | tests | 14 contrôles sur les images | job `docker` | connaître | extraits |
| [`.github/scripts/ci_report.py`](../../.github/scripts/ci_report.py)<br>[`.github/scripts/junit_summary.py`](../../.github/scripts/junit_summary.py) | configuration | Résumés lisibles de la CI | jobs de test, `report` | connaître | index |
| [`.github/actionlint.yaml`](../../.github/actionlint.yaml) | configuration | Étiquette du runner, pour la vérification des workflows | `actionlint` | connaître | nom |

### monitoring — surveillance

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`monitoring/prometheus/prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | configuration | Deux cibles lues toutes les 15 s | API, Pushgateway | connaître | lu |
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) | code essentiel | Huit alertes | métriques de l'API et du drift | montrer | lu |
| [`monitoring/prometheus/alerts_test.yml`](../../monitoring/prometheus/alerts_test.yml) | tests | Tests des alertes | `promtool`, CI | connaître | extraits |
| [`monitoring/grafana/*`](../../monitoring/grafana) (3 fichiers) | configuration | Tableau de bord et source de données | Prometheus | montrer dans Grafana | extraits |
| [`monitoring/drift/reference.csv`](../../monitoring/drift/reference.csv) | artefact | Référence du drift, 496 lignes | `src/monitoring/drift.py` | connaître | extraits |
| [`monitoring/drift/exemple_journal.jsonl`](../../monitoring/drift/exemple_journal.jsonl) | artefact | 120 prédictions d'exemple, dont 60 sur images assombries | démonstration du drift | connaître | extraits |

### notebooks, models, artifacts

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) | documentation | Exploration exécutée | `data/`, `reports/` | montrer | extraits |
| [`notebooks/colab_train.ipynb`](../../notebooks/colab_train.ipynb) | documentation | Procédure d'entraînement, sans sorties | `run_all.py` | connaître, **ne pas exécuter** | extraits |
| [`models/*.dvc`](../../models) (3 fichiers) | artefact | Empreintes des checkpoints et des ONNX | DVC | connaître | extraits |
| [`models/onnx/*.json`](../../models/onnx) (3 fichiers) | artefact | Métadonnées ONNX : entrée, classes, normalisation | `backend/app/inference.py` | connaître | nom |
| [`models/README.md`](../../models/README.md)<br>[`models/.gitignore`](../../models/.gitignore)<br>[`models/onnx/.gitignore`](../../models/onnx/.gitignore)<br>[`models/pipeline/.gitignore`](../../models/pipeline/.gitignore)<br>[`artifacts/.gitignore`](../../artifacts/.gitignore) | documentation | Explications et exclusions | DVC, Git | connaître | nom |

### reports — résultats, ne jamais modifier

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) | artefact | Métriques de validation de R1 | étape `evaluate` | montrer | extraits |
| [`reports/pipeline/parity.json`](../../reports/pipeline/parity.json) | artefact | Égalité PyTorch / ONNX | étape `export_onnx` | montrer | lu |
| [`reports/final_test/report.md`](../../reports/final_test/report.md) | artefact | Rapport du test final | `src/models/test.py` | montrer | extraits |
| [`reports/final_test/selection_by_validation.json`](../../reports/final_test/selection_by_validation.json) | artefact | Choix de R1 avant le test | `src/models/test.py` | connaître | extraits |
| [`reports/final_test/*`](../../reports/final_test) (16 fichiers)<br>[`reports/final_test_ledger.csv`](../../reports/final_test_ledger.csv) | artefact | Détails du test : métriques, bootstrap, par image | `src/models/test.py` | connaître | nom |
| [`reports/data_audit.json`](../../reports/data_audit.json)<br>[`reports/leakage_summary.json`](../../reports/leakage_summary.json)<br>[`reports/near_duplicates.csv`](../../reports/near_duplicates.csv)<br>[`reports/near_duplicates_summary.json`](../../reports/near_duplicates_summary.json)<br>[`reports/val_risk_flags.csv`](../../reports/val_risk_flags.csv) | artefact | Audit des données et risques de fuite | `src/data/` | connaître | extraits |
| [`reports/onnx_r1/*`](../../reports/onnx_r1) (6 fichiers)<br>[`reports/onnx_r1_shapefix/*`](../../reports/onnx_r1_shapefix) (3 fichiers)<br>[`reports/onnx_r1_benchmark_ac/*`](../../reports/onnx_r1_benchmark_ac) (5 fichiers)<br>[`reports/quantization_r1/*`](../../reports/quantization_r1) (11 fichiers) | artefact | Export, parité, latence, INT8 | `src/models/` | connaître | nom |
| [`reports/dvc_audit/*`](../../reports/dvc_audit) (3 fichiers)<br>[`reports/project_conformity_audit/*`](../../reports/project_conformity_audit)<br>[`reports/project_structure_audit/*`](../../reports/project_structure_audit) (9 fichiers) | documentation | Audits de novembre, **en partie dépassés** | historique | connaître | nom |
| [`reports/README.md`](../../reports/README.md) | documentation | Quel script a produit quel rapport | `reports/` | connaître | extraits |

### docs

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`docs/00_architecture.md`](../../docs/00_architecture.md) | documentation | Schéma et choix techniques | — | montrer | lu |
| [`docs/01_pipeline_ml_bout_en_bout.md`](../../docs/01_pipeline_ml_bout_en_bout.md)<br>[`docs/02_donnees.md`](../../docs/02_donnees.md)<br>[`docs/03_experiences_R1_R4.md`](../../docs/03_experiences_R1_R4.md)<br>[`docs/04_pytorch_vers_onnx.md`](../../docs/04_pytorch_vers_onnx.md)<br>[`docs/05_dvc_et_mlflow.md`](../../docs/05_dvc_et_mlflow.md) | documentation | Données, modèle, traçabilité | `src/`, `reports/` | connaître | extraits |
| [`docs/06_deploiement.md`](../../docs/06_deploiement.md)<br>[`docs/07_monitoring.md`](../../docs/07_monitoring.md)<br>[`docs/08_reentrainement.md`](../../docs/08_reentrainement.md)<br>[`docs/09_demonstration.md`](../../docs/09_demonstration.md) | documentation | Exploitation et démonstration | `deploy/`, `monitoring/` | connaître | lu |
| [`docs/README.md`](../../docs/README.md) | documentation | Sommaire | `docs/` | connaître | extraits |
| [`docs/openapi.json`](../../docs/openapi.json) | documentation | Contrat de l'API, 20 opérations | `backend/app/main.py` | connaître | extraits |
| [`docs/presentation/SmartMunicipality-AI.pptx`](../../docs/presentation/SmartMunicipality-AI.pptx) | documentation | 14 slides | — | montrer | lu |
| [`docs/images/*`](../../docs/images) (7 fichiers) | documentation | Captures de secours pour la démonstration | `docs/` | montrer si panne | extraits |

### frontend/smartmunicipality-ai-redesign — interface

| Fichier | Type | Rôle | Relations | En soutenance | Contrôle |
|---|---|---|---|---|---|
| [`frontend/smartmunicipality-ai-redesign/app/dashboard/road-damage/page.tsx`](../../frontend/smartmunicipality-ai-redesign/app/dashboard/road-damage/page.tsx) | code essentiel | Page d'analyse d'une photo | `DetectionWorkspace` | montrer | index |
| [`frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx) | code essentiel | Dépôt, analyse, vues du résultat | `lib/api/client.ts` | montrer | extraits |
| [`frontend/smartmunicipality-ai-redesign/components/detection/results-panel.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/results-panel.tsx) | code essentiel | Zones et statistiques | réponse de l'API | connaître | extraits |
| [`frontend/smartmunicipality-ai-redesign/components/detection/*`](../../frontend/smartmunicipality-ai-redesign/components/detection) (2 fichiers) | code essentiel | Masque et superposition | `detection-workspace.tsx` | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/lib/api/client.ts`](../../frontend/smartmunicipality-ai-redesign/lib/api/client.ts) | code essentiel | Tous les appels à l'API | `auth-token.ts`, `types.ts` | montrer | extraits |
| [`frontend/smartmunicipality-ai-redesign/lib/api/*`](../../frontend/smartmunicipality-ai-redesign/lib/api) (2 fichiers) | code essentiel | Jeton et types | `client.ts` | connaître | extraits |
| [`frontend/smartmunicipality-ai-redesign/lib/image-validation.ts`](../../frontend/smartmunicipality-ai-redesign/lib/image-validation.ts) | code essentiel | Contrôle du fichier avant envoi | `detection-workspace.tsx` | connaître | lu |
| [`frontend/smartmunicipality-ai-redesign/lib/supabase/*`](../../frontend/smartmunicipality-ai-redesign/lib/supabase) (6 fichiers) | code essentiel | Session et connexion | Supabase, `proxy.ts` | connaître | extraits |
| [`frontend/smartmunicipality-ai-redesign/proxy.ts`](../../frontend/smartmunicipality-ai-redesign/proxy.ts) | code essentiel | Protège les pages, limite la taille relayée | `session-proxy.ts` | connaître | lu |
| [`frontend/smartmunicipality-ai-redesign/next.config.mjs`](../../frontend/smartmunicipality-ai-redesign/next.config.mjs) | configuration | Relais `/api/backend`, en-têtes de sécurité | Dockerfile | connaître | lu |
| [`frontend/smartmunicipality-ai-redesign/Dockerfile`](../../frontend/smartmunicipality-ai-redesign/Dockerfile) | configuration | Image du frontend, en trois étapes | Compose, CI | connaître | lu |
| [`frontend/smartmunicipality-ai-redesign/components/auth/*`](../../frontend/smartmunicipality-ai-redesign/components/auth) (8 fichiers) | code essentiel | Connexion, inscription, mot de passe | `lib/supabase/` | connaître | extraits |
| [`frontend/smartmunicipality-ai-redesign/components/dashboard/*`](../../frontend/smartmunicipality-ai-redesign/components/dashboard) (13 fichiers) | code essentiel | Indicateurs, graphiques, équipes, état de l'API | `hooks/` | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/components/anomalies/*`](../../frontend/smartmunicipality-ai-redesign/components/anomalies) (4 fichiers) | code essentiel | Revue et affectation des inspections | `hooks/`, API | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/components/map/*`](../../frontend/smartmunicipality-ai-redesign/components/map) (3 fichiers) | code essentiel | Carte | Leaflet, API | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/app/dashboard/*`](../../frontend/smartmunicipality-ai-redesign/app/dashboard) (9 fichiers) | code essentiel | Les autres pages du tableau de bord | `components/` | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/app/*`](../../frontend/smartmunicipality-ai-redesign/app) (8 fichiers) | code essentiel | Accueil, connexion, mise en page | `components/` | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/hooks/*`](../../frontend/smartmunicipality-ai-redesign/hooks) (3 fichiers) | code essentiel | Lecture des données avec cache par utilisateur | `lib/api/client.ts` | connaître | extraits |
| [`frontend/smartmunicipality-ai-redesign/lib/*`](../../frontend/smartmunicipality-ai-redesign/lib) (7 fichiers) | code essentiel | Classes, historique, EXIF, exemples | composants | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/tests/*`](../../frontend/smartmunicipality-ai-redesign/tests) (16 fichiers) | tests | 12 fichiers de tests exécutés, 1 d'intégration ignoré, 3 d'aide | Vitest, CI | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/components/ui/*`](../../frontend/smartmunicipality-ai-redesign/components/ui) (31 fichiers) | configuration | Boutons, cartes, menus : bibliothèque de composants | toute l'interface | connaître | nom |
| [`frontend/smartmunicipality-ai-redesign/components/landing/*`](../../frontend/smartmunicipality-ai-redesign/components/landing) (10 fichiers)<br>[`frontend/smartmunicipality-ai-redesign/components/brand/*`](../../frontend/smartmunicipality-ai-redesign/components/brand)<br>[`frontend/smartmunicipality-ai-redesign/components/shared/*`](../../frontend/smartmunicipality-ai-redesign/components/shared) (4 fichiers) | configuration | Page d'accueil, logo, éléments communs | `app/` | connaître | index |
| [`frontend/smartmunicipality-ai-redesign/public/*`](../../frontend/smartmunicipality-ai-redesign/public) (9 fichiers) | artefact | Icônes et images de remplacement | interface | connaître | nom |
| [`frontend/smartmunicipality-ai-redesign/package.json`](../../frontend/smartmunicipality-ai-redesign/package.json) | configuration | Dépendances et commandes | npm | connaître | lu |
| [`frontend/smartmunicipality-ai-redesign/package-lock.json`](../../frontend/smartmunicipality-ai-redesign/package-lock.json)<br>[`frontend/smartmunicipality-ai-redesign/tsconfig.json`](../../frontend/smartmunicipality-ai-redesign/tsconfig.json)<br>[`frontend/smartmunicipality-ai-redesign/eslint.config.mjs`](../../frontend/smartmunicipality-ai-redesign/eslint.config.mjs)<br>[`frontend/smartmunicipality-ai-redesign/postcss.config.mjs`](../../frontend/smartmunicipality-ai-redesign/postcss.config.mjs)<br>[`frontend/smartmunicipality-ai-redesign/vitest.config.mts`](../../frontend/smartmunicipality-ai-redesign/vitest.config.mts)<br>[`frontend/smartmunicipality-ai-redesign/components.json`](../../frontend/smartmunicipality-ai-redesign/components.json)<br>[`frontend/smartmunicipality-ai-redesign/.env.example`](../../frontend/smartmunicipality-ai-redesign/.env.example)<br>[`frontend/smartmunicipality-ai-redesign/.dockerignore`](../../frontend/smartmunicipality-ai-redesign/.dockerignore)<br>[`frontend/smartmunicipality-ai-redesign/.gitignore`](../../frontend/smartmunicipality-ai-redesign/.gitignore) | configuration | Réglages d'outils | npm, Next.js | connaître | nom |
