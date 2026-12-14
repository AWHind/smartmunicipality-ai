# 04 — De PyTorch à ONNX : FP32 et INT8

Sources : `src/models/export_onnx.py`, `onnx_fix_output_shape.py`, `benchmark.py`,
`quantize_onnx.py`, `compare_quantized.py`, `register_onnx_mlflow.py`, `backend/app/inference.py`
et `backend/app/config.py` ; rapports `reports/onnx_r1/`, `reports/onnx_r1_shapefix/`,
`reports/onnx_r1_benchmark_ac/`, `reports/quantization_r1/`,
`reports/project_structure_audit/T3_mlflow_registry_report.md`.

## 1. Pourquoi ONNX ?

Le modèle est entraîné avec PyTorch (et `segmentation-models-pytorch`). Pour le service, le projet
utilise **ONNX Runtime sur CPU** :
- l'image Docker de l'API n'embarque **pas** PyTorch (dépendances de `backend/requirements.txt`) ;
- sur le poste de mesure, ONNX Runtime est **1,5 fois plus rapide** que PyTorch à précision égale
  (§ 4) ;
- un fichier ONNX est un artefact unique, identifiable par son empreinte SHA-256.

## 2. Chaîne de transformation

```mermaid
sequenceDiagram
  participant CK as best.pt (R1, PyTorch)
  participant EX as export_onnx.py
  participant FX as onnx_fix_output_shape.py
  participant BN as benchmark.py
  participant QZ as quantize_onnx.py
  participant CQ as compare_quantized.py
  participant RG as register_onnx_mlflow.py
  participant API as API FastAPI
  CK->>EX: SHA-256 vérifié (lecture seule)
  EX->>EX: export opset 17 + parité (synthétique + 12 images de validation)
  EX->>FX: R1_unet_resnet34.onnx (sortie mal annotée)
  FX->>FX: corrige l'annotation, prouve que tout le reste est identique
  FX->>BN: R1_unet_resnet34_shapefix.onnx (FP32 de référence)
  BN->>BN: latence PyTorch FP32 / ONNX Runtime FP32
  FX->>QZ: FP32 corrigé
  QZ->>CQ: R1_unet_resnet34_int8.onnx (QDQ statique)
  CQ->>CQ: FP32 vs INT8 sur 431 images de validation
  FX->>RG: FP32 (alias staging)
  CQ->>RG: INT8 (alias candidate)
  FX->>API: FP32 servi par défaut (SHA vérifié au chargement)
```

## 3. Export et parité (`export_onnx.py` → `reports/onnx_r1/`)

- **Source** : `best.pt` de R1 (époque 15, mIoU val 0,5412, SHA-256 `55ee7570…6957`), lu sans
  modification (empreinte vérifiée avant et après).
- **Export** : opset 17, entrée `input` float32 `[batch, 3, 512, 512]` (NCHW, RGB), sortie
  `logits` `[batch, 3, 512, 512]` ; le masque s'obtient par argmax sur l'axe des classes.
  Versions : torch 2.15.0+cpu, onnx 1.23.2, onnxruntime 1.32.0, smp 0.6.0.
- **Contrôles** : `onnx.checker.check_model(full_check=True)` et chargement par ONNX Runtime : OK.
- **Parité** : seuils de tolérance **fixés dans le code avant l'exécution** (écart absolu maximal
  des logits ≤ 10⁻³, écart moyen ≤ 10⁻⁴, similarité cosinus ≥ 0,999999, accord des pixels ≥ 99,5 %
  par image…). Testée sur 6 entrées synthétiques et sur **12 images de validation** (les deux
  premières de chaque source, règle fixée à l'avance) — jamais sur le test.

| Jeu | Écart absolu max | Écart moyen | Cosinus min | Pixels différents |
|---|---|---|---|---|
| 12 images de validation | 9,584·10⁻⁵ | 1,173·10⁻⁶ | 1,000000000 | **0** |

Les petits écarts viennent de l'ordre des calculs et des noyaux (oneDNN pour PyTorch, MLAS pour
ONNX Runtime) ; ils ne changent aucun pixel du masque prédit. Prétraitement de référence
(numpy / OpenCV) face à `SegDataset` : écart maximal 4,8·10⁻⁷.

## 4. Correction de l'annotation de sortie (`onnx_fix_output_shape.py`)

L'exporteur de torch 2.15 a déclaré la sortie avec une forme erronée,
`['batch', 3, 'batch', 'Convlogits_dim_3']`, alors que la forme réelle est `[batch, 3, 512, 512]`.
Le script écrit un **nouveau** fichier où seule cette déclaration change, et prouve :

- nœuds, poids, entrée et opset identiques octet pour octet ;
- sorties **bit à bit identiques** à celles du fichier d'origine (batch 1 et 2, 12 images de
  validation) ;
- même parité PyTorch / ONNX qu'à l'export.

| Fichier | SHA-256 | Rôle |
|---|---|---|
| `R1_unet_resnet34.onnx` | `5351a541…0b1d` | export d'origine (conservé, non versionné) |
| `R1_unet_resnet34_shapefix.onnx` | `125c50ee…61de7` | **FP32 de référence, servi par l'API** |

## 5. Benchmark CPU (`benchmark.py` → `reports/onnx_r1_benchmark_ac/`)

Conditions : portable Intel Core i7-1255U, **sur secteur** (vérifié 7 fois), 10 threads pour les
deux moteurs, même image de validation prétraitée, 20 passes de chauffe puis 5 tours alternés de
20 mesures ; modèle seul (sans lecture d'image, prétraitement ni argmax).

| Moteur | Moyenne (ms) | Médiane (ms) | p95 (ms) | FPS (moyenne) |
|---|---|---|---|---|
| PyTorch FP32 | 440,4 | 436,7 | 527,9 | 2,27 |
| ONNX Runtime FP32 | 294,6 | 295,5 | 329,3 | 3,39 |

Rapport PyTorch / ONNX Runtime : **1,50** (moyennes). Limites notées dans le rapport : un seul
poste, processus d'arrière-plan actifs ; la latence de l'API ajoute lecture, prétraitement et
post-traitement.

## 6. Quantification INT8 (`quantize_onnx.py`, `compare_quantized.py` → `reports/quantization_r1/`)

- **Méthode** : quantification **statique** ONNX Runtime au format QDQ ; activations en `QUInt8`,
  poids en `QInt8` par canal ; calibration MinMax ; configuration fixée avant l'exécution.
- **Données** : la **validation** uniquement, séparée de façon reproductible (graine 20261125) en
  **65 images de calibration** et **431 images d'évaluation** disjointes.
- **Une première tentative a échoué** (aucune donnée collectée par le calibreur avec l'option
  `CalibMaxIntermediateOutputs`) ; la seconde, sans cette option, a produit le modèle. Les deux
  sont consignées dans le rapport.

| Mesure (431 images de validation) | ONNX FP32 | ONNX INT8 | Écart |
|---|---|---|---|
| mIoU hors fond | 0,5355 | 0,5322 | −0,0033 |
| Rappel hors fond | 0,7531 | 0,7329 | −0,0202 |
| IoU fissure | 0,4629 | 0,4697 | +0,0068 |
| IoU nid-de-poule | 0,6080 | 0,5946 | −0,0134 |
| Taille | 97,7 Mo | 24,7 Mo | ÷ 3,96 |
| Latence moyenne | 401,4 ms | 274,0 ms | −127,4 ms |
| Accord des pixels | — | 99,865 % | — |

**Critères fixés avant l'exécution**, tous respectés : perte de mIoU ≤ 0,01 ; accord des pixels
≥ 0,99 ; gain de latence ≥ × 1,1 → INT8 est un **candidat**.

Limite importante (rapport) : ces images de validation ont déjà servi à sélectionner R1 et à
l'arrêt anticipé ; les valeurs **absolues** sont donc optimistes. Seule la **comparaison**
FP32 / INT8 sur les mêmes images est interprétable.

## 7. Quelle variante est servie, et pourquoi

| Variante | Fichier | Registry (alias) | Usage dans l'API |
|---|---|---|---|
| **FP32** | `R1_unet_resnet34_shapefix.onnx` | `SmartMunicipality-R1-ONNX-FP32` : `candidate`, `staging`, `production` | **par défaut** |
| INT8 | `R1_unet_resnet34_int8.onnx` | `SmartMunicipality-R1-ONNX-INT8` : `candidate` | `MODEL_VARIANT=int8` |

Justification enregistrée (rapport T3, § 7) : le FP32 est **numériquement équivalent** au modèle
sélectionné sur la validation (0 pixel différent) ; l'INT8 reste une alternative explicite, au
prix d'une petite perte (mIoU −0,0033, rappel −0,020).

> L'alias `production` a été posé sur le FP32 (v1) le 14/12/2026, sur décision du porteur du projet
> (le rapport T3, § 11, la lui laissait). Il désigne le modèle choisi ; il ne déploie rien.

## 8. Intégration dans l'API (`backend/app/`)

- `config.py` associe chaque variante à son fichier et à son **SHA-256 attendu** ; l'API refuse de
  charger un fichier dont l'empreinte diffère (elle démarre alors en mode dégradé, `/health` le
  signale).
- `inference.py` reproduit le prétraitement de l'entraînement (512 × 512, normalisation ImageNet)
  puis l'argmax.
- **Différence volontaire** avec l'entraînement : l'API **applique** l'orientation EXIF de la photo,
  pour que le masque corresponde à l'image telle qu'elle s'affiche dans le navigateur ;
  l'entraînement lisait les images **sans** cette correction. D'après `reports/data_audit.json`,
  155 images de train et 35 de validation (toutes de `crack500`) portent une rotation EXIF.
