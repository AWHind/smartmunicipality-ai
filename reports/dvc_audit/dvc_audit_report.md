# Audit DVC avant versionnement des modèles — SmartMunicipality-AI

- Date : 2026-11-24 · commit `039eaa4` (aucun commit depuis) · DVC 3.67.1 (pip, venv Python 3.13.13)
- Nature : audit en **lecture seule**. Aucun `dvc add`, `dvc push`, `dvc remove`, changement
  de remote, de `.gitignore` ou commit. Seul effet de bord constaté : `dvc status` a réécrit
  ses 3 fichiers de verrou internes (`.dvc/tmp/lock`, `rwlock`, `rwlock.lock`, dossier ignoré
  par Git, tailles identiques) ; `data/` et `.dvc/cache/` inchangés (0 différence).
- Inventaire détaillé (tailles, SHA256, MD5) : `dvc_audit_inventory.json` (même dossier).

## 1. État actuel

### Configuration

| Élément | Constat |
|---|---|
| `.dvc/config` (suivi par Git) | `core.remote = storage` ; `remote.storage.url = /content/drive/MyDrive/smartmunicipality-dvc` (chemin Colab) ; `cache.type = copy` |
| `.dvc/config.local` (ignoré par Git) | `remote.storage.url = H:\Mon Drive\smartmunicipality-dvc`, `jobs = 4` → **remote effectif sur ce PC** (`dvc remote list`) |
| `.dvc/.gitignore` | `/config.local`, `/tmp`, `/cache` |
| `.dvcignore` | modèle par défaut, aucune règle |
| `dvc.yaml` / `dvc.lock` / `params.yaml` | **absents** (pipeline lancé par commandes documentées, choix du guide) |
| Fichiers `.dvc` | **un seul : `data.dvc`** (`efebef2d85152157d12e2283f78866b9.dir`, 13 024 fichiers, 3,93 Go) ; tags `data-raw-v1` (`6530e845….dir`) et `data-processed-v1` (`efebef2d….dir`) |
| `.gitignore` (racine) | ignore `/data`, `mlflow/`, `mlruns/`, `runs/`, `reports/figures/`… ; **`models/` n'est PAS ignoré** |
| `dvc status` | « Data and pipelines are up to date. » (2 s) |

### Cache et remote

| | Fichiers | Octets | `.dir` données (raw / processed) |
|---|---|---|---|
| Cache local `.dvc/cache/files/md5` | 13 019 | 3 931 554 947 | présents / présents |
| Remote `H:\Mon Drive\smartmunicipality-dvc\files\md5` | 13 019 | 3 931 554 947 | présents / présents |

Cache et remote **identiques** (0 objet de différence). Remote accessible en lecture.
Espace libre : **H: 1,27 Go** (remote), G: 14,49 Go, C: 26,96 Go.

### Modèles et checkpoints

Statut DVC : **aucun** des fichiers ci-dessous n'a de fichier `.dvc`, et **aucun** n'est présent
dans le cache ni dans le remote (vérifié par leur MD5).

| Fichier | Taille | SHA256 | Git | Rôle |
|---|---|---|---|---|
| `models/onnx/R1_unet_resnet34_shapefix.onnx` | 97 745 474 o | `125c50ee…61de7` | non suivi | **FP32 de référence** (sortie déclarée corrigée) |
| `models/onnx/R1_unet_resnet34_int8.onnx` | 24 704 672 o | `a743fe62…ad5f` | non suivi | **INT8, variante légère** |
| `models/onnx/R1_unet_resnet34.onnx` | 97 745 493 o | `5351a541…0b1d` | non suivi | ONNX d'origine (annotation de sortie erronée) |
| `models/onnx/R1_unet_resnet34_fp32_qpreproc.onnx` | 97 756 305 o | `bb299404…6a6b` | non suivi | intermédiaire de quantification |
| `models/onnx/R1_onnx_shapefix_metadata.json` | 3 879 o | `07ad935b…871c` | non suivi | métadonnées du FP32 de référence |
| `models/onnx/R1_onnx_metadata.json` | 3 243 o | `bc1a1135…845f` | non suivi | métadonnées de l'ONNX d'origine |
| `H:\…\runs\r1_…\best.pt` | 97 922 003 o | `55ee7570…6957` | hors dépôt | checkpoint R1 (sélectionné) |
| `H:\…\runs\r2_…\best.pt` | 107 073 865 o | `f0d7b4a1…5dba` | hors dépôt | checkpoint R2 |
| `H:\…\runs\r3_…\best.pt` | 97 921 939 o | `6b0ef74e…f8c7` | hors dépôt | checkpoint R3 |
| `H:\…\runs\r4_…\best.pt` | 97 921 939 o | `8f0136bf…4f52` | hors dépôt | checkpoint R4 |
| `H:\…\runs\r{1..4}_…\last.pt` | 293–321 Mo chacun (1,20 Go au total) | voir inventaire | hors dépôt | états de reprise (optimiseur inclus) |

Copies existantes hors DVC : les 4 `best.pt` sont sauvegardés et vérifiés sur
`G:\…\mlops_backup_20261124T084819Z\checkpoints\` ; le poids de R1 existe aussi dans le Model
Registry MLflow local (`smartmunicipality-roads` v1). Les `last.pt` n'existent **que sur H:**.

## 2. Risques

1. **`models/` n'est pas ignoré par Git** : un `git add .` ou `git add models` ajouterait
   ~317 Mo de fichiers ONNX à l'historique (erreur critique n° 2 du guide).
2. **Aucun modèle n'est versionné** : la démo, l'API et le rapport dépendent de fichiers non
   suivis ; seul le SHA256 (rapports) les identifie.
3. **Espace du remote** : H: n'a que 1,27 Go libres. Les ajouts proposés (FP32 + INT8 + 4
   `best.pt`) représentent 523 Mo → il resterait ~0,75 Go. Les `last.pt` (1,20 Go) **ne
   tiennent pas**.
4. **Checkpoints hors du dépôt** : `dvc add` ne suit que des fichiers du workspace ; il faut
   d'abord copier les `best.pt` dans le dépôt (avec `cache.type = copy`, chaque fichier existe
   ensuite deux fois sur C: : workspace + cache, ~0,9 Go au total pour 523 Mo suivis).
5. **`dvc add` modifie Git implicitement** : il crée des fichiers `.dvc` et ajoute des entrées
   dans un `.gitignore` du dossier concerné (`models/onnx/.gitignore`, `models/.gitignore`).
   C'est attendu mais doit être autorisé.
6. **`dvc status` réécrit ses verrous** dans `.dvc/tmp` (sans conséquence).
7. Les `last.pt` n'ont qu'une copie (H:) : hors périmètre DVC proposé, mais à sauvegarder sur G:
   si l'on veut pouvoir reprendre un entraînement (1,20 Go, G: a la place).

## 3. Proposition

| Fichier | Décision proposée | Raison |
|---|---|---|
| ONNX FP32 corrigé (`…_shapefix.onnx`) | **DVC** | modèle de référence (servi par défaut) |
| ONNX INT8 (`…_int8.onnx`) | **DVC** | variante légère validée (critères fixés à l'avance) |
| Métadonnées `R1_onnx_shapefix_metadata.json` | **Git** (petit fichier texte) | contrat d'entrée/sortie, provenance, SHA |
| `best.pt` R1–R4 | **DVC**, regroupés dans `models/checkpoints/` (un seul `models/checkpoints.dvc`) | reproductibilité de l'évaluation finale et de l'export ; exigence P14 (checkpoints versionnés) |
| ONNX d'origine non corrigé | **Pas de DVC** ; conservé comme élément d'audit, ignoré par Git | supplanté par le FP32 corrigé (sorties bit à bit identiques), traçable par SHA |
| `…_fp32_qpreproc.onnx` | **Pas de DVC** ; conservé comme élément d'audit, ignoré par Git | intermédiaire régénérable par `quantize_onnx.py` (vérifié identique en tentative 2) |
| `R1_onnx_metadata.json` (origine) | Git ou audit, au choix | décrit l'ONNX d'origine |
| `last.pt` R1–R4 | **Pas de DVC** (place insuffisante sur H:) ; sauvegarde G: à décider | états de reprise, inutiles à l'inférence |

Option d'emplacement du remote pour les modèles (décision à prendre) :
- **A (recommandée, sans changement de configuration)** : remote actuel sur H: — 523 Mo tiennent
  (reste ~0,75 Go) ; les modèles restent accessibles depuis Colab avec la même configuration.
- **B** : second remote sur G: (14,49 Go libres) réservé aux modèles — nécessite un changement de
  configuration DVC (`.dvc/config.local`) et une règle `-r` explicite à chaque `push`/`pull`.

## 4. Commandes proposées pour l'étape suivante (à exécuter seulement après autorisation)

Depuis la racine du projet, PowerShell, `$env:DVC_NO_ANALYTICS='1'` :

```powershell
# 0. garde-fou Git (modification de .gitignore : à autoriser) — éléments d'audit hors Git
Add-Content .gitignore "`n# modèles : versionnés par DVC ; éléments d'audit hors Git`nmodels/onnx/R1_unet_resnet34.onnx`nmodels/onnx/R1_unet_resnet34_fp32_qpreproc.onnx"

# 1. copier (sans déplacer) les best.pt dans le dépôt, puis vérifier les SHA256
foreach ($r in 'r1_unet_resnet34_wce_dice_20261123-032536','r2_deeplabv3plus_resnet50_wce_dice_20261123-042757',
               'r3_unet_resnet34_wce_20261123-055437','r4_unet_resnet34_dice_20261123-214352') {
  New-Item -ItemType Directory -Force "models\checkpoints\$r" | Out-Null
  Copy-Item "H:\Mon Drive\smartmunicipality-runs\runs\$r\best.pt" "models\checkpoints\$r\best.pt"
}
Get-FileHash models\checkpoints\*\best.pt   # attendus : 55ee7570… f0d7b4a1… 6b0ef74e… 8f0136bf…

# 2. suivre avec DVC (crée les .dvc et les .gitignore de dossier)
.venv\Scripts\dvc.exe add models/onnx/R1_unet_resnet34_shapefix.onnx models/onnx/R1_unet_resnet34_int8.onnx
.venv\Scripts\dvc.exe add models/checkpoints
.venv\Scripts\dvc.exe status

# 3. vérifier l'espace puis envoyer vers le remote (écrit ~523 Mo sur H:)
Get-PSDrive H
.venv\Scripts\dvc.exe push -r storage
.venv\Scripts\dvc.exe status -c -r storage   # attendu : à jour

# 4. contrôles : MD5 des .dvc présents dans le cache et le remote ; SHA256 inchangés
# 5. Git (étape séparée, à autoriser) :
git add .gitignore models/onnx/.gitignore models/onnx/*.dvc models/.gitignore models/checkpoints.dvc models/onnx/R1_onnx_shapefix_metadata.json
git commit -m "models: version R1 ONNX FP32/INT8 and R1-R4 checkpoints with DVC"
```

Vérifications prévues après exécution : `dvc status` et `dvc status -c` à jour ; présence des
MD5 dans `.dvc/cache` et sur le remote ; SHA256 des sources inchangés ; H: (hors remote) et G:
inchangés ; `git status` ne montre aucun fichier binaire de modèle.
