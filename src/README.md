# `src/` — code du pipeline de Machine Learning

Toutes les commandes se lancent **depuis la racine du dépôt**, sous la forme
`python -m src.<paquet>.<module> …`. Le contexte général est décrit dans
[`docs/01_pipeline_ml_bout_en_bout.md`](../docs/01_pipeline_ml_bout_en_bout.md).

## Organisation

```
src/
├── data/      audit, préparation des masques, contrôle des fuites, Dataset PyTorch
├── models/    architectures, entraînement, évaluation, export ONNX, quantification, registre
├── pipeline/  adaptateurs appelés par dvc.yaml
├── flows/     flows Prefect : ingestion, pipeline, drift, réentraînement
├── monitoring/  détection de drift, données de référence, rapport Evidently
└── utils/     configuration, traçabilité (commit Git, MLflow), visualisations
```

## Modules

### `src/data/`

| Module | Rôle | Commande | Sorties |
|---|---|---|---|
| `audit.py` | Inventaire du jeu, contrôle des masques, superpositions, quasi-doublons (dHash) | `python -m src.data.audit inventory\|masks\|check\|overlays\|duplicates …` | `reports/data_audit.json`, `reports/near_duplicates*`, `reports/figures/` (ignoré) |
| `prepare.py` | Conversion des masques bruts en indices de classe ; manifeste | `python -m src.data.prepare --config configs/dataset.yaml` | `data/processed/` (masques, `manifest.csv`) |
| `leakage.py` | Drapeaux de risque de fuite train → val/test (règles sur les noms de fichiers) | `python -m src.data.leakage --config configs/dataset.yaml` | `reports/val_risk_flags.csv`, `reports/test_risk_flags.csv`, `reports/leakage_summary.json` |
| `dataset.py` | `SegDataset` : lecture du manifeste, prétraitement (512 × 512, ImageNet), augmentation | (bibliothèque) | — |

### `src/models/`

| Module | Rôle | Commande type | Sorties |
|---|---|---|---|
| `architecture.py` | `build_model(arch, encoder, …)` : U-Net ou DeepLabV3+ (segmentation-models-pytorch) | (bibliothèque) | — |
| `metrics.py` | Métriques à partir de la matrice de confusion cumulée (IoU, Dice, mIoU hors fond) | (bibliothèque) | — |
| `train.py` | Entraînement d'une configuration, suivi MLflow, reprise après interruption | `python -m src.models.train --config configs/r1_unet_wce_dice.yaml` | `runs/<run>/` (`best.pt`, `last.pt`, `history.json`…) + MLflow |
| `run_all.py` | Enchaîne R1 → R4 sur Colab, ne reprend que l'incomplet | `python -m src.models.run_all --backup <Drive> [--status\|--evaluate]` | runs sur Drive |
| `evaluate.py` | Évaluation d'un run (validation ; test seulement avec `--final`) | `python -m src.models.evaluate --run-dir runs/<run> --split val` | `reports/eval/<run>/<split>/` ⚠️ absent du dépôt |
| `compare.py` | Agrège des évaluations existantes en tableaux et figures | `python -m src.models.compare --split … --eval …` | `reports/comparison/<nom>/` ⚠️ absent du dépôt |
| `test.py` | **Évaluation finale** R1–R4 sur le Test set, une seule fois, sans MLflow | `python -m src.models.test [--dry-run]` | `reports/final_test/` |
| `export_onnx.py` | Export ONNX (opset 17) + parité PyTorch / ONNX Runtime + benchmark | `python -m src.models.export_onnx --checkpoint <best.pt> --sha256 <sha> --model-id R1` | `models/onnx/R1_unet_resnet34.onnx`, `reports/onnx_r1/` |
| `onnx_fix_output_shape.py` | Corrige uniquement l'annotation de forme de sortie | `python -m src.models.onnx_fix_output_shape --sha256 <sha>` | `R1_unet_resnet34_shapefix.onnx`, `reports/onnx_r1_shapefix/` |
| `benchmark.py` | Latence CPU PyTorch FP32 vs ONNX Runtime FP32 (sur secteur) | `python -m src.models.benchmark --checkpoint … --onnx …` | `reports/onnx_r1_benchmark_ac/` |
| `quantize_onnx.py` | Quantification statique INT8 (QDQ), calibration sur la validation | `python -m src.models.quantize_onnx --src-sha256 <sha>` | `R1_unet_resnet34_int8.onnx`, `reports/quantization_r1/` |
| `compare_quantized.py` | Comparaison FP32 / INT8 sur les mêmes images de validation | `python -m src.models.compare_quantized --fp32-sha256 … --int8-sha256 …` | `reports/quantization_r1/` |
| `register_onnx_mlflow.py` | Enregistre FP32 et INT8 dans le Model Registry MLflow | `python -m src.models.register_onnx_mlflow plan\|apply\|verify` | base MLflow (expérience de déploiement) |
| `promote.py` | Pose ou retire l'alias `production` dans le Registry, après contrôles ; simulation sans `--apply` | `python -m src.models.promote status\|promote\|rollback` | alias et tags MLflow |

### `src/monitoring/`

| Module | Rôle | Commande | Sorties |
|---|---|---|---|
| `drift.py` | Lecture du journal de l'API, tests de Kolmogorov-Smirnov, verdict | (bibliothèque, appelée par `src/flows/drift.py`) | — |
| `reference.py` | Mesures de référence sur la validation, avec le modèle servi | `python -m src.monitoring.reference --out <csv>` | `monitoring/drift/reference.csv` |
| `evidently_report.py` | Rapport visuel ; s'exécute dans un environnement séparé (`requirements-evidently.txt`) | appelé par le flow si `EVIDENTLY_PYTHON` est défini | `latest.html` |

### `src/utils/`

| Module | Rôle |
|---|---|
| `config.py` | `load_yaml()`, `flatten()` (paramètres MLflow), `git_commit()` (commit courant), `dvc_data_md5()` (version DVC des données, liée à chaque run), `setup_mlflow()` (URI `sqlite:///mlflow/mlflow.db`) |
| `visualize.py` | Superpositions de masques, grilles, courbes, matrices de confusion |

## Dépendances entre modules

```mermaid
flowchart LR
  cfg[utils/config] --> prepare[data/prepare]
  prepare --> audit[data/audit]
  prepare --> leakage[data/leakage]
  dataset[data/dataset] --> train[models/train]
  arch[models/architecture] --> train
  metrics[models/metrics] --> train
  runall[models/run_all] --> train
  dataset --> evaluate[models/evaluate]
  arch --> evaluate
  metrics --> evaluate
  evaluate --> compare[models/compare]
  compare --> test[models/test]
  evaluate --> test
  evaluate --> export[models/export_onnx]
  export --> fix[models/onnx_fix_output_shape]
  export --> bench[models/benchmark]
  export --> quant[models/quantize_onnx]
  bench --> cq[models/compare_quantized]
  export --> cq
  viz[utils/visualize] --> train & evaluate & compare & test
```

(Relevé à partir des imports `from src…` de chaque module ; `register_onnx_mlflow.py` n'importe
aucun autre module de `src/`.)

## Tests correspondants (`tests/`, données synthétiques)

| Test | Modules couverts |
|---|---|
| `test_dataset.py` | `data/dataset` |
| `test_leakage.py` | `data/leakage` |
| `test_metrics.py` | `models/metrics` |
| `test_models.py` | `models/architecture`, `models/train` |
| `test_pipeline.py` | orchestration des runs (**sans apprentissage**), reprise, évaluation, comparaison et export sur un mini-projet synthétique |
| `test_no_training.py` | garde-fou : aucun test n'entraîne de modèle |
| `test_run_all.py` | `models/run_all` |
| `test_flows.py` | `flows/` (tous les flows, sans apprentissage) |
| `test_drift.py` | `monitoring/` |
| `test_promote.py` | `models/promote` |
| `test_deploy.py` | `deploy/deploy.py` |
| `test_final_test.py` | `models/test` sur données **synthétiques** (jamais le vrai Test set) |

`tests/conftest.py` construit un mini-projet temporaire : aucun test ne lit `data/`.

## Points d'attention

- **`src/models/test.py` n'est pas un fichier de tests** : c'est le script d'**évaluation finale**
  sur le Test set. Il est appelé par `tests/test_final_test.py`, par le notebook Colab et cité dans
  les rapports ; il n'est donc pas renommé.
- **`evaluate.py` contient aussi un export ONNX et un enregistrement MLflow** (`--export`,
  `--alias`, `--promote`) : c'est un chemin antérieur. L'export et l'enregistrement utilisés en
  pratique sont `export_onnx.py` et `register_onnx_mlflow.py` (le rapport T3 explique pourquoi :
  `register()` d'`evaluate.py` rouvrirait le run d'entraînement de R1).
- **Le Test set n'est jamais chargé** par `train.py`, `export_onnx.py`, `benchmark.py`,
  `quantize_onnx.py` ni `compare_quantized.py` (garde-fous écrits dans leurs docstrings) ;
  seul `test.py` l'utilise, une fois.
