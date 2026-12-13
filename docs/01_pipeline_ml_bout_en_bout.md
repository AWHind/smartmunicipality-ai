# 01 — Pipeline de Machine Learning de bout en bout

Objectif du modèle : **segmentation sémantique** de photos de chaussée en trois classes,
`background` (fond), `crack` (fissure) et `pothole` (nid-de-poule) — chaque pixel reçoit une
classe (`configs/dataset.yaml`, clé `classes`).

## 1. Vue d'ensemble

```mermaid
flowchart TD
  subgraph DATA["Données (DVC)"]
    RAW[(data/ — Pothole Mix v2<br/>data.dvc)]
  end
  subgraph PREP["Préparation — src/data"]
    AUD["audit.py<br/>inventaire, masques, EXIF, quasi-doublons"]
    PRE["prepare.py<br/>masques → indices de classe + manifest.csv"]
    LEAK["leakage.py<br/>drapeaux de risque de fuite"]
    DS["dataset.py<br/>SegDataset (prétraitement, augmentation)"]
  end
  subgraph TRAIN["Entraînement — Colab GPU"]
    RUN["run_all.py → train.py<br/>R1, R2, R3, R4"]
    ML[(MLflow tracking<br/>sqlite)]
    CK[(best.pt ×4<br/>models/checkpoints.dvc)]
  end
  subgraph EVAL["Évaluation"]
    VAL["Sélection sur la VALIDATION<br/>best_val_miou_fg → R1"]
    TEST["test.py — Test set<br/>une seule fois, sans MLflow"]
  end
  subgraph DEPLOY["Passage au service"]
    EXP["export_onnx.py<br/>ONNX opset 17 + parité"]
    FIX["onnx_fix_output_shape.py<br/>annotation de sortie"]
    BEN["benchmark.py<br/>PyTorch vs ORT (CPU)"]
    QUA["quantize_onnx.py + compare_quantized.py<br/>INT8"]
    REG["register_onnx_mlflow.py<br/>Model Registry"]
    ONNX[(models/onnx/*.onnx.dvc)]
    API["backend/app — FastAPI + ONNX Runtime"]
  end
  RAW --> AUD --> PRE --> LEAK
  PRE --> DS --> RUN
  RUN -->|paramètres, métriques, figures| ML
  RUN -->|poids| CK
  CK --> VAL --> TEST
  VAL --> EXP --> FIX --> BEN
  FIX --> QUA
  FIX --> ONNX
  QUA --> ONNX
  FIX --> REG
  QUA --> REG
  ONNX --> API
```

Ce schéma montre l'ensemble du travail réalisé. Son chemin principal est aussi décrit par un
**pipeline DVC** (`dvc.yaml`, § 1 bis). Les autres étapes (audit, contrôle de fuite, comparaison R1 à
R4, test final, quantification, benchmark, Registry) restent lancées par des commandes documentées,
une par module.

## 1 bis. Le pipeline DVC

```mermaid
flowchart LR
  D[(data.dvc)] --> P["prepare 🔒<br/>src.data.prepare"]
  P --> T["train 🔒<br/>src.pipeline.train_stage"]
  P --> E["evaluate<br/>src.pipeline.evaluate_stage"]
  P --> X["export_onnx<br/>src.pipeline.export_stage"]
  T --> E
  T --> X
  E --> M["reports/pipeline/metrics.json"]
  X --> O["models/pipeline/model.onnx<br/>reports/pipeline/parity.json"]
```

🔒 = stage gelé (`frozen: true`) : `dvc repro` ne l'exécute jamais, même avec `--force`.

| Stage | Rôle | Sortie | Comment la sortie actuelle a été obtenue |
|---|---|---|---|
| `prepare` | masques en indices de classe, manifeste, statistiques | `artifacts/processed/` (4 342 fichiers, 25 Mo) | **copie** de `data/processed` ; seuls les chemins de masques du manifeste changent. `prepare.py` n'a pas été relancé |
| `train` | modèle R1 | `models/pipeline/best.pt` (98 Mo) | **copie** du checkpoint R1 déjà entraîné. Aucun entraînement |
| `evaluate` | métriques sur la validation | `reports/pipeline/metrics.json` | stage **exécuté** sur CPU (8 min) |
| `export_onnx` | export FP32, correction de forme, parité | `models/pipeline/model.onnx` (98 Mo), `reports/pipeline/parity.json` | stage **exécuté** sur CPU (moins de 2 min) |

Les sorties copiées ont été enregistrées dans `dvc.lock` avec `dvc commit`, qui calcule les empreintes
sans exécuter la commande du stage.

**Résultats**

- `evaluate` : **496 images de validation**, mIoU hors fond **0,5412** (fissure 0,4594 ; nid-de-poule
  0,6230), Dice 0,6986. C'est exactement la valeur enregistrée dans le checkpoint
  (`val_miou_fg_at_selection`).
- `export_onnx` : parité **conforme** sur 12 images de validation (2 par source).

| Mesure PyTorch / ONNX Runtime | Obtenu | Seuil |
|---|---|---|
| Écart maximal des logits | 9,6·10⁻⁵ | ≤ 10⁻³ |
| Écart moyen des logits | 1,2·10⁻⁶ | ≤ 10⁻⁴ |
| Pixels classés différemment | 0 sur 3 145 728 | accord ≥ 99,5 % par image |

Le modèle produit a la même empreinte que l'ONNX FP32 servi par l'API
(`125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7`). L'API continue de charger
`models/onnx/R1_unet_resnet34_shapefix.onnx`.

**Paramètres** : `params.yaml` reprend `configs/r1_unet_wce_dice.yaml` (seul `data.manifest` change) et
fixe le SHA-256 attendu du checkpoint. `configs/r1` à `r4` restent l'historique des expériences.

**Protections** (`src/pipeline/`)

| Risque | Protection |
|---|---|
| Entraînement accidentel | stage gelé ; l'adaptateur exige aussi `ALLOW_TRAINING=1` et refuse si `best.pt` existe |
| Checkpoint remplacé (DVC l'accepte sans erreur) | SHA-256 vérifié avant de charger le fichier |
| Paramètres différents de ceux du checkpoint | `evaluate` et `export_onnx` s'arrêtent avant tout calcul |
| Utilisation du test | split `val` écrit en dur ; images « val » obligatoirement dans `data/validation/` |
| Écrasement d'un modèle ou d'un rapport | écriture limitée à `models/pipeline/` et `reports/pipeline/`, refus si le fichier existe |

**Réentraîner** demanderait de retirer `frozen: true` du stage `train` dans `dvc.yaml`, de mettre
`best.pt` de côté, de définir `ALLOW_TRAINING=1`, de disposer d'un GPU, puis de reporter la nouvelle
empreinte dans `params.yaml`. Ce parcours n'a été testé qu'avec des doublures. Éviter `dvc unfreeze` :
la commande reformate tout `dvc.yaml`.

Le **test final** (§ 6) est volontairement hors pipeline, car il est à usage unique.

## 2. Les données

- **Jeu** : Pothole Mix, version 2 (DOI 10.17632/kfth5g2xk3.2), versionné par DVC (`data.dvc` :
  13 024 fichiers, 3 929 687 990 octets, empreinte `efebef2d85152157d12e2283f78866b9.dir`).
- **Splits fournis par le jeu** (`reports/data_audit.json`) :

| Split | Paires image / masque | Images sans masque | Remarque |
|---|---|---|---|
| train | 3 340 | 0 | 353 images en niveaux de gris, 4 masques sans premier plan |
| validation | 496 | 0 | 4 images en niveaux de gris |
| test | 504 | 0 | utilisé **une seule fois** (§ 6) |

- **Sources** (sous-jeux) : `cnr-road-dataset`, `crack500`, `cracks-and-potholes-in-road`,
  `edmcrack600`, `gaps384`, `pothole600` (`configs/dataset.yaml`, clé `sources`). Leur part varie
  fortement selon le split (par exemple, en validation : 200 images de
  `cracks-and-potholes-in-road`, 2 de `cnr-road-dataset` — `reports/leakage_summary.json`).
- **Licence** : non commerciale avec attribution ; aucune image n'est publiée dans le dépôt.

## 3. Étape A — Audit et préparation (`src/data/`)

| Étape | Script et commande | Entrées | Sorties | Garde-fous |
|---|---|---|---|---|
| Inventaire et audit | `python -m src.data.audit inventory / masks / check / overlays / duplicates` | `data/` | `reports/data_audit.json`, `reports/near_duplicates*.{csv,json}`, `reports/figures/` (ignoré par Git) | n'écrit jamais dans `data/` |
| Conversion des masques | `python -m src.data.prepare --config configs/dataset.yaml` | masques bruts | masques en indices de classe + `data/processed/manifest.csv` (sous DVC) | — |
| Risque de fuite train → val/test | `python -m src.data.leakage --config configs/dataset.yaml` | noms de fichiers | `reports/val_risk_flags.csv`, `reports/test_risk_flags.csv` (non publié), `reports/leakage_summary.json` | seuils fixés le 22/11/2026, **avant** toute évaluation sur le test |
| Chargement pour PyTorch | `src/data/dataset.py` (`SegDataset`) | `manifest.csv` | tenseurs | lit uniquement le split demandé |

**Pourquoi un contrôle de fuite ?** Certaines sources contiennent des images voisines (même route,
quelques secondes d'écart) réparties entre train et test. `leakage.py` les signale selon des règles
propres à chaque source (`crack500` : prise de vue à ≤ 60 s ; `edmcrack600` : numéro à ≤ 3 ;
`cracks-and-potholes-in-road` : même segment à ≤ 10 images). Ces drapeaux ne modifient pas les
splits : ils définissent des **périmètres d'évaluation secondaires** (`low_risk`, `no_near_dup`,
§ 6). En validation, 99 des 496 images sont signalées.

**Prétraitement** (`src/data/dataset.py`, identique pour train, validation, test et export) :
lecture PIL en RGB **sans** correction d'orientation EXIF → redimensionnement 512 × 512
(bilinéaire pour l'image, plus proche voisin pour le masque) → normalisation ImageNet → tenseur.
**Augmentation** (train uniquement) : retournement horizontal (p = 0,5), transformation affine
(échelle 0,85–1,15, rotation ±10°, p = 0,5), luminosité / contraste aléatoires (p = 0,5).

## 4. Étape B — Entraînement (`src/models/train.py`, `run_all.py`)

- **Modèles** : `segmentation-models-pytorch` (`src/models/architecture.py`), encodeur pré-entraîné
  sur ImageNet ; U-Net ou DeepLabV3+.
- **Optimisation** : AdamW (lr 3·10⁻⁴, weight decay 10⁻⁴), taux d'apprentissage en cosinus sur
  30 époques, précision mixte (AMP) avec perte calculée en float32, lots de 8 images, graine 42.
- **Perte** (`SegLoss`) : `ce` (entropie croisée), `dice` (Dice multiclasse) ou `ce_dice`
  (somme des deux). Les **poids de classe** de l'entropie croisée valent 1/√fréquence, normalisés
  à une moyenne de 1, calculés **sur le train uniquement** (`class_stats.json`).
- **Meilleur modèle et arrêt** : `best.pt` est réécrit à chaque progression du **mIoU de
  validation hors fond** ; arrêt anticipé après 8 époques sans progrès (`patience`).
- **Reprise** : `last.pt` contient l'état complet (optimiseur, scheduler, scaler) pour reprendre
  une session Colab interrompue ; `run_all.py` ne relance que les configurations incomplètes,
  chacune dans un processus séparé.
- **Où ?** Sur Google Colab (GPU), via `notebooks/colab_train.ipynb`. D'après
  `reports/final_test/report.md` (§ 6), R3 (époques 21–30) et R4 ont été entraînés sur Kaggle.
- **Traçabilité** : chaque run est enregistré dans MLflow (voir [05](05_dvc_et_mlflow.md)).

Les quatre configurations comparées sont décrites dans [03 — Expériences R1 à R4](03_experiences_R1_R4.md).

## 5. Étape C — Sélection du modèle (validation)

Le critère est fixé dans le code : **mIoU de validation hors fond** (`best_val_miou_fg`), enregistré
dans chaque `best.pt`. La sélection a été écrite **avant** toute inférence sur le test
(`reports/final_test/selection_by_validation.json`, clé `written_before_test_inference: true`) :
R1 = 0,5412 ; R2 = 0,5190 ; R4 = 0,5134 ; R3 = 0,4569 → **R1 retenu**.

> ⚠️ **Absent du dépôt** : les sorties d'évaluation de chaque run sur la validation
> (`reports/eval/<run>/val/`) et les comparaisons (`reports/comparison/`) produites par
> `evaluate.py` et `compare.py` sur Colab ne sont pas dans le dépôt. Les valeurs ci-dessus
> proviennent de `selection_by_validation.json` et ont été **recalculées** lors de l'évaluation
> finale (`reports/final_test/val_check.json` : écart ≤ 2,6·10⁻⁷). Pour R1, le détail par classe et par
> source est désormais produit par le stage `evaluate` (`reports/pipeline/metrics.json`).

## 6. Étape D — Évaluation finale sur le test (`src/models/test.py`)

Script exécuté **une seule fois**, après le gel des choix (`reports/final_test_ledger.csv`).
Protections inscrites dans le code : MLflow bloqué à l'import, empreintes SHA-256 des quatre
`best.pt` vérifiées avant chargement, recalcul préalable du mIoU de **validation** de chaque modèle,
dossier de sortie neuf obligatoire.

- **Périmètres** : `all` (504 images, principal), `low_risk` (387 images non signalées par
  `leakage.py`), `no_near_dup` (353 : `low_risk` sans quasi-doublons).
- **Statistiques** : bootstrap **apparié** (B = 10 000, graine 20261124), stratifié par source ;
  IC à 95 % ; différences par paire avec correction de Holm.
- Les résultats et leur interprétation sont dans [03](03_experiences_R1_R4.md) (§ 5).

## 7. Étape E — Du modèle PyTorch au service

Résumé (détails dans [04](04_pytorch_vers_onnx.md)) :

1. `export_onnx.py` : export ONNX (opset 17) du `best.pt` de R1, parité PyTorch / ONNX Runtime.
2. `onnx_fix_output_shape.py` : correction de la seule **annotation** de forme de sortie.
3. `benchmark.py` : latence CPU PyTorch FP32 face à ONNX Runtime FP32.
4. `quantize_onnx.py` puis `compare_quantized.py` : variante INT8 et comparaison avec FP32.
5. `register_onnx_mlflow.py` : enregistrement des deux variantes dans le Model Registry.
6. `backend/app/` : l'API charge `models/onnx/R1_unet_resnet34_shapefix.onnx` (FP32 par défaut,
   `MODEL_VARIANT=int8` en option) et **vérifie son SHA-256** avant de le charger.

## 8. Métriques (`src/models/metrics.py`)

- Calculées à partir d'une **matrice de confusion cumulée sur tous les pixels** du jeu évalué
  (pas une moyenne d'images), convention `conf[vrai, prédit]`.
- **mIoU « fg »** (indicateur principal) : moyenne de l'IoU de `crack` et de `pothole`, fond exclu
  — le fond occupe la grande majorité des pixels et rendrait l'indicateur trop optimiste.
- **Dice** = F1 au niveau pixel : 2TP / (2TP + FP + FN).
- Métriques calculées à la résolution d'entraînement (512 × 512).

## 9. Reproductibilité : ce qui est garanti et ce qui ne l'est pas

| Élément | État |
|---|---|
| Code, configurations, rapports | versionnés dans Git |
| Données, checkpoints, ONNX | versionnés par DVC ; remotes **privés** (voir [05](05_dvc_et_mlflow.md)) |
| Graines | fixées (entraînement 42, bootstrap 20261124, quantification 20261125) |
| Environnements d'entraînement | Colab et Kaggle, versions de torch / cuDNN différentes (non identiques) |
| Tests automatisés | `tests/` (pipeline, données synthétiques) et `backend/tests/` ; exécutés par la CI |
| Pipeline DVC (`dvc repro`) | `evaluate` et `export_onnx` rejouables sur CPU ; `prepare` rejouable après dégel |
| Entraînement de R1 | **non rejoué** : checkpoint importé ; son commit d'origine (`039eaa4`) n'est plus dans l'historique Git ; un nouvel entraînement demande un GPU et ne garantit pas les mêmes poids |
| Récupération des sorties du pipeline | **validée** dans un nouveau clone sur le même PC, cache DVC vide : fichiers identiques aux originaux (voir [05](05_dvc_et_mlflow.md#test-de-récupération-dans-un-clone)) |
| Récupération sur une autre machine ou avec un autre compte Google Drive | **non validée** |
