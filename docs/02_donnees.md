# 02 — Données : exploration, préparation et versionnement

## Exploration (EDA)

Le notebook exécuté [`notebooks/01_eda.ipynb`](../notebooks/01_eda.ipynb) analyse la composition du jeu, le
déséquilibre des classes, les dimensions, l'éclairage, les anomalies et les fuites entre splits. Il n'affiche
aucune image (licence non commerciale) et n'ouvre jamais les images du Test.

| Constat | Décision |
|---|---|
| 4 340 paires, 6 sources, splits de composition différente | métriques globales **et** par source |
| Moins de 2,5 % de pixels de défauts | mIoU hors fond, perte WCE pondérée + Dice |
| Tailles de 0,16 à 12 mégapixels | redimensionnement en 512 × 512 |
| 99 images de validation sur 496 proches d'une image d'entraînement | risque mesuré et publié |

Les audits détaillés restent dans [`reports/`](../reports/README.md) (`data_audit.json`, `leakage_summary.json`,
`near_duplicates.csv`).

## Préparation des variables (feature engineering)

En segmentation, les « variables » sont les pixels : il n'y a pas de variables construites à la main.

| Étape | Code | Reproductibilité |
|---|---|---|
| Masques RGB → indices de classe, manifeste, statistiques | `src/data/prepare.py` | déterministe ; stage DVC `prepare`, empreintes dans `dvc.lock` |
| Redimensionnement 512 × 512, normalisation ImageNet | `src/data/dataset.py` | identique à l'entraînement et dans l'API (`backend/app/inference.py`) ; testé |
| Augmentations (retournement, rotation ± 10°, échelle, luminosité) | `src/data/dataset.py` | entraînement seulement ; graine 42 (`params.yaml`) |
| Poids des classes, 1/√fréquence | `src/models/train.py` | calculés sur le **train** uniquement |

Le notebook recompte les pixels des 496 masques de validation préparés et retrouve exactement les valeurs
de l'audit d'origine.

> `prepare` est **gelé** (`frozen: true`) : les données préparées sont celles qui ont servi à R1–R4.

## Versionnement

Données, masques, checkpoints et modèles ONNX sont versionnés par DVC, avec deux remotes Google Drive. Pipeline,
récupération et limites : [05 — DVC et MLflow](05_dvc_et_mlflow.md).

## Notebooks versionnés

| Notebook | Rôle |
|---|---|
| [`01_eda.ipynb`](../notebooks/01_eda.ipynb) | exploration des données, exécuté en local |
| [`colab_train.ipynb`](../notebooks/colab_train.ipynb) | expériences R1–R4 sur GPU Colab (sorties non conservées) |
