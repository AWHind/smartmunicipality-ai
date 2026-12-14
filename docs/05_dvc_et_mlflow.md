# 05 — DVC et MLflow dans le pipeline

Deux outils complémentaires assurent la traçabilité :

| Outil | Ce qu'il versionne / trace | Où sont les données | Ce que Git contient |
|---|---|---|---|
| **DVC** | les **fichiers lourds** (jeu de données, checkpoints, modèles ONNX) et les **étapes** du pipeline | cache local + remotes DVC | de petits fichiers `.dvc` (empreinte, taille, chemin), `dvc.yaml` et `dvc.lock` |
| **MLflow** | les **expériences** : paramètres, métriques par époque, figures, modèles enregistrés | base SQLite `mlflow/mlflow.db` + artefacts `mlruns/` | rien (dossiers ignorés par Git) |

## 1. Chaîne de traçabilité

```mermaid
flowchart LR
  D["data.dvc<br/>efebef2d….dir"] -->|données d'entraînement| R["Run MLflow R1<br/>69a484f5…"]
  R -->|best.pt| C["models/checkpoints.dvc<br/>best.pt R1 : 55ee7570…"]
  C -->|export| O["R1_unet_resnet34.onnx<br/>5351a541…"]
  O -->|annotation corrigée| F["R1_unet_resnet34_shapefix.onnx<br/>125c50ee… (DVC)"]
  F -->|quantification| Q["R1_unet_resnet34_int8.onnx<br/>a743fe62… (DVC)"]
  F --> RF["Registry<br/>SmartMunicipality-R1-ONNX-FP32 v1"]
  Q --> RQ["Registry<br/>SmartMunicipality-R1-ONNX-INT8 v1"]
  F -->|SHA-256 vérifié au chargement| API["API FastAPI"]
```

Chaque maillon est relié au précédent par une **empreinte** : l'empreinte DVC des données est
inscrite dans les métadonnées du modèle (`data_dvc_md5`), le SHA-256 du checkpoint dans le rapport
d'export, celui de l'ONNX dans `backend/app/config.py` et dans les tags du Registry.

## 2. DVC

### Fichiers suivis (dans Git)

| Fichier `.dvc` | Contenu suivi | Taille | Remote |
|---|---|---|---|
| `data.dvc` | `data/` : images, masques bruts et traités, `processed/manifest.csv` (13 024 fichiers) | 3 929 687 990 o | par défaut (`storage`) |
| `models/checkpoints.dvc` | `models/checkpoints/` : les 4 `best.pt` (R1 à R4) | 400 839 746 o | `models` |
| `models/onnx/R1_unet_resnet34_shapefix.onnx.dvc` | ONNX FP32 servi | 97 745 474 o | `models` |
| `models/onnx/R1_unet_resnet34_int8.onnx.dvc` | ONNX INT8 | 24 704 672 o | `models` |

Fichiers associés : `.dvc/config` (configuration partagée), `.dvc/.gitignore`, `.dvcignore`,
`models/.gitignore` et `models/onnx/.gitignore` (empêchent Git de versionner les fichiers lourds).

### Pipeline : `dvc.yaml`, `params.yaml`, `dvc.lock`

`dvc.yaml` relie quatre stages : `prepare`, `train`, `evaluate` et `export_onnx`. Leur rôle, leurs
résultats et leurs protections sont décrits dans [01](01_pipeline_ml_bout_en_bout.md) (§ 1 bis).

Artefacts enregistrés dans `dvc.lock` :

| Stage | Artefact | Empreinte MD5 (DVC) | Stockage |
|---|---|---|---|
| `prepare` 🔒 | `artifacts/processed/` (4 342 fichiers) | `1051e6e424a46ecbdab7393514f1013e.dir` | DVC, remote `storage` |
| `train` 🔒 | `models/pipeline/best.pt` | `5359dc5679a242d37d2746ef75c0d8b0` | DVC, remote `models` |
| `evaluate` | `reports/pipeline/metrics.json` | `abf5040da7322491b2bb9df38f4f1a20` | Git |
| `export_onnx` | `models/pipeline/model.onnx` | `a8d83b66d85c3fd0012f43483e88751d` | DVC, remote `models` |
| `export_onnx` | `reports/pipeline/parity.json` | `bf93a999eadf1f3699ea232ebb4d3390` | Git |

🔒 = stage gelé. Ces deux sorties sont des copies d'artefacts existants, enregistrées par `dvc commit`
sans exécuter la commande : `best.pt` est le checkpoint R1 (SHA-256 `55ee7570…`), jamais réentraîné.

Ces chemins sont nouveaux : `data.dvc`, `models/checkpoints.dvc` et `models/onnx/*.dvc` ne changent pas.

| Commande | Effet |
|---|---|
| `dvc dag`, `dvc stage list` | afficher le pipeline |
| `dvc status` | comparer les fichiers à `dvc.lock` |
| `dvc metrics show` | afficher les métriques |
| `dvc repro --dry` | montrer ce qui serait exécuté ; ne signale pas une sortie de stage gelé absente |
| `dvc repro` | exécuter les stages actifs dont une entrée a changé |

Deux comportements de DVC à connaître :

- il ne signale pas un changement de code ou de paramètres d'un stage **gelé** ; pour les paramètres,
  `tests/test_dvc_pipeline.py` et les adaptateurs détectent l'écart ;
- il accepte un `best.pt` remplacé et met à jour `dvc.lock` ; c'est pourquoi `evaluate` et
  `export_onnx` vérifient le SHA-256 inscrit dans `params.yaml`.

### Remotes

| Remote | Défini dans | Emplacement |
|---|---|---|
| `storage` (par défaut) | `.dvc/config` (suivi par Git) | `/content/drive/MyDrive/smartmunicipality-dvc` — chemin Google Drive vu depuis **Colab** (utilisé par `notebooks/colab_train.ipynb`) |
| `storage` (surcharge locale) | `.dvc/config.local` (ignoré par Git) | Google Drive monté sur le poste (lecteur H:) |
| `models` | `.dvc/config` (suivi par Git) | `/content/drive/MyDrive/smartmunicipality-g/dvc-models` — même convention Colab |
| `models` (surcharge locale) | `.dvc/config.local` (ignoré par Git) | Google Drive monté sur le poste (lecteur G:) |

Git contient donc le **nom** des remotes ; chaque machine indique **son propre chemin** dans
`.dvc/config.local`, qui est prioritaire sur `.dvc/config`.

### Configurer une nouvelle machine

Prérequis : avoir accès en lecture aux deux dossiers Google Drive, et les voir comme des dossiers
locaux (Google Drive pour ordinateur, par exemple). L'installation de l'environnement est décrite dans
le [`README.md`](../README.md#données-et-modèles-dvc).

```bash
dvc remote modify --local storage url "<chemin>/smartmunicipality-dvc"
dvc remote modify --local models url "<chemin>/dvc-models"
dvc remote list                                             # vérifier les deux chemins
```

Chaque chemin doit désigner le dossier qui contient le sous-dossier `files/`.

### Récupérer les fichiers

```bash
# Modèles
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc     # modèle servi par l'API
dvc pull models/onnx/R1_unet_resnet34_int8.onnx.dvc         # variante INT8
dvc pull models/checkpoints.dvc                             # 4 best.pt (R1 à R4)

# Données
dvc pull data.dvc                                           # 3,9 Go, plus autant dans le cache

# Contrôle
dvc status data.dvc                                         # un seul élément
dvc status -R models                                        # checkpoints et ONNX
```

Sorties du pipeline :

```bash
dvc pull prepare                                            # artifacts/processed (remote storage), ~40 min
dvc pull train export_onnx                                  # best.pt et model.onnx (remote models)
dvc status                                                  # tout, pipeline compris
```

### Envoi vers les remotes

| Commande | Remote | Résultat |
|---|---|---|
| `dvc push prepare` | `storage` (H:) | 2 fichiers envoyés : le manifeste et l'index du dossier ; les masques y étaient déjà |
| `dvc push train export_onnx` | `models` (G:) | rien à transférer : `best.pt` et `model.onnx` y étaient déjà |

### Test de récupération dans un clone

Test réalisé le 13/12/2026 dans un nouveau clone du commit local
`795e2440f82b2c94d58e626052738b127203b306`, avec un cache DVC vide. Aucun entraînement, preprocessing,
évaluation ni export ONNX n'a été lancé.

| Commande | Fichiers récupérés | Durée |
|---|---|---|
| `dvc pull prepare` | 4 342 (4 340 masques, `manifest.csv`, `class_stats.json`) | environ 40 minutes |
| `dvc pull train export_onnx` | 2 (`best.pt`, `model.onnx`) | 3 secondes |

Les **4 340 masques**, comparés un par un, sont tous identiques aux originaux. Les quatre empreintes
de référence sont conformes :

| Fichier | SHA-256 |
|---|---|
| `models/pipeline/best.pt` | `55ee7570aac501e74b5f4d916e66cdb94ac733af801196d541ba54d5dd1c6957` |
| `models/pipeline/model.onnx` | `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7` |
| `artifacts/processed/manifest.csv` | `97001729c61fe37bafc7df9e6fc7fba6d4b048dd49126f29e0cdde98aed36ad2` |
| `artifacts/processed/class_stats.json` | `88cd64eb404e663802136f311452e2df26d47bd19fec81d74c253a3fce801308` |

> ⚠️ **Ce que ce test ne valide pas** :
>
> - une **autre machine** : le clone était sur le même PC ;
> - un **autre compte Google Drive** : l'accès n'a pas été essayé ;
> - le **téléchargement depuis Internet** de `best.pt` et `model.onnx` : vu la durée (3 secondes), Google
>   Drive les avait très probablement déjà en local ;
> - les **données originales** (3,9 Go), non récupérées dans le clone : `dvc status` les y signale
>   absentes. `dvc repro` y a été essayé ensuite, sur la validation seule : voir ci-dessous.

**Recalcul dans un second clone (14/12/2026, commit `1ad86c8`).** Les deux rapports supprimés, puis une seule commande :

```bash
dvc repro --force --single-item evaluate export_onnx
```

| Contrôle | Résultat |
|---|---|
| Durée, sur processeur | 8 min 44 |
| `metrics.json` et `parity.json` | identiques aux originaux, mIoU 0,5412 |
| `model.onnx` | SHA-256 `125c50ee…`, identique au modèle servi |

`prepare` et `train` n'ont pas été relancés. Les fichiers venaient d'une copie du cache local, pas de Google Drive.

> ⚠️ **Ne pas mélanger données et modèles dans un même `dvc pull`.** Constaté avec DVC 3.67.1 : une
> commande réunissant les modèles (remote `models`) et un fichier de `data/` (remote `storage`) n'a
> récupéré qu'une partie des modèles, avec un code de sortie 0. `dvc status` révèle ce cas. Éviter
> aussi `dvc pull` sans argument, qui réunit les deux remotes.

### Limites

> ⚠️ Les remotes sont **privés** (dossiers Google Drive, lecteurs H: et G: sur ce poste). Sans accès à ces
> dossiers, ni un clone du dépôt ni la CI GitHub Actions ne peuvent faire `dvc pull` : en CI, les tests
> qui demandent le vrai modèle sont ignorés et l'image Docker est construite avec un modèle factice
> (voir `README.md`, section Intégration continue).

> ⚠️ Le pipeline DVC ne couvre pas tout : l'audit, le contrôle de fuite, la comparaison R1 à R4, le
> test final, la quantification, le benchmark et le Registry restent lancés par les commandes décrites
> dans [01](01_pipeline_ml_bout_en_bout.md). Le rapport `reports/dvc_audit/dvc_audit_report.md`, qui
> indique l'absence de `dvc.yaml`, est antérieur au pipeline.

> ⚠️ Les tags Git `data-raw-v1` et `data-processed-v1` cités dans
> `reports/dvc_audit/dvc_audit_report.md` appartenaient à l'**ancien** historique Git. Ils ne sont
> pas présents dans l'historique actuel du dépôt (vérifié avec `git tag`).

Les modèles intermédiaires `R1_unet_resnet34.onnx` (export d'origine) et
`R1_unet_resnet34_fp32_qpreproc.onnx` (prétraitement de quantification) sont conservés **localement
uniquement** : ignorés par Git et non suivis par DVC.

## 3. MLflow

### Configuration

- **Tracking URI** : `sqlite:///mlflow/mlflow.db`, défini par `setup_mlflow()` dans
  `src/utils/config.py` (surchargeable par `MLFLOW_TRACKING_URI`). Artefacts dans `mlruns/`.
- La base du poste est une **copie de travail** de la base d'origine (Google Drive) ; sa provenance
  est consignée dans `mlflow/LOCAL_STORE_PROVENANCE.json`. Une sauvegarde a été faite avant
  l'enregistrement des ONNX : `mlflow/backups/mlflow_pre_T3_20261125T085911Z.db`.
- Version : MLflow 3.18.0.

### Ce que `train.py` enregistre pour chaque run

| Type | Contenu |
|---|---|
| Paramètres | configuration complète aplatie (`log_params`), poids de classe |
| Tags | version du code (commit Git), statut final, reprise éventuelle (`resumed_from_mlflow_run`) |
| Métriques par époque | `train_loss`, `val_miou_fg`, `val_dice_fg`, toutes les métriques de validation (`val_*`), mIoU de validation **par source** (`val_src_miou_fg_<source>`), `lr`, durées, mémoire GPU (`log_metrics(step=epoch)`) |
| Métriques finales | `best_val_miou_fg`, `best_epoch` |
| Artefacts | `config.yaml`, configuration des données, `history.json`, figures (courbes, prédictions de validation) |

Un run interrompu sur Colab est **repris dans le même run MLflow** (même identifiant).

### Expériences

| Expérience | Contenu | Source |
|---|---|---|
| `smartmunicipality-roads` | runs d'entraînement R1 à R4 | `configs/r*.yaml` (`mlflow.experiment`) |
| `smartmunicipality-roads-deployment` (id 5) | 2 runs de « packaging » des ONNX (aucun entraînement) | rapport T3 |

Contenu lu dans une copie de la base le 14/12/2026 (12 runs) :

| Expérience | Runs | Meilleur mIoU de validation |
|---|---|---|
| `smoke-tests`, `resume-check`, `timing` | 5 essais techniques, sans valeur comparative | — |
| `smartmunicipality-roads` | R1 | **0,5412** |
| | R2 | 0,5190 |
| | R3 | 0,4569 (un premier run, interrompu, porte le statut `KILLED`) |
| | R4 | 0,5134 |
| `smartmunicipality-roads-deployment` | enregistrement FP32 et INT8 | — |

![Runs d'entraînement dans MLflow](images/mlflow_runs.png)

### MLflow et le pipeline DVC

`evaluate` et `export_onnx` n'écrivent **rien** dans MLflow : leurs résultats sont dans
`reports/pipeline/`. Seul le stage `train`, gelé, créerait un nouveau run s'il était un jour autorisé.

### Model Registry (état du 14/12/2026)

| Modèle enregistré | Version | Alias | Contenu |
|---|---|---|---|
| `smartmunicipality-roads` | v1 | `candidate` | modèle PyTorch R1 |
| `SmartMunicipality-R1-ONNX-FP32` | v1 | `candidate`, `staging`, `production` | ONNX FP32 (SHA `125c50ee…`) |
| `SmartMunicipality-R1-ONNX-INT8` | v1 | `candidate` | ONNX INT8 (SHA `a743fe62…`) |

- Le cycle de vie utilise des **alias** (les *stages* Staging / Production sont dépréciés depuis
  MLflow 2.9) : `candidate` = enregistré et vérifié ; `staging` = validé pour l'API ;
  `production` = sur décision explicite uniquement.
- **`production` est posé sur R1 FP32 (v1) depuis le 14/12/2026**, après contrôle du SHA-256. C'est le seul
  changement depuis le rapport T3 (25/11/2026). [`src/models/promote.py`](../src/models/promote.py) contrôle,
  pose et retire cet alias ; il n'écrit rien sans `--apply` (voir [08](08_reentrainement.md)).
- Le SHA-256 est identique entre le fichier du dépôt, la copie stockée par MLflow et le fichier
  téléchargé depuis le Registry (contrôle `verify` du script).
- L'API **ne lit pas** le Registry : elle charge l'ONNX depuis `models/onnx/` et vérifie son SHA ;
  le Registry sert de référence de cycle de vie, avec les mêmes empreintes.

![Modèle R1 FP32 dans le Model Registry](images/mlflow_registry.png)

### Ouvrir l'interface MLflow

```powershell
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///mlflow/mlflow.db --host 127.0.0.1 --port 5001
```

Puis http://127.0.0.1:5001 (le port 5000 est celui du registre Docker local). Sur un poste Windows où le registre associe `.js` à `text/plain`,
l'interface reste blanche tant que le type MIME n'est pas corrigé dans l'environnement Python.

## 4. Répartition des rôles

```mermaid
flowchart TB
  subgraph Git
    code[Code, configs, rapports, fichiers .dvc, dvc.yaml, dvc.lock]
  end
  subgraph DVC
    data[(Données)]
    ckpt[(Checkpoints)]
    onnx[(Modèles ONNX)]
  end
  subgraph MLflow
    runs[(Runs : paramètres, métriques, artefacts)]
    reg[(Registry : versions et alias)]
  end
  code -->|.dvc pointent vers| data & ckpt & onnx
  runs -->|best.pt suivi par| ckpt
  onnx -->|même SHA-256| reg
```
