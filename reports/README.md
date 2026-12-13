# `reports/` — résultats, audits et preuves

Ce dossier contient les **sorties** des scripts de `src/` : audits des données, évaluation finale,
export et quantification ONNX, ainsi que des rapports de suivi de projet. Ces fichiers sont produits
une fois et ne sont jamais réécrits (les scripts refusent d'écraser un dossier existant). La plupart
des dossiers contiennent un `SHA256SUMS.json` qui permet de vérifier qu'aucun fichier n'a été modifié.

Pour chaque élément : le script qui l'a produit et le **split** utilisé.

## 1. Audit et préparation des données (racine de `reports/`)

| Fichier | Produit par | Split | Contenu |
|---|---|---|---|
| `data_audit.json` | `src/data/audit.py` | train, val, test (comptages) | paires image / masque, images en niveaux de gris, masques vides, rotations EXIF, par split et par source |
| `near_duplicates.csv`, `near_duplicates_summary.json` | `src/data/audit.py duplicates` | val et test face au train | paires d'images quasi identiques (dHash ≤ 4) |
| `leakage_summary.json` | `src/data/leakage.py` | val, test | seuils des règles de fuite et nombre d'images signalées par source |
| `val_risk_flags.csv` | `src/data/leakage.py` | val | images de validation signalées (99 / 496) |
| `final_test_ledger.csv` | `src/models/test.py` | test | registre des évaluations sur le test (une seule exécution) |

## 2. Évaluation finale (`final_test/`) — produite par `src/models/test.py`

Exécutée **une seule fois**, sur le Test set (504 images), après le gel des choix.

| Fichier | Contenu |
|---|---|
| `report.md` | **rapport lisible** : choix sur la validation, résultats par périmètre, par source, différences appariées, analyse, limites |
| `selection_by_validation.json` | choix du modèle (R1) d'après la validation, écrit **avant** l'inférence sur le test |
| `val_check.json` | mIoU de validation recalculé pour R1 à R4 face à la valeur enregistrée (contrôle du prétraitement) |
| `metrics_R1.json` … `metrics_R4.json` | métriques complètes par modèle et par périmètre |
| `summary_global.csv`, `summary_by_source.csv` | tableaux de synthèse |
| `bootstrap_method.json`, `bootstrap_ci.csv`, `bootstrap_paired_differences.csv` | méthode et résultats du bootstrap apparié (B = 10 000) |
| `bootstrap_samples_all.npz` | tirages bootstrap (valeurs numériques) |
| `per_image_metrics.csv`, `per_image_confusion.csv`, `per_image_confusion.npz` | résultats par image (identifiants d'images, aucun pixel) |
| `latency.json` | latence CPU des 4 modèles (batch 1) |
| `SHA256SUMS.json` | empreintes des fichiers produits |

> ⚠️ **Non publiés** (présents seulement sur le poste, ignorés par Git) : `final_test/figures/`
> (figures issues du Test set), `final_test/test_images_perimeters.csv` et `test_risk_flags.csv`
> (listes de noms d'images du Test), `final_test/run_info.json` (chemins locaux). `SHA256SUMS.json`
> peut donc citer des fichiers absents du dépôt.

## 3. Passage à ONNX

| Dossier | Produit par | Split | Contenu principal |
|---|---|---|---|
| `onnx_r1/` | `src/models/export_onnx.py` | validation (12 images) + entrées synthétiques | `export_report.md`, `parity_metrics.json`, `benchmark.json`, 2 figures (histogramme des écarts de logits ; masques prédits PyTorch / ONNX) |
| `onnx_r1_shapefix/` | `src/models/onnx_fix_output_shape.py` | validation (12 images) | `shapefix_report.md` : preuve que seule l'annotation de sortie change ; `parity_metrics.json` |
| `onnx_r1_benchmark_ac/` | `src/models/benchmark.py` | 1 image de validation | `benchmark_report.md`, latences brutes, boîte à moustaches ; mesures sur secteur |
| `quantization_r1/` | `src/models/quantize_onnx.py` puis `compare_quantized.py` | validation : 65 images de calibration / 431 d'évaluation | `quantization_report.md`, métriques FP32 / INT8, listes d'images, comparaison par image, 4 figures |

Toutes les figures versionnées ici montrent des **courbes ou des masques prédits**, jamais une photo
du jeu de données. Synthèse : [`docs/04_pytorch_vers_onnx.md`](../docs/04_pytorch_vers_onnx.md).

> Non publié : `quantization_r1/exp1_attempt2/` et `quantization_r1/quantize.log` (journaux
> d'exécution contenant des chemins locaux).

## 4. Versionnement (`dvc_audit/`)

`dvc_audit_report.md`, `dvc_audit_inventory.json` : audit **en lecture seule** de DVC avant le
versionnement des modèles (24/11/2026) — configuration, cache, remotes, taille et empreinte de chaque
modèle et checkpoint. Il décrit l'état **avant** l'ajout de `models/checkpoints.dvc` et des deux
`*.onnx.dvc` ; l'état actuel est résumé dans [`docs/05_dvc_et_mlflow.md`](../docs/05_dvc_et_mlflow.md).

## 5. Suivi du projet (audits, plans, intégration)

Ces documents décrivent l'avancement du projet, pas des expériences de Machine Learning :

| Fichier | Sujet |
|---|---|
| `project_structure_audit/project_structure_audit.md`, `global_structure_audit.md` | audits de structure du dépôt |
| `project_structure_audit/organization_plan.md`, `remaining_work_plan.md` | plans d'organisation et travaux restants |
| `project_structure_audit/T3_mlflow_registry_report.md` (+ `T3_registry_verification.json`) | enregistrement des ONNX dans le Model Registry MLflow |
| `project_structure_audit/T4_docker_backend_report.md` (+ `T4_docker_validation.json`) | conteneurisation de l'API |
| `project_structure_audit/T5_frontend_migration_report.md` | intégration du frontend avec l'API |
| `project_conformity_audit/conformity_audit.md` | conformité au cahier des charges (état au 24/11/2026) |

> Ces audits sont **datés** : ils décrivent l'état du projet à leur date. Par exemple,
> `conformity_audit.md` signale des éléments absents (Docker, API, CI) qui ont été réalisés depuis.

## 6. Éléments absents du dépôt

> ⚠️ `reports/eval/<run>/<split>/` (sorties de `src/models/evaluate.py`) et `reports/comparison/`
> (sorties de `src/models/compare.py`), produits sur Colab pendant l'entraînement, **ne sont pas dans
> le dépôt**. Les résultats de validation de R1 à R4 sont néanmoins disponibles dans
> `final_test/selection_by_validation.json` et `final_test/val_check.json`.

> `reports/figures/` (superpositions et quasi-doublons produits par `audit.py`) contient des
> **images du jeu de données** : il reste **local** et ignoré par Git, pour respecter la licence.
