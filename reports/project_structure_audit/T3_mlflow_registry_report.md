# T3 — MLflow Model Registry : ONNX FP32 + INT8

Date : 2026-11-25 · Script : `src/models/register_onnx_mlflow.py` · Détails machine : `reports/project_structure_audit/T3_registry_verification.json`

## 1. Audit préalable (lecture seule)

| Point | Constat |
|---|---|
| Version MLflow | 3.18.0 (onnx 1.23.2, onnxruntime 1.32.0). Registry avec **aliases** et tags de version ; les *stages* (Staging/Production) sont dépréciés depuis MLflow 2.9 → lifecycle par **aliases** `candidate` / `staging` / `production`. |
| Tracking URI | `sqlite:///mlflow/mlflow.db` (`src/utils/config.py`, relatif à la racine du dépôt). Copie de travail locale (`mlflow/LOCAL_STORE_PROVENANCE.json`) ; la DB d'origine sur H: n'est pas utilisée. |
| DB | `pragma integrity_check` = ok ; schéma alembic `f4a9b2c7d1e6` ; SHA256 avant T3 `467416b1…f88d`. L'ouverture par MLflow 3.18 ne modifie pas la DB (SHA identique après ouverture, vérifié sur copie). |
| Contenu | 5 expériences, 10 runs, 4068 métriques, 270 paramètres, 301 tags. |
| Registry | 1 modèle `smartmunicipality-roads` : v1 (PyTorch, run R1 `69a484f5…`, READY), alias `candidate` → v1, 3 tags de modèle, 14 tags de version. |
| Conflits de noms | Aucun (y compris insensible à la casse) pour `SmartMunicipality-R1-ONNX-FP32` / `-INT8`. |
| ONNX FP32 | `models/onnx/R1_unet_resnet34_shapefix.onnx`, 97 745 474 o, SHA256 `125c50ee…61de7` = config T1, métadonnées portables, `SHA256SUMS` de `reports/onnx_r1_shapefix` et `reports/quantization_r1`. |
| ONNX INT8 | `models/onnx/R1_unet_resnet34_int8.onnx`, 24 704 672 o, SHA256 `a743fe62…ad5f` = config T1 et `reports/quantization_r1/SHA256SUMS.json`. |
| Métadonnées | `R1_onnx_shapefix_metadata_portable.json` : classes `background/crack/pothole`, opset 17, run source R1, parité `overall=true`. |

### Risques identifiés et parades

- **Ré-sérialisation de l'ONNX par `mlflow.onnx`** : le SHA pourrait changer. Testé sur copie : avec `save_as_external_data=False`, les octets sont identiques. Le script revérifie quand même la copie stockée avant de créer la version.
- **Modification d'un run historique** (`register()` de `evaluate.py` rouvre le run R1). Ce chemin n'est pas utilisé : chaque variante a un **run de packaging nouveau**, dans une **expérience dédiée**.
- **Altération de l'historique.** Une empreinte (runs, metrics, latest_metrics, params, tags des 10 runs existants, plus le modèle PyTorch) est calculée avant et après. La DB est sauvegardée localement avant écriture.
- **Répétition générale.** L'opération complète a été répétée sur une **copie** de la DB dans le scratchpad : `apply`, puis un second `apply` (idempotence vérifiée : rien n'est réenregistré), puis `verify`. Aucun risque bloquant n'a été trouvé, donc aucun arrêt n'a été nécessaire.

## 2. État initial du Registry

```
smartmunicipality-roads   v1  PyTorch (mlruns/4/69a484f5…/artifacts/registry/pytorch_model)  alias candidate -> v1
```

## 3. Modifications réalisées (DB locale uniquement)

1. **Sauvegarde locale** : `mlflow/backups/mlflow_pre_T3_20261125T085911Z.db`. Son SHA256 `467416b1…f88d` est identique à celui de la DB avant T3.
2. **Nouvelle expérience** `smartmunicipality-roads-deployment` (id 5), avec les tags `purpose` et `training=aucun`.
3. **Deux runs de packaging** : aucun entraînement, aucune évaluation, aucune donnée lue.
   - `2ada5cd3100b4aab83cb66af1ae13213` (`r1_onnx_fp32_registry_20261125-085911`), FINISHED.
   - `4365e6da5ea347de871f7a70f82c7311` (`r1_onnx_int8_registry_20261125-085921`), FINISHED.
   - Chaque run contient :
     - le modèle au format MLflow `onnx` / `pyfunc`, avec la signature tensorielle `input` / `logits` `[-1, 3, 512, 512]` float32 ;
     - un dossier `provenance/` avec les copies des rapports sources (voir §6).
4. **Deux registered models** : `SmartMunicipality-R1-ONNX-FP32` et `SmartMunicipality-R1-ONNX-INT8`. Chacun a une description et 7 tags.
5. **Deux versions** (v1 chacune), avec respectivement 38 et 37 tags.
6. **Trois nouveaux aliases** (voir §7).

Rien d'existant n'a été modifié, supprimé ou réécrit : run, métrique, version, tag ou alias.

## 4. Modèles ONNX enregistrés

| Registered model | Version | Source MLflow | Run de packaging | Statut |
|---|---|---|---|---|
| `SmartMunicipality-R1-ONNX-FP32` | 1 | `models:/m-…` (LoggedModel MLflow 3) | `2ada5cd3…` | READY |
| `SmartMunicipality-R1-ONNX-INT8` | 1 | `models:/m-…` (LoggedModel MLflow 3) | `4365e6da…` | READY |
| `smartmunicipality-roads` (inchangé) | 1 | PyTorch, run R1 | `69a484f5…` (original) | READY |

## 5. SHA256

| Fichier | Dépôt (DVC) | Copie stockée par MLflow | Téléchargé via l'alias |
|---|---|---|---|
| FP32 | `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7` | identique | identique (`@staging`) |
| INT8 | `a743fe62ae954c026d0ab3492432304baaf1d24eb14b28931f2589d839e4ad5f` | identique | identique (`@candidate`) |

## 6. Tags et métadonnées

### Communs aux deux versions

- **Identité :** `model_id=R1`, `variant`, `format=onnx`, `architecture=unet+resnet34`, `loss=ce_dice (WCE + Dice)`, `task`, `dataset` (Pothole Mix v2, DOI, licence non commerciale).
- **Entrées et sorties :** `classes=["background","crack","pothole"]`, `input_shape`, `output_shape`, `preprocessing` (512×512 bilinéaire, /255, normalisation ImageNet), `opset=17`.
- **Fichier :** `onnx_file`, `onnx_sha256`, `onnx_bytes`, `dvc_file`.
- **Provenance :** `source_training_run_id=69a484f5…`, `source_checkpoint_sha256=55ee7570…`, `source_pytorch_registered_model=smartmunicipality-roads v1`, `training_git_commit=039eaa4`, `data_dvc_md5`, `best_epoch=15`, `selected_by`.
- **Métriques de validation existantes,** prises dans `reports/quantization_r1/quantization_metrics.json` (431 images de validation hors calibration) : `val_miou_fg_eval431`, `val_dice_fg_eval431`, `val_iou_crack_eval431`, `val_iou_pothole_eval431`, avec leur source dans `val_metrics_eval431_source`.
- **Latence :** `cpu_latency_ms_median`, prise dans `reports/quantization_r1/benchmark.json` (sur secteur, indicatif), avec sa source.
- **Autres :** `test_split_used=false`, `registered_by`.

### Spécifiques au FP32

- `val_miou_fg_full_val=0.5412031203576317`. C'est le `best_val_miou_fg` du run R1 (496 images de validation). Il s'applique à l'ONNX FP32 parce que la parité a été validée : 0 pixel différent.
- `parity_report`, `parity_verdict=true`, `derived_from_onnx_sha256`.
- `role` : référence de déploiement.

### Spécifiques à l'INT8

- `quantization` : QDQ statique, poids QInt8 et activations QUInt8, per-channel, reduce_range, MinMax, 65 images de calibration.
- `quantized_from_onnx_sha256` : le SHA du FP32.
- `delta_val_miou_fg_vs_fp32_eval431=-0.0033052…`.
- `quantization_report`, `role` : alternative légère.

### Valeurs des métriques (toutes reprises de rapports existants, aucune recalculée)

| | FP32 | INT8 |
|---|---|---|
| mIoU fg, validation (431 images) | 0.5355 | 0.5322 |
| Dice fg, validation (431 images) | 0.6946 | 0.6925 |
| mIoU fg, validation complète (496 images) | 0.5412 | non mesuré, non inventé |
| Latence CPU médiane | 383 ms | 299 ms |

**Aucune métrique du Final Test** ne figure dans les nouvelles versions. Celles du modèle PyTorch v1 sont restées telles quelles.

**Artefacts de provenance** :
- FP32 : métadonnées portables, `parity_metrics.json`, `SHA256SUMS.json` (shapefix).
- INT8 : métadonnées portables, `quantization_metrics.json`, `quantization_details.json`, `benchmark.json`, `SHA256SUMS.json` (quantification).

## 7. Aliases (lifecycle)

| Modèle | Alias | Justification |
|---|---|---|
| `SmartMunicipality-R1-ONNX-FP32` | `candidate` → v1 | Enregistré, SHA vérifié. |
| `SmartMunicipality-R1-ONNX-FP32` | `staging` → v1 | C'est la variante servie par défaut par l'API. Elle est numériquement équivalente au modèle sélectionné sur validation (parité bit à bit des sorties, 0 pixel différent), et le moteur T1 et l'API T2 sont testés dessus (45/45). |
| `SmartMunicipality-R1-ONNX-INT8` | `candidate` → v1 | Alternative explicite, sélectionnable par `MODEL_VARIANT=int8`. Elle n'est pas en staging : perte de mIoU fg en validation de −0,0033, recall fg −0,020, gain de latence médiane d'environ ×1,28. |
| `smartmunicipality-roads` | `candidate` → v1 | **Inchangé**, non déplacé. |
| tous | `production` | **Non posé : votre décision est requise** (voir §11). |

Politique enregistrée dans le tag `alias_policy` de chaque modèle :
- `candidate` : enregistré et vérifié ;
- `staging` : validé pour l'intégration à l'API ;
- `production` : uniquement sur décision explicite.

Le script ne déplace jamais un alias qui pointe déjà vers une autre version.

## 8. Vérifications effectuées

**Contrôles du script** (`verify`) :
- les deux versions existent, statut READY ;
- elles sont rattachées à des runs FINISHED de l'expérience de déploiement ;
- le SHA256 est identique entre le dépôt, la copie stockée et le téléchargement depuis le Registry ;
- les tags attendus ne présentent aucun écart ;
- les aliases sont corrects et `production` est absent ;
- le modèle PyTorch a toujours `candidate` → v1 et une seule version ;
- l'empreinte de l'historique est identique avant et après ;
- l'intégrité de la DB est ok.

**Contrôles indépendants** (SQL direct, en comparant à la sauvegarde) :
- `runs` (10), `metrics` (4068), `latest_metrics` (802), `params` (270) et `tags` (301) des runs existants sont **identiques ligne à ligne** ;
- toutes les anciennes lignes de `experiments`, `registered_models`, `model_versions`, `registered_model_tags`, `model_version_tags` et `registered_model_aliases` sont conservées à l'identique ;
- les seuls nouveaux runs sont les deux runs de packaging ;
- `integrity_check` = ok, schéma alembic inchangé.

**Chargement de bout en bout** :
- `models:/SmartMunicipality-R1-ONNX-FP32@staging` et `models:/SmartMunicipality-R1-ONNX-INT8@candidate` se téléchargent, avec un SHA conforme ;
- une session ONNX Runtime s'ouvre sur chacun et l'inférence donne une sortie `(1, 3, 512, 512)` ;
- la signature MLflow est conforme.

**Autres contrôles** :
- **Idempotence**, vérifiée sur la copie : un second `apply` ignore les versions déjà enregistrées (recherche par `onnx_sha256`).
- **T1/T2** : `pytest backend/tests` donne 45/45 réussis après T3.
- **Fichiers suivis par git** : aucun n'est modifié.

## 9. Résultats des tests

| Test | Résultat |
|---|---|
| `register_onnx_mlflow plan` (réel, lecture seule) | OK, aucun problème bloquant |
| Répétition `apply` + `apply` + `verify` sur une copie | OK, idempotent |
| `register_onnx_mlflow apply` (DB locale) | OK, code de sortie 0, vérification intégrée OK |
| Contrôle SQL indépendant | historique identique |
| Chargement par alias + inférence ORT | OK (FP32, INT8) |
| `pytest backend/tests` | 45 passed |
| black / flake8 sur le script | conforme |

Pendant la répétition, une première vérification a échoué à cause d'un bug du contrôle lui-même (numéros de version comparés entre entiers et chaînes de caractères). Le bug a été corrigé avant l'exécution réelle, et l'enregistrement n'était pas en cause.

## 10. Fichiers créés et modifiés

**Créés :**
- `src/models/register_onnx_mlflow.py` : le script T3 (modes `plan`, `apply`, `verify`).
- `reports/project_structure_audit/T3_mlflow_registry_report.md` : ce rapport.
- `reports/project_structure_audit/T3_registry_verification.json` : l'empreinte avant/après et le résultat de la vérification.
- `mlflow/backups/mlflow_pre_T3_20261125T085911Z.db` : la sauvegarde de la DB (dossier ignoré par git).
- `mlruns/deployment/…` : les artefacts des deux runs de packaging et des deux LoggedModels (ignoré par git ; environ 117 Mo, copies des fichiers ONNX).

**Modifié :**
- `mlflow/mlflow.db` (ajouts uniquement) : SHA256 avant `467416b1…f88d`, après `4323f048…c836`.

**Non modifiés :** T1 (`backend/app/config.py`, `inference.py`, `backend/tests/test_inference.py`), T2 (`main.py`, `schemas.py`, `test_api.py`), `evaluate.py` et tous les scripts existants, le frontend, les fichiers DVC, `.gitignore` et `.dvc/config`.

## 11. Risques et décisions reportées

1. **Alias `production` : votre décision est nécessaire.** Les options :
   - **A (recommandée).** Poser `production` sur FP32 v1 après la validation Docker (T4) : API conteneurisée et latence mesurée sur secteur. C'est une commande unique et réversible : `set_registered_model_alias("SmartMunicipality-R1-ONNX-FP32", "production", 1)`.
   - **B.** Poser `production` sur FP32 v1 dès maintenant, puisque la qualité est déjà validée (parité, tests).
   - **C.** Garder INT8 comme candidat à la production pour un déploiement contraint en ressources (taille ÷ 4, mémoire ÷ 2), en acceptant une perte de −0,0033 en mIoU fg. Ce choix n'est pas recommandé par défaut.
2. **Chemins d'artefacts absolus.** MLflow convertit l'emplacement de la nouvelle expérience en `file:C:/Users/…/projet deep/mlruns/deployment`, alors que les expériences 0 à 4 ont été rendues relatives lors de l'étape 2. Cela fonctionne en local, mais n'est pas portable si le dossier est déplacé. Je ne l'ai pas corrigé, pour éviter une réécriture SQL directe de la DB. C'est à traiter lors de l'organisation globale, avec le même procédé que l'étape 2, si vous le souhaitez.
3. **Lien avec l'API.** L'API (T2) charge l'ONNX depuis `models/onnx` (DVC) avec vérification du SHA. Elle ne lit pas le Registry. Le Registry sert de référence de lifecycle : les SHA sont identiques, donc les deux sources sont cohérentes. Faire lire l'alias par l'API serait une évolution à décider (T4 ou plus tard).
4. **Sauvegarde hors poste.** La DB modifiée n'est pas sauvegardée sur G:, ce qui n'était pas autorisé. À faire sur autorisation explicite.
5. **Mises à jour documentaires reportées.** `LOCAL_STORE_PROVENANCE.json` n'a pas été mis à jour (fichier existant non modifié), et `requirements.lock.txt` n'a pas été modifié.
6. **Commit.** Le script et le rapport ne sont pas commités, conformément à la consigne.

## 12. Confirmation explicite

- **Final Test** : non relancé. Le split test n'a été ni chargé ni lu. Aucune métrique de test n'a été utilisée ni ajoutée.
- **Entraînement et évaluation** : aucun relancé.
- **H:** : aucun accès en écriture. La DB d'origine sur H: n'a pas été touchée.
- **G:** : aucun accès, aucune copie. Les backups existants sont intacts.
- **Runs originaux** (R1, R2, R3, R4, smoke, resume, timing) : non rouverts et non modifiés, ce qui est vérifié ligne à ligne.
- **Modèle PyTorch** `smartmunicipality-roads` v1 et son alias `candidate` : inchangés.
- **T1 et T2** : inchangés, 45/45 tests réussis.
- **Fichiers et git** : aucun fichier déplacé, renommé ou supprimé ; aucun commit ni push.
