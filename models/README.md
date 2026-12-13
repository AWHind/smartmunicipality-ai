# `models/` — checkpoints et modèles ONNX

Les fichiers lourds de ce dossier sont versionnés par **DVC**, pas par Git : Git ne contient que les
fichiers `.dvc` (empreinte et taille) et les métadonnées JSON. Pour les récupérer :

```bash
# Une seule fois par machine : emplacement du remote `models`
dvc remote modify --local models url "<chemin>/dvc-models"

dvc pull models/checkpoints.dvc                               # les 4 best.pt (R1 à R4)
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc       # modèle servi par l'API
dvc pull models/onnx/R1_unet_resnet34_int8.onnx.dvc           # variante INT8
dvc status -R models                                          # contrôle

dvc pull train export_onnx                                    # models/pipeline/
```

Les deux fichiers de `models/pipeline/` sont sur le remote `models`. Leur récupération a été testée avec
succès dans un nouveau clone, avec un cache DVC vide : SHA-256 identiques aux originaux.

> ⚠️ Ce test a été fait sur le même PC, où Google Drive avait très probablement déjà ces fichiers en
> local. Le téléchargement depuis Internet, une autre machine et un autre compte Google Drive restent à
> valider. Détails : [`docs/05_dvc_et_mlflow.md`](../docs/05_dvc_et_mlflow.md#test-de-récupération-dans-un-clone).

> ⚠️ Le remote DVC `models` est un dossier Google Drive privé : `dvc pull` ne fonctionne que sur un
> poste qui y a accès. Les données utilisent un autre remote (`storage`) et se récupèrent avec une
> commande séparée. Procédure complète : [`docs/05_dvc_et_mlflow.md`](../docs/05_dvc_et_mlflow.md).

## Contenu

```
models/
├── checkpoints.dvc                 → checkpoints/ (4 best.pt, 400 839 746 octets)
├── checkpoints/                    (DVC, ignoré par Git)
│   ├── r1_unet_resnet34_wce_dice_20261123-032536/best.pt        ← modèle sélectionné
│   ├── r2_deeplabv3plus_resnet50_wce_dice_20261123-042757/best.pt
│   ├── r3_unet_resnet34_wce_20261123-055437/best.pt
│   └── r4_unet_resnet34_dice_20261123-214352/best.pt
├── pipeline/                       (sorties du pipeline DVC, suivies par dvc.lock)
│   ├── best.pt                     ← copie du checkpoint R1 (stage train, gelé)
│   └── model.onnx                  ← export ONNX FP32 (stage export_onnx)
└── onnx/
    ├── R1_unet_resnet34_shapefix.onnx.dvc   → FP32 de référence (servi par défaut)
    ├── R1_unet_resnet34_int8.onnx.dvc       → INT8 (variante légère)
    ├── R1_onnx_metadata.json                  métadonnées de l'export d'origine
    ├── R1_onnx_shapefix_metadata.json         métadonnées du FP32 corrigé
    └── R1_onnx_shapefix_metadata_portable.json  idem, chemins relatifs au dépôt
```

## Modèles ONNX

| Fichier | Taille | SHA-256 | Versionnement | Rôle |
|---|---|---|---|---|
| `R1_unet_resnet34_shapefix.onnx` | 97 745 474 o | `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7` | DVC | **FP32 de référence**, servi par l'API (`MODEL_VARIANT=fp32`, défaut) |
| `R1_unet_resnet34_int8.onnx` | 24 704 672 o | `a743fe62ae954c026d0ab3492432304baaf1d24eb14b28931f2589d839e4ad5f` | DVC | INT8 QDQ, sélectionnable par `MODEL_VARIANT=int8` |
| `R1_unet_resnet34.onnx` | 97 745 493 o | `5351a54133b4b8f9cab59532c5f3fb4f0b54717f291f50cb1e0791da988e0b1d` | local seulement (ignoré par Git) | export d'origine, annotation de sortie erronée |
| `R1_unet_resnet34_fp32_qpreproc.onnx` | 97 756 305 o | `bb299404…6a6b` | local seulement (ignoré par Git) | intermédiaire du prétraitement de quantification |

(Tailles et empreintes : `reports/onnx_r1/`, `reports/onnx_r1_shapefix/`, `reports/quantization_r1/`
et `reports/dvc_audit/dvc_audit_report.md`.)

Caractéristiques communes : architecture U-Net / ResNet-34 (R1), 24 436 659 paramètres, opset 17,
entrée `input` float32 `[batch, 3, 512, 512]` (RGB, normalisation ImageNet), sortie `logits`
`[batch, 3, 512, 512]` ; masque = argmax sur l'axe des classes (`background`, `crack`, `pothole`).
Leur fabrication est décrite dans [`docs/04_pytorch_vers_onnx.md`](../docs/04_pytorch_vers_onnx.md).

## Sorties du pipeline DVC (`models/pipeline/`)

| Fichier | Taille | SHA-256 | Origine |
|---|---|---|---|
| `best.pt` | 97 922 003 o | `55ee7570aac501e74b5f4d916e66cdb94ac733af801196d541ba54d5dd1c6957` | copie exacte du checkpoint R1 ; **aucun réentraînement** |
| `model.onnx` | 97 745 474 o | `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7` | produit par `dvc repro -s export_onnx` |

`model.onnx` est identique, octet par octet, à `onnx/R1_unet_resnet34_shapefix.onnx`. Sa parité avec
PyTorch est conforme : écart maximal des logits 9,6·10⁻⁵, aucun pixel différent sur 12 images de
validation (`reports/pipeline/parity.json`). L'API n'utilise **pas** ce dossier : elle charge
`models/onnx/`. Détails : [`docs/01_pipeline_ml_bout_en_bout.md`](../docs/01_pipeline_ml_bout_en_bout.md).

## Les trois fichiers de métadonnées

| Fichier | Décrit | Particularité |
|---|---|---|
| `R1_onnx_metadata.json` | l'export d'origine (`5351a541…`) | écrit par `export_onnx.py` |
| `R1_onnx_shapefix_metadata.json` | le FP32 corrigé (`125c50ee…`) | `source_checkpoint` = chemin **absolu** du checkpoint sur Google Drive |
| `R1_onnx_shapefix_metadata_portable.json` | le FP32 corrigé (`125c50ee…`) | `source_checkpoint` = chemin **relatif au dépôt** (`models/checkpoints/…/best.pt`) ; champs `portable_metadata` et `source_checkpoint_tracking` en plus |

La version **portable** est celle qu'utilisent l'API (`DEFAULT_METADATA` dans
`backend/app/config.py`) et `src/models/register_onnx_mlflow.py`. Elle contient notamment les
classes et leurs couleurs, le prétraitement, la forme des tenseurs, l'empreinte DVC des données
(`data_dvc_md5`), l'identifiant du run MLflow d'origine, la meilleure époque (15) et la provenance
de la correction de forme (`derived_from`).

## Checkpoints PyTorch

| Run | Fichier | Taille | SHA-256 (début) | mIoU val hors fond |
|---|---|---|---|---|
| **R1** | `r1_…/best.pt` | 97 922 003 o | `55ee7570…` | **0,5412** |
| R2 | `r2_…/best.pt` | 107 073 865 o | `f0d7b4a1…` | 0,5190 |
| R3 | `r3_…/best.pt` | 97 921 939 o | `6b0ef74e…` | 0,4569 |
| R4 | `r4_…/best.pt` | 97 921 939 o | `8f0136bf…` | 0,5134 |

(Tailles et empreintes : `reports/dvc_audit/dvc_audit_report.md` et `dvc_audit_inventory.json` ;
mIoU : `reports/final_test/selection_by_validation.json`.) Chaque `best.pt` contient les poids de la
meilleure époque de validation ; l'évaluation finale vérifie leur SHA-256 avant de les charger.

## Dossiers locaux non versionnés

`models/production/` et `models/staging/` existent sur le poste de développement mais sont **vides**
(Git ne les voit donc pas). Seules les options `--export` et `--promote` de `src/models/evaluate.py` les
utilisent ; l'API ne les lit pas. Le cycle de vie des modèles
(`candidate`, `staging`, `production`) est géré par les **alias du Registry MLflow**, pas par ces
dossiers.

## Règles

- Ne jamais modifier un fichier de ce dossier : toute nouvelle variante doit être un **nouveau**
  fichier, avec son empreinte et son rapport (c'est le principe suivi par tous les scripts de
  `src/models/`). Seule exception : DVC remplace `models/pipeline/model.onnx` quand le stage
  `export_onnx` est rejoué.
- L'API vérifie l'empreinte SHA-256 de l'ONNX avant de le charger : un fichier remplacé est refusé.
