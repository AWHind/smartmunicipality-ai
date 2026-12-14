# 07 — Guide des fichiers pour la soutenance

**Document prioritaire.** Pour chaque exigence : quel fichier ouvrir, à quelles lignes, quoi dire, et quoi ne pas prétendre.
Les numéros de lignes ont été calculés depuis les fichiers du commit `1ad86c8`. Ils changent si le code change.

## Comment ouvrir vite un fichier

1. Dans VS Code, ouvrir le dossier du projet : `$HOME\Desktop\projet deep`.
2. `Ctrl+P`, puis coller le texte de la ligne **Ouvrir**, par exemple `dvc.yaml:11`. Le curseur va à la ligne 11.
3. `Ctrl+G` pour aller à une autre ligne, `Ctrl+Maj+O` pour chercher une fonction, `Ctrl+Maj+V` pour l'aperçu d'un document.

Le chemin complet d'un fichier est `$HOME\Desktop\projet deep\` suivi du chemin indiqué.

> Fermer les fichiers `.env` avant de partager l'écran.

## Réponses rapides

| Si le jury demande… | Ouvrir | Détail |
|---|---|---|
| le pipeline | `stages` ([`dvc.yaml`, l. 10–114](../../dvc.yaml#L10-L114)) | [E4.1](#e4-1) |
| les réglages du modèle | `train` ([`params.yaml`, l. 17–26](../../params.yaml#L17-L26)) | [E4.2](#e4-2) |
| l'architecture du réseau | `build_model` ([`src/models/architecture.py`, l. 6–18](../../src/models/architecture.py#L6-L18)) | [E3.1](#e3-1) |
| la perte | `SegLoss` ([`src/models/train.py`, l. 59–76](../../src/models/train.py#L59-L76)) | [E3.1](#e3-1) |
| le mIoU | `metrics_from_confusion` ([`src/models/metrics.py`, l. 39–77](../../src/models/metrics.py#L39-L77)) | [E3.4](#e3-4) |
| la route `/predict` | [`backend/app/main.py`, l. 496](../../backend/app/main.py#L496) | [E5.1](#e5-1) |
| l'envoi d'image | `DetectionWorkspace` ([`…/components/detection/detection-workspace.tsx`, l. 70–775](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx#L70-L775)) | [F3](#f3) |
| la connexion | `LoginForm` ([`…/components/auth/login-form.tsx`, l. 20–119](../../frontend/smartmunicipality-ai-redesign/components/auth/login-form.tsx#L20-L119)) | [F1](#f1) |
| la vérification du jeton | `SupabaseJWTVerifier.verify` ([`backend/app/auth.py`, l. 116–154](../../backend/app/auth.py#L116-L154)) | [F2](#f2) |
| le Dockerfile de l'API | [`backend/Dockerfile`, l. 30–53](../../backend/Dockerfile#L30-L53) | [E5.2](#e5-2) |
| la CI | `ml` ([`.github/workflows/ci-tests.yml`, l. 40–81](../../.github/workflows/ci-tests.yml#L40-L81)) | [E7.1](#e7-1) |
| le retour arrière | `rollback` ([`deploy/deploy.py`, l. 146–153](../../deploy/deploy.py#L146-L153)) | [E8.3](#e8-3) |
| la planification | `SCHEDULES` ([`src/flows/serve.py`, l. 16–21](../../src/flows/serve.py#L16-L21)) | [E6.1](#e6-1) |
| ce qui bloque un réentraînement | `refusal` ([`src/flows/retraining.py`, l. 77–85](../../src/flows/retraining.py#L77-L85)) | [E6.3](#e6-3) |
| la détection du drift | `detect` ([`src/monitoring/drift.py`, l. 116–141](../../src/monitoring/drift.py#L116-L141)) | [E9.3](#e9-3) |
| les alertes | [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) | [E9.4](#e9-4) |
| les journaux | `JsonFormatter` ([`backend/app/monitoring.py`, l. 56–68](../../backend/app/monitoring.py#L56-L68)) | [E9.1](#e9-1) |

Vue d'ensemble des statuts : [02](02_audit_cahier_des_charges.md). Toutes les URL `localhost` supposent les conteneurs
démarrés sur ce poste.


## Étape 1 — Cadrage et données (cahier p. 2)

<a id="e1-1"></a>

### Exigence E1.1 : Définir le problème métier et les métriques de succès

**Statut : VALIDÉ ET TESTÉ.** Problème et métriques de succès définis, calculés et testés.

**Question possible** : « Quel problème résolvez-vous, et comment savez-vous que c'est réussi ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`README.md`](../../README.md#L3) | texte « Plateforme d'inspection de la voirie » | 3 | présentation du besoin et de la tâche |
| [`docs/03_experiences_R1_R4.md`](../../docs/03_experiences_R1_R4.md#L56) | texte « 3. Critère de sélection » | 56 | le critère retenu : mIoU hors fond sur la validation |
| [`src/models/metrics.py`](../../src/models/metrics.py#L39-L77) | `metrics_from_confusion` | 39–77 | calcule ce critère |

- **Ouvrir** : `Ctrl+P`, puis `README.md:3`
- **À montrer** : Slide 2 de la présentation, puis le critère de sélection dans la documentation.
- **À expliquer** : Une commune reçoit des photos de chaussée et veut localiser fissures et nids-de-poule. On mesure le recouvrement entre défauts prédits et défauts annotés, sans compter le fond, car « tout est fond » donnerait déjà 98 % d'exactitude.
- **Résultat attendu** : L'auditoire comprend pourquoi l'exactitude est trompeuse et pourquoi on parle de mIoU hors fond.
- **Test** : `test_known_confusion` ([`tests/test_metrics.py`, l. 15–28](../../tests/test_metrics.py#L15-L28)) : la métrique est juste sur un exemple calculé à la main.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : mIoU validation 0,5412 et test 0,5323, dans [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) et [`reports/final_test/report.md`](../../reports/final_test/report.md).
- **Limite, à ne pas prétendre** : Aucun **niveau minimal** de mIoU n'a été fixé au départ (critères : `docs/03`, partie 8). Ne pas dire « l'objectif est atteint » : dire « voici la performance mesurée et ses limites ».

<a id="e1-2"></a>

### Exigence E1.2 : Collecter et inventorier les données

**Statut : VALIDÉ ET TESTÉ.** Audit exécuté, rapports versionnés, règles testées.

**Question possible** : « D'où viennent vos images, combien y en a-t-il, et les avez-vous contrôlées ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/data/audit.py`](../../src/data/audit.py#L27-L49) | `inventory` | 27–49 | compte fichiers, formats et dimensions |
| [`src/data/audit.py`](../../src/data/audit.py#L107-L189) | `check` | 107–189 | contrôle paires, couleurs et dimensions |
| [`src/data/audit.py`](../../src/data/audit.py#L224-L305) | `duplicates` | 224–305 | cherche les quasi-doublons entre train, validation et test |
| [`src/data/leakage.py`](../../src/data/leakage.py#L99-L155) | `compute_flags` | 99–155 | signale les images proches d'une image d'entraînement |
| [`configs/dataset.yaml`](../../configs/dataset.yaml#L11-L17) | `sources` | 11–17 | liste les 6 sources |

- **Ouvrir** : `Ctrl+P`, puis `src/data/audit.py:27`
- **À montrer** : [`reports/data_audit.json`](../../reports/data_audit.json), puis la section 5 du notebook [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb).
- **À expliquer** : Jeu public Pothole Mix v2, 4 340 paires image/masque, 6 sources. On a cherché les images sans masque, les couleurs inattendues et les images trop semblables entre entraînement et test.
- **Résultat attendu** : Les nombres d'images par source et par split s'affichent.
- **Test** : `test_rules` ([`tests/test_leakage.py`, l. 55–65](../../tests/test_leakage.py#L55-L65)) : les règles de proximité donnent les drapeaux attendus.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`reports/data_audit.json`](../../reports/data_audit.json), [`reports/leakage_summary.json`](../../reports/leakage_summary.json), [`reports/near_duplicates_summary.json`](../../reports/near_duplicates_summary.json).
- **Limite, à ne pas prétendre** : 99 images de validation sur 496 et 117 images de test sur 504 sont proches d'une image d'entraînement. Le risque est mesuré et publié, pas supprimé. Ne montrer aucune image du jeu : la licence est restrictive.

<a id="e1-3"></a>

### Exigence E1.3 : Mettre en place l'environnement de développement

**Statut : VALIDÉ ET TESTÉ.** Installation rejouée sur des machines neuves par GitHub Actions.

**Question possible** : « Comment un collègue installe-t-il le projet ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`requirements.lock.txt`](../../requirements.lock.txt) | — | fichier entier | versions exactes pour Windows et Python 3.13 |
| [`docker/train/requirements.linux.lock.txt`](../../docker/train/requirements.linux.lock.txt) | — | fichier entier | mêmes versions pour Linux |
| [`backend/requirements.txt`](../../backend/requirements.txt) | — | fichier entier | dépendances de l'API seule, sans PyTorch |
| [`frontend/smartmunicipality-ai-redesign/package.json`](../../frontend/smartmunicipality-ai-redesign/package.json#L5) | texte « "scripts" » | 5 | commandes du frontend |
| [`.flake8`](../../.flake8) | — | fichier entier | règles de style Python |

- **Ouvrir** : `Ctrl+P`, puis `requirements.lock.txt`
- **À montrer** : La section « Prérequis » du README, puis le fichier verrouillé.
- **À expliquer** : Trois environnements séparés : pipeline ML, API légère, frontend. Les versions sont figées pour que tout le monde ait le même résultat.
- **Résultat attendu** : `python --version` affiche 3.13 dans l'environnement `.venv`.
- **Test** : L'installation est refaite à chaque exécution de la CI, jobs `ml`, `backend` et `frontend`.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : CI [`docs/06_deploiement.md`, l. 119](../../docs/06_deploiement.md#L119) : 7 jobs réussis sur 7.
- **Limite, à ne pas prétendre** : Installation jamais essayée sur le poste d'un autre membre. Evidently vit à part ([`requirements-evidently.txt`](../../requirements-evidently.txt)), car il est incompatible avec pandas 3.

<a id="e1-4"></a>

### Exigence E1.4 : Créer un dépôt Git structuré (branches, .gitignore, README, arborescence)

**Statut : VALIDÉ ET TESTÉ.** Structure en place et utilisée par la CI.

**Question possible** : « Comment votre dépôt est-il organisé ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`README.md`](../../README.md#L88) | texte « Structure du dépôt » | 88 | explique chaque dossier |
| [`.gitignore`](../../.gitignore) | — | fichier entier | exclut données, modèles, bases et fichiers `.env` |
| [`data.dvc`](../../data.dvc) | — | fichier entier | remplace les 3,9 Go de données par une référence |

- **Ouvrir** : `Ctrl+P`, puis `README.md:88`
- **À montrer** : L'arborescence dans VS Code, puis `git log --oneline -10`.
- **À expliquer** : `src/` pour le ML, `backend/` pour l'API, `frontend/` pour l'interface, `tests/`, `configs/`, `docs/`. Les fichiers lourds ne sont jamais dans Git.
- **Résultat attendu** : 395 fichiers suivis, 24 commits, 2 branches.
- **Test** : Pas de test dédié ; la CI clone le dépôt et utilise cette structure à chaque push.
- **Interface / URL** : GitHub, <https://github.com/AWHind/smartmunicipality-ai>
- **Preuve** : Branche `finalisation/smartmunicipality-ai` au commit `1ad86c8`, identique en local et sur GitHub.
- **Limite, à ne pas prétendre** : `main` est encore au commit `693cbef` : tout le travail récent est sur la branche, **non fusionné**.


## Étape 2 — Exploration et versionnement (cahier p. 2)

<a id="e2-1"></a>

### Exigence E2.1 : Réaliser l'analyse exploratoire (EDA)

**Statut : VALIDÉ ET TESTÉ.** Notebook exécuté, avec une cellule de vérification croisée.

**Question possible** : « Qu'avez-vous appris de vos données avant d'entraîner ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) | — | fichier entier | notebook exécuté, 24 cellules, graphiques conservés |
| [`docs/02_donnees.md`](../../docs/02_donnees.md#L3) | texte « Exploration (EDA) » | 3 | résume chaque constat et la décision prise |

- **Ouvrir** : `Ctrl+P`, puis `notebooks/01_eda.ipynb`
- **À montrer** : Le notebook, sections 1, 3 et 5.
- **À expliquer** : Moins de 2,5 % des pixels sont des défauts, d'où une perte pondérée. Les tailles vont de 0,16 à 12 mégapixels, d'où un redimensionnement. Les sources sont très inégales, d'où des résultats publiés aussi par source.
- **Résultat attendu** : Les graphiques s'affichent sans relancer le notebook.
- **Test** : Contrôle dans le notebook, section 6 : il recompte les pixels des 496 masques de validation et retrouve les valeurs de l'audit. Aucun test automatique.
- **Interface / URL** : VS Code
- **Preuve** : Sorties enregistrées dans les 11 cellules de code.
- **Limite, à ne pas prétendre** : Ne pas relancer le notebook devant le jury : il lit les données locales.

<a id="e2-2"></a>

### Exigence E2.2 : Préparer les variables de façon reproductible (feature engineering)

**Statut : VALIDÉ ET TESTÉ.** Code déterministe, testé des deux côtés.

**Question possible** : « Quelles transformations appliquez-vous, et sont-elles identiques à l'entraînement et en service ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/data/prepare.py`](../../src/data/prepare.py#L82-L138) | `main` | 82–138 | convertit les masques couleur en classes 0, 1, 2 et écrit le manifeste |
| [`src/data/prepare.py`](../../src/data/prepare.py#L57-L79) | `build_decoder` | 57–79 | table de conversion couleur → classe |
| [`src/data/dataset.py`](../../src/data/dataset.py#L22-L31) | `build_transform` | 22–31 | redimensionnement 512 × 512, normalisation, augmentations |
| [`src/data/dataset.py`](../../src/data/dataset.py#L39-L72) | `SegDataset` | 39–72 | charge une paire image/masque |
| [`backend/app/inference.py`](../../backend/app/inference.py#L70-L80) | `preprocess` | 70–80 | même prétraitement côté API |

- **Ouvrir** : `Ctrl+P`, puis `src/data/prepare.py:82`
- **À montrer** : `build_transform`, puis `preprocess` côte à côte.
- **À expliquer** : En segmentation, les variables sont les pixels. Les augmentations ne s'appliquent qu'à l'entraînement. L'API refait exactement le même redimensionnement et la même normalisation.
- **Résultat attendu** : On retrouve la taille 512 et les mêmes moyennes ImageNet dans les deux fichiers.
- **Tests** :
  - `test_augmentation_only_on_train` ([`tests/test_dataset.py`, l. 21–26](../../tests/test_dataset.py#L21-L26)) : pas d'augmentation en validation.
  - `test_parity_preprocessing_and_logits_on_validation` ([`backend/tests/test_inference.py`, l. 227–258](../../backend/tests/test_inference.py#L227-L258)) : l'API et le pipeline donnent les mêmes sorties (données réelles : test local seulement).
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : 254 tests API sur 254 en local.
- **Limite, à ne pas prétendre** : Une différence existe : l'API redresse les photos selon l'orientation EXIF (`decode_image` ([`backend/app/inference.py`, l. 44–67](../../backend/app/inference.py#L44-L67))), l'entraînement non (`SegDataset.__getitem__` ([`src/data/dataset.py`, l. 63–72](../../src/data/dataset.py#L63-L72))). Choix volontaire et testé, sans effet mesuré sur la précision.

<a id="e2-3"></a>

### Exigence E2.3 : Versionner données et artefacts avec DVC

**Statut : VALIDÉ ET TESTÉ.** Récupération réellement essayée, empreintes comparées.

**Question possible** : « Comment retrouvez-vous les données exactes d'un ancien modèle ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`data.dvc`](../../data.dvc) | — | fichier entier | empreinte des 13 024 fichiers de données |
| [`models/checkpoints.dvc`](../../models/checkpoints.dvc) | — | fichier entier | empreinte des 4 checkpoints |
| [`models/onnx/R1_unet_resnet34_shapefix.onnx.dvc`](../../models/onnx/R1_unet_resnet34_shapefix.onnx.dvc) | — | fichier entier | empreinte du modèle servi |
| [`dvc.lock`](../../dvc.lock) | — | fichier entier | empreintes des entrées et sorties de chaque étape |
| [`src/utils/config.py`](../../src/utils/config.py#L38-L43) | `dvc_data_md5` | 38–43 | inscrit la version des données dans chaque run |

- **Ouvrir** : `Ctrl+P`, puis `data.dvc`
- **À montrer** : [`data.dvc`](../../data.dvc) : 5 lignes pour 3,9 Go.
- **À expliquer** : Git garde une petite empreinte, DVC garde les gros fichiers. Le même commit redonne donc les mêmes données et le même modèle.
- **Résultat attendu** : `dvc status data.dvc` répond « Data and pipelines are up to date ».
- **Test** : `test_outputs_never_overlap_existing_artifacts` ([`tests/test_dvc_pipeline.py`, l. 49–59](../../tests/test_dvc_pipeline.py#L49-L59)) : le pipeline n'écrase pas les artefacts existants.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Clone de test : 4 342 fichiers récupérés à l'identique, [`docs/05_dvc_et_mlflow.md`, l. 134](../../docs/05_dvc_et_mlflow.md#L134).
- **Limite, à ne pas prétendre** : Récupération testée sur le **même PC**. Ne pas dire « testé sur une autre machine ».

<a id="e2-4"></a>

### Exigence E2.4 : Configurer un stockage distant DVC

**Statut : VALIDÉ ET TESTÉ.** Envoi et récupération effectués, avec contrôle des empreintes.

**Question possible** : « Où sont stockées vos données ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`.dvc/config`](../../.dvc/config) | — | fichier entier | déclare les deux remotes `storage` et `models` |
| [`docs/05_dvc_et_mlflow.md`](../../docs/05_dvc_et_mlflow.md#L77) | texte « Remotes » | 77 | explique les chemins selon la machine |

- **Ouvrir** : `Ctrl+P`, puis `.dvc/config`
- **À montrer** : [`.dvc/config`](../../.dvc/config). Ne pas ouvrir `.dvc/config.local`, propre à ce poste.
- **À expliquer** : Deux dossiers Google Drive privés : un pour les données, un pour les modèles. Chaque machine indique son propre chemin dans un fichier ignoré par Git.
- **Résultat attendu** : `dvc remote list` affiche deux remotes.
- **Test** : Pas de test automatique ; contrôle exécuté : `dvc push` puis `dvc pull` dans un clone vide.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`docs/05_dvc_et_mlflow.md`, l. 127](../../docs/05_dvc_et_mlflow.md#L127).
- **Limite, à ne pas prétendre** : Remote privé : GitHub ne peut pas y accéder, donc la CI tourne avec un **modèle factice**.

<a id="e2-5"></a>

### Exigence E2.5 : Versionner les premiers notebooks

**Statut : VALIDÉ ET TESTÉ.** Fichiers présents et versionnés ; l'exigence ne demande rien de plus.

**Question possible** : « Où sont vos notebooks, et que contiennent-ils ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) | — | fichier entier | exploration, sorties conservées |
| [`notebooks/colab_train.ipynb`](../../notebooks/colab_train.ipynb) | — | fichier entier | procédure d'entraînement de R1 à R4 sur Colab |

- **Ouvrir** : `Ctrl+P`, puis `notebooks/01_eda.ipynb`
- **À montrer** : La liste du dossier `notebooks/` et les titres de `colab_train.ipynb`.
- **À expliquer** : Le premier explore les données. Le second documente comment les modèles ont été entraînés sur GPU.
- **Résultat attendu** : Deux notebooks suivis par Git.
- **Test** : Pas de test : fichiers versionnés, `git log -- notebooks` affiche 3 commits.
- **Interface / URL** : VS Code
- **Preuve** : Commits `4272758`, `8ad267c`, `03ae31f`.
- **Limite, à ne pas prétendre** : Les sorties du notebook Colab **n'ont pas été conservées**. Les preuves d'entraînement sont dans MLflow. Ne jamais l'exécuter : il contient les commandes d'entraînement.


## Étape 3 — Modélisation et suivi (cahier p. 2-3)

<a id="e3-1"></a>

### Exigence E3.1 : Développer des modèles baseline

**Statut : VALIDÉ ET TESTÉ.** Quatre modèles entraînés en novembre 2026 sur Colab et Kaggle, évalués et comparés.

**Question possible** : « Quels modèles avez-vous comparés ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/models/architecture.py`](../../src/models/architecture.py#L6-L18) | `build_model` | 6–18 | construit U-Net ou DeepLabV3+ |
| [`src/models/train.py`](../../src/models/train.py#L59-L76) | `SegLoss` | 59–76 | pertes : entropie croisée pondérée, Dice, ou les deux |
| [`configs/r1_unet_wce_dice.yaml`](../../configs/r1_unet_wce_dice.yaml) | — | fichier entier | R1, modèle retenu |
| [`configs/r2_deeplabv3plus_wce_dice.yaml`](../../configs/r2_deeplabv3plus_wce_dice.yaml) | — | fichier entier | R2, autre architecture |
| [`configs/r3_unet_wce.yaml`](../../configs/r3_unet_wce.yaml) | — | fichier entier | R3, perte WCE seule : le plus simple, joue le rôle de baseline |
| [`configs/r4_unet_dice.yaml`](../../configs/r4_unet_dice.yaml) | — | fichier entier | R4, perte Dice seule |

- **Ouvrir** : `Ctrl+P`, puis `src/models/architecture.py:6`
- **À montrer** : Le tableau du plan expérimental, [`docs/03_experiences_R1_R4.md`, l. 8](../../docs/03_experiences_R1_R4.md#L8).
- **À expliquer** : R1 et R2 comparent deux architectures à perte égale. R1, R3 et R4 comparent trois pertes à architecture égale. Tout le reste est identique.
- **Résultat attendu** : Quatre lignes : R1 à R4.
- **Test** : `test_forward_shape` ([`tests/test_models.py`, l. 16–23](../../tests/test_models.py#L16-L23)) : les deux architectures produisent une sortie de bonne taille.
- **Interface / URL** : MLflow, <http://127.0.0.1:5001>
- **Preuve** : Quatre runs terminés dans MLflow ; résultats dans [`reports/final_test/summary_global.csv`](../../reports/final_test/summary_global.csv).
- **Limite, à ne pas prétendre** : Aucun modèle n'est officiellement nommé « baseline » dans le projet. Une seule graine par configuration.

<a id="e3-2"></a>

### Exigence E3.2 : Suivre et comparer les expériences avec MLflow

**Statut : VALIDÉ ET TESTÉ.** Runs réels présents dans la base.

**Question possible** : « Comment comparez-vous vos entraînements ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/utils/config.py`](../../src/utils/config.py#L46-L53) | `setup_mlflow` | 46–53 | relie le code à la base MLflow locale |
| [`src/models/train.py`](../../src/models/train.py#L228-L241) | `start_mlflow_run` | 228–241 | ouvre ou reprend un run |
| [`src/models/train.py`](../../src/models/train.py#L325) | texte « mlflow.log_params » | 325 | enregistre la configuration |
| [`src/models/train.py`](../../src/models/train.py#L408) | texte « mlflow.log_metrics » | 408 | enregistre les métriques à chaque époque |

- **Ouvrir** : `Ctrl+P`, puis `src/utils/config.py:46`
- **À montrer** : Expérience `smartmunicipality-roads`, cocher R1 à R4, bouton *Compare*.
- **À expliquer** : Chaque run garde ses réglages, sa version de code, sa version de données et ses métriques. On compare donc à conditions connues.
- **Résultat attendu** : R1 arrive en tête avec `best_val_miou_fg` = 0,5412.
- **Test** : `test_train_creates_unique_run_dir_and_files` ([`tests/test_pipeline.py`, l. 21–48](../../tests/test_pipeline.py#L21-L48)) : un run est créé avec ses fichiers (doublure sans apprentissage).
- **Interface / URL** : MLflow, <http://127.0.0.1:5001>
- **Preuve** : 6 expériences, 12 runs lus dans la base ; capture [`docs/images/mlflow_runs.png`](../../docs/images/mlflow_runs.png).
- **Limite, à ne pas prétendre** : Un premier run R3 a le statut `KILLED` (session Colab coupée) : le dire si on le voit. Base locale, pas de serveur partagé.

<a id="e3-3"></a>

### Exigence E3.3 : Utiliser le Model Registry (enregistrement, staging, promotion)

**Statut : VALIDÉ ET TESTÉ.** Alias réels présents, règles testées.

**Question possible** : « Comment un modèle passe-t-il de « candidat » à « production » ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/models/register_onnx_mlflow.py`](../../src/models/register_onnx_mlflow.py#L359-L445) | `register_variant` | 359–445 | enregistre le modèle ONNX et ses tags |
| [`src/models/register_onnx_mlflow.py`](../../src/models/register_onnx_mlflow.py#L462-L532) | `verify` | 462–532 | compare les empreintes des copies |
| [`src/models/promote.py`](../../src/models/promote.py#L39-L51) | `problems` | 39–51 | liste les raisons de refuser une promotion |
| [`src/models/promote.py`](../../src/models/promote.py#L54-L66) | `promote` | 54–66 | pose l'alias `production` |
| [`src/models/promote.py`](../../src/models/promote.py#L69-L79) | `rollback` | 69–79 | rétablit la version précédente |

- **Ouvrir** : `Ctrl+P`, puis `src/models/register_onnx_mlflow.py:359`
- **À montrer** : Onglet *Models*, `SmartMunicipality-R1-ONNX-FP32`, version 1.
- **À expliquer** : Trois alias : `candidate`, `staging`, `production`. La promotion est refusée si le modèle n'est pas en staging, si la parité ONNX n'est pas prouvée, ou si le fichier diffère de celui que l'API sert.
- **Résultat attendu** : Les trois alias sont sur la version 1 de R1.
- **Tests** :
  - `test_only_the_staging_and_served_version_is_promoted` ([`tests/test_promote.py`, l. 37–46](../../tests/test_promote.py#L37-L46)) : refus des versions non conformes.
  - `test_promotion_then_rollback` ([`tests/test_promote.py`, l. 49–61](../../tests/test_promote.py#L49-L61)) : promotion puis retour arrière sur une base temporaire.
- **Interface / URL** : MLflow, onglet Models, <http://127.0.0.1:5001/#/models>
- **Preuve** : Alias posé le 14/12/2026, [`docs/08_reentrainement.md`, l. 71](../../docs/08_reentrainement.md#L71).
- **Limite, à ne pas prétendre** : Alias `production` ≠ application en production. L'API **ne lit pas** MLflow. Le vrai `rollback` refuserait : il n'existe pas encore de version précédente.

<a id="e3-4"></a>

### Exigence E3.4 : Choisir des métriques d'évaluation adaptées

**Statut : VALIDÉ ET TESTÉ.** Métriques testées, résultats enregistrés et recalculés.

**Question possible** : « Pourquoi le mIoU hors fond, et que vaut votre modèle ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/models/metrics.py`](../../src/models/metrics.py#L20-L36) | `run_eval` | 20–36 | parcourt les images et remplit la matrice de confusion |
| [`src/models/metrics.py`](../../src/models/metrics.py#L39-L77) | `metrics_from_confusion` | 39–77 | IoU, Dice, précision et rappel par classe |
| [`src/pipeline/evaluate_stage.py`](../../src/pipeline/evaluate_stage.py#L36-L57) | `main` | 36–57 | évalue R1 sur la validation, jamais sur le test |
| [`src/models/test.py`](../../src/models/test.py#L414-L483) | `bootstrap_paired` | 414–483 | intervalles de confiance sur le test |

- **Ouvrir** : `Ctrl+P`, puis `src/models/metrics.py:20`
- **À montrer** : [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json), puis le tableau de [`reports/final_test/report.md`](../../reports/final_test/report.md).
- **À expliquer** : L'IoU divise la zone commune par la zone totale. On choisit le modèle sur la validation et on mesure une seule fois sur le test. R2 est légèrement devant au test, mais l'écart n'est pas établi (p = 0,66).
- **Résultat attendu** : mIoU 0,5412 en validation ; 0,5323 au test, intervalle 0,5140 à 0,5512.
- **Tests** :
  - `test_known_confusion` ([`tests/test_metrics.py`, l. 15–28](../../tests/test_metrics.py#L15-L28)) : valeurs vérifiées à la main.
  - `test_bootstrap_reproducible_and_paired` ([`tests/test_final_test.py`, l. 293–324](../../tests/test_final_test.py#L293-L324)) : intervalles reproductibles.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`reports/final_test/selection_by_validation.json`](../../reports/final_test/selection_by_validation.json), écrit avant l'inférence sur le test.
- **Limite, à ne pas prétendre** : Ne pas annoncer « 98 % de précision » : c'est l'exactitude par pixel, trompeuse ici. La performance est moyenne, surtout sur les fissures (IoU 0,459 en validation).

<a id="e3-5"></a>

### Exigence E3.5 : Réaliser une validation croisée

**Statut : NON RÉALISÉ VOLONTAIREMENT.** Décision volontaire, documentée avec ses raisons et son coût.

**Question possible** : « Pourquoi n'avez-vous pas fait de validation croisée ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/03_experiences_R1_R4.md`](../../docs/03_experiences_R1_R4.md#L123) | texte « Validation croisée » | 123 | explique le choix |
| [`src/models/test.py`](../../src/models/test.py#L414-L483) | `bootstrap_paired` | 414–483 | ce qui est fait à la place pour mesurer l'incertitude |

- **Ouvrir** : `Ctrl+P`, puis `docs/03_experiences_R1_R4.md:123`
- **À montrer** : Le tableau de justification dans la documentation.
- **À expliquer** : Des images de la même route se ressemblent. Les mélanger au hasard gonflerait les scores. On garde les splits publiés avec le jeu de données, et on estime l'incertitude par bootstrap. Faire 5 plis aurait demandé 20 entraînements au lieu de 4.
- **Résultat attendu** : Le jury voit un choix argumenté, pas un oubli.
- **Test** : Aucun : la fonctionnalité n'existe pas.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Décision écrite dans la documentation.
- **Limite, à ne pas prétendre** : Dire clairement « non réalisée ». Le bootstrap ne mesure pas la variation due à un nouvel entraînement.


## Étape 4 — Pipeline et tests (cahier p. 3)

<a id="e4-1"></a>

### Exigence E4.1 : Écrire dvc.yaml : préparation → entraînement → évaluation

**Statut : VALIDÉ ET TESTÉ.** Étapes actives exécutées ; étapes gelées enregistrées et testées.

**Question possible** : « Montrez votre pipeline de bout en bout. »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`dvc.yaml`](../../dvc.yaml#L11-L24) | `prepare` | 11–24 | prépare les masques (gelé) |
| [`dvc.yaml`](../../dvc.yaml#L26-L52) | `train` | 26–52 | entraîne R1 (gelé) |
| [`dvc.yaml`](../../dvc.yaml#L54-L81) | `evaluate` | 54–81 | calcule les métriques de validation |
| [`dvc.yaml`](../../dvc.yaml#L83-L114) | `export_onnx` | 83–114 | produit le modèle ONNX et vérifie la parité |
| [`src/pipeline/__init__.py`](../../src/pipeline/__init__.py#L104-L112) | `load_verified_checkpoint` | 104–112 | refuse un modèle dont l'empreinte a changé |
| [`src/pipeline/export_stage.py`](../../src/pipeline/export_stage.py#L23-L75) | `main` | 23–75 | code de la dernière étape |

- **Ouvrir** : `Ctrl+P`, puis `dvc.yaml:11`
- **À montrer** : [`dvc.yaml`](../../dvc.yaml), puis `dvc dag`, `dvc status` et `dvc repro --dry`.
- **À expliquer** : Chaque étape déclare ses entrées, sa commande et ses sorties. DVC ne relance que ce qui a changé. `frozen: true` empêche tout réentraînement par accident.
- **Résultat attendu** : « Data and pipelines are up to date ».
- **Tests** :
  - `test_train_stage_is_frozen_and_protected` ([`tests/test_dvc_pipeline.py`, l. 41–46](../../tests/test_dvc_pipeline.py#L41-L46)) : l'entraînement est gelé.
  - `test_training_refused_without_authorisation` ([`tests/test_dvc_pipeline.py`, l. 181–190](../../tests/test_dvc_pipeline.py#L181-L190)) : et refusé sans autorisation.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`dvc.lock`](../../dvc.lock), [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json), [`reports/pipeline/parity.json`](../../reports/pipeline/parity.json).
- **Limite, à ne pas prétendre** : Le pipeline n'a pas ré-entraîné R1 : le checkpoint Colab a été **importé**. Ne jamais taper `dvc repro` sans `--dry` devant le jury.

<a id="e4-2"></a>

### Exigence E4.2 : Centraliser les paramètres dans params.yaml

**Statut : VALIDÉ ET TESTÉ.** Fichier utilisé par le pipeline et vérifié par un test.

**Question possible** : « Où changer un réglage du modèle ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`params.yaml`](../../params.yaml#L17-L26) | `train` | 17–26 | époques, lot, taux d'apprentissage, perte, patience |
| [`params.yaml`](../../params.yaml#L8-L12) | `data` | 8–12 | taille d'image, manifeste |
| [`params.yaml`](../../params.yaml#L31-L33) | `checkpoint` | 31–33 | empreinte du modèle attendu |
| [`src/pipeline/__init__.py`](../../src/pipeline/__init__.py#L65-L84) | `config_differences` | 65–84 | détecte un écart entre ce fichier et le checkpoint |

- **Ouvrir** : `Ctrl+P`, puis `params.yaml:17`
- **À montrer** : Les 33 lignes de [`params.yaml`](../../params.yaml).
- **À expliquer** : Un seul fichier pour tous les réglages. Si quelqu'un le change sans réentraîner, l'évaluation échoue au lieu de mentir.
- **Résultat attendu** : `epochs: 30`, `batch_size: 8`, `lr: 0.0003`, `seed: 42`.
- **Test** : `test_params_match_r1_config` ([`tests/test_dvc_pipeline.py`, l. 75–81](../../tests/test_dvc_pipeline.py#L75-L81)) : identique à la configuration de R1.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Stage `evaluate` exécuté avec ces paramètres.
- **Limite, à ne pas prétendre** : Les réglages R2 à R4 sont dans `configs/`, pas dans ce fichier.

<a id="e4-3"></a>

### Exigence E4.3 : Écrire un Dockerfile d'entraînement

**Statut : IMPLÉMENTÉ MAIS NON TESTÉ.** L'image est construite et contrôlée, mais sa fonction principale n'a jamais été exécutée.

**Question possible** : « Peut-on entraîner dans un conteneur ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docker/train/Dockerfile`](../../docker/train/Dockerfile#L17-L33) | — | 17–33 | installe les dépendances verrouillées |
| [`docker/train/Dockerfile`](../../docker/train/Dockerfile#L36-L67) | — | 36–67 | image finale, sans données ni modèle, utilisateur non root |
| [`docker-compose.train.yml`](../../docker-compose.train.yml#L17-L56) | `train` | 17–56 | lancement avec données en lecture seule |
| [`src/pipeline/train_stage.py`](../../src/pipeline/train_stage.py#L19-L41) | `main` | 19–41 | refuse de démarrer sans `ALLOW_TRAINING=1` |

- **Ouvrir** : `Ctrl+P`, puis `docker/train/Dockerfile:17`
- **À montrer** : La dernière ligne du Dockerfile : la commande par défaut affiche seulement les versions.
- **À expliquer** : L'image fournit l'environnement complet. Elle ne lance aucun entraînement par défaut. Les données ne sont jamais copiées dedans.
- **Résultat attendu** : La CI affiche « Contrôler l'image d'entraînement (aucun entraînement) » en vert.
- **Test** : [`.github/workflows/ci-tests.yml`, l. 325](../../.github/workflows/ci-tests.yml#L325) : versions, `pip check` et refus d'entraîner.
- **Interface / URL** : GitHub Actions, job docker, <https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853>
- **Preuve** : Image construite en CI et en local.
- **Limite, à ne pas prétendre** : **Aucun entraînement n'a jamais tourné dans ce conteneur.** La variante GPU et le fichier Compose d'entraînement n'ont pas été essayés.

<a id="e4-4"></a>

### Exigence E4.4 : Écrire des tests unitaires ML (données, features, modèle)

**Statut : VALIDÉ ET TESTÉ.** Tests verts sur GitHub.

**Question possible** : « Que testez-vous dans la partie ML ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`tests/test_dataset.py`](../../tests/test_dataset.py#L9-L18) | `test_shapes_types_and_values` | 9–18 | données |
| [`tests/test_dataset.py`](../../tests/test_dataset.py#L59-L65) | `test_mask_resize_is_nearest` | 59–65 | features : les classes ne sont pas mélangées |
| [`tests/test_models.py`](../../tests/test_models.py#L26-L34) | `test_losses_finite_and_differentiable` | 26–34 | modèle et pertes |
| [`tests/conftest.py`](../../tests/conftest.py#L69-L91) | `forbid_training` | 69–91 | fait échouer tout entraînement réel pendant les tests |

- **Ouvrir** : `Ctrl+P`, puis `tests/test_dataset.py:9`
- **À montrer** : `test_known_confusion` ([`tests/test_metrics.py`, l. 15–28](../../tests/test_metrics.py#L15-L28)), le plus facile à expliquer.
- **À expliquer** : Les tests utilisent de petites images artificielles. Un garde-fou interdit tout vrai entraînement.
- **Résultat attendu** : CI, job `ml` : 123 réussis, 4 ignorés.
- **Test** : `test_real_optimizer_step_is_refused` ([`tests/test_no_training.py`, l. 12–18](../../tests/test_no_training.py#L12-L18)) : le garde-fou fonctionne.
- **Interface / URL** : GitHub Actions, job ml, <https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853>
- **Preuve** : Résumé du job sur GitHub.
- **Limite, à ne pas prétendre** : 4 tests ignorés en CI : PyJWT absent de ce job, checkpoint absent, et 2 tests qui entraînent réellement, toujours exclus.


## Étape 5 — API et conteneur (cahier p. 3)

<a id="e5-1"></a>

### Exigence E5.1 : Développer une API de prédiction

**Statut : VALIDÉ ET TESTÉ.** Tests verts et usage réel sur le staging.

**Question possible** : « Que se passe-t-il quand une image arrive dans l'API ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/main.py`](../../backend/app/main.py#L263-L569) | `create_app` | 263–569 | crée l'application et déclare les routes |
| [`backend/app/main.py`](../../backend/app/main.py#L496) | texte « "/predict", » | 496 | route de prédiction |
| [`backend/app/main.py`](../../backend/app/main.py#L138-L154) | `_read_upload` | 138–154 | lit le fichier et refuse plus de 15 Mo |
| [`backend/app/inference.py`](../../backend/app/inference.py#L321-L362) | `SegmentationEngine.predict_array` | 321–362 | prétraitement, modèle, post-traitement |
| [`backend/app/inference.py`](../../backend/app/inference.py#L109-L172) | `extract_regions` | 109–172 | transforme le masque en zones avec cadre, contour et confiance |
| [`backend/app/schemas.py`](../../backend/app/schemas.py#L108-L120) | `PredictResponse` | 108–120 | forme exacte de la réponse |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/main.py:263`
- **À montrer** : Swagger, route `POST /predict`, puis `predict_array`.
- **À expliquer** : L'API lit l'image, la redimensionne en 512 × 512, calcule la classe de chaque pixel avec ONNX Runtime, remet le masque à la taille d'origine, puis renvoie les zones et les statistiques en JSON.
- **Résultat attendu** : Réponse 200 avec `detections`, `class_stats`, `timing` ; sans jeton : 401.
- **Tests** :
  - `test_predict_valid_image` ([`backend/tests/test_api.py`, l. 173–187](../../backend/tests/test_api.py#L173-L187)) : réponse complète sur une image valide.
  - `test_predict_invalid_image_400` ([`backend/tests/test_api.py`, l. 225–228](../../backend/tests/test_api.py#L225-L228)) : fichier invalide refusé.
- **Interface / URL** : Swagger du staging, <http://127.0.0.1:8200/docs>
- **Preuve** : 180 images de validation analysées sur le staging ; une inspection créée le 14/12/2026 à 09:22 UTC par un compte connecté.
- **Limite, à ne pas prétendre** : CPU seulement, une image à la fois. Le modèle ne reconnaît que fissure et nid-de-poule : l'API refuse `waste`.

<a id="e5-2"></a>

### Exigence E5.2 : Écrire un Dockerfile d'inférence avec image optimisée

**Statut : VALIDÉ ET TESTÉ.** Image construite en CI et en service sur le staging.

**Question possible** : « En quoi votre image est-elle optimisée ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/Dockerfile`](../../backend/Dockerfile#L19-L27) | — | 19–27 | première étape : installe les dépendances |
| [`backend/Dockerfile`](../../backend/Dockerfile#L30-L53) | — | 30–53 | image finale : code, modèle, utilisateur non root |
| [`backend/Dockerfile`](../../backend/Dockerfile#L56-L57) | — | 56–57 | contrôle de santé : le modèle doit être chargé |
| [`backend/Dockerfile.dockerignore`](../../backend/Dockerfile.dockerignore) | — | fichier entier | exclut tout ce qui est inutile |

- **Ouvrir** : `Ctrl+P`, puis `backend/Dockerfile:19`
- **À montrer** : Les deux lignes `FROM` : construction en deux étapes.
- **À expliquer** : Pas de PyTorch dans l'image, seulement ONNX Runtime. Les outils de construction restent dans la première étape. Le conteneur tourne sans droits administrateur et en lecture seule.
- **Résultat attendu** : `docker ps` affiche `(healthy)` à côté de `sm-staging-backend-1`.
- **Tests** :
  - `test_api_does_not_import_torch` ([`backend/tests/test_api.py`, l. 338–343](../../backend/tests/test_api.py#L338-L343)) : l'API n'a pas besoin de PyTorch.
  - `main` ([`.github/scripts/docker_smoke.py`, l. 71–166](../../.github/scripts/docker_smoke.py#L71-L166)) : 14 contrôles sur l'image, en CI.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Job `docker` vert ; 5 conteneurs sains sur le staging.
- **Limite, à ne pas prétendre** : En CI, l'image contient un **modèle factice** : la CI valide la construction, pas l'inférence.

<a id="e5-3"></a>

### Exigence E5.3 : Écrire des tests d'intégration de l'API (endpoints, payload, latence)

**Statut : VALIDÉ ET TESTÉ.** Trois aspects demandés couverts ; la partie « vrai modèle » est validée en local.

**Question possible** : « Comment testez-vous votre API ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/tests/test_api.py`](../../backend/tests/test_api.py#L133-L138) | `test_health_ok` | 133–138 | endpoints |
| [`backend/tests/test_api.py`](../../backend/tests/test_api.py#L195-L208) | `test_predict_response_matches_frontend_contract` | 195–208 | payload |
| [`backend/tests/test_monitoring.py`](../../backend/tests/test_monitoring.py#L456-L467) | `test_real_model_latency` | 456–467 | latence avec le vrai modèle |
| [`backend/tests/test_auth.py`](../../backend/tests/test_auth.py#L316-L350) | `test_user_b_cannot_see_or_touch_user_a_data` | 316–350 | isolation entre utilisateurs |

- **Ouvrir** : `Ctrl+P`, puis `backend/tests/test_api.py:133`
- **À montrer** : Le résumé du job `backend` sur GitHub Actions.
- **À expliquer** : Les tests envoient de vraies requêtes à l'application, avec un faux moteur rapide. D'autres tests, en local, utilisent le vrai modèle.
- **Résultat attendu** : CI : 243 réussis, 10 ignorés. En local : 254 sur 254.
- **Test** : `test_real_model_predict_matches_engine` ([`backend/tests/test_api.py`, l. 360–379](../../backend/tests/test_api.py#L360-L379)) : API et moteur donnent le même résultat.
- **Interface / URL** : GitHub Actions, job backend, <https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853>
- **Preuve** : Résumés JUnit publiés par la CI.
- **Limite, à ne pas prétendre** : Les 10 tests ignorés en CI sont ceux du vrai modèle et des vraies données. La latence réelle n'est donc mesurée qu'en local.

<a id="e5-4"></a>

### Exigence E5.4 : Fournir une documentation Swagger / OpenAPI

**Statut : VALIDÉ ET TESTÉ.** Page en service, contrat testé.

**Question possible** : « Où est la documentation de l'API ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/main.py`](../../backend/app/main.py#L263-L569) | `create_app` | 263–569 | FastAPI génère la documentation depuis le code |
| [`docs/openapi.json`](../../docs/openapi.json) | — | fichier entier | copie versionnée, 20 opérations |
| [`backend/app/schemas.py`](../../backend/app/schemas.py) | — | fichier entier | décrit chaque champ |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/main.py:263`
- **À montrer** : La page Swagger, avec la route `/predict` dépliée.
- **À expliquer** : La documentation vient du code : elle ne peut pas être en retard. Un test compare la copie versionnée au code.
- **Résultat attendu** : La page liste les routes santé, prédiction, inspections et équipes.
- **Test** : `test_published_contract_is_up_to_date` ([`backend/tests/test_openapi_doc.py`, l. 19–20](../../backend/tests/test_openapi_doc.py#L19-L20)) : la copie est à jour.
- **Interface / URL** : Swagger, <http://127.0.0.1:8200/docs>
- **Preuve** : Page ouverte pendant l'audit : réponse 200.
- **Limite, à ne pas prétendre** : Depuis Swagger, `/predict` répond 401 sans jeton : c'est voulu. Ne pas coller un vrai jeton à l'écran.


## Étape 6 — Orchestration (cahier p. 3)

<a id="e6-1"></a>

### Exigence E6.1 : Utiliser un orchestrateur pour planifier et surveiller les pipelines

**Statut : VALIDÉ ET TESTÉ.** Flows exécutés dans l'interface et testés.

**Question possible** : « Pourquoi Prefect, et que planifie-t-il ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/flows/serve.py`](../../src/flows/serve.py#L16-L21) | `SCHEDULES` | 16–21 | horaires des quatre flows |
| [`src/flows/serve.py`](../../src/flows/serve.py#L31-L37) | `main` | 31–37 | processus qui lance les flows à l'heure |
| [`src/flows/pipeline.py`](../../src/flows/pipeline.py#L54-L68) | `pipeline` | 54–68 | contrôle hebdomadaire du pipeline DVC |
| [`src/flows/drift.py`](../../src/flows/drift.py#L103-L118) | `drift` | 103–118 | contrôle quotidien du drift |

- **Ouvrir** : `Ctrl+P`, puis `src/flows/serve.py:16`
- **À montrer** : Interface Prefect, page *Deployments*.
- **À expliquer** : Prefect lance des fonctions Python à heure fixe, garde l'historique et montre les échecs. Choisi plutôt qu'Airflow car il fonctionne sous Windows sans infrastructure.
- **Résultat attendu** : Quatre déploiements nommés `planifie`.
- **Test** : `test_schedules_never_carry_an_approval` ([`tests/test_flows.py`, l. 509–524](../../tests/test_flows.py#L509-L524)) : les horaires existent et n'autorisent jamais un entraînement.
- **Interface / URL** : Prefect (à démarrer), <http://127.0.0.1:4200>
- **Preuve** : Captures [`docs/images/prefect_deployments.png`](../../docs/images/prefect_deployments.png) et [`docs/images/prefect_runs.png`](../../docs/images/prefect_runs.png).
- **Limite, à ne pas prétendre** : Le serveur est **éteint** au moment de l'audit. La planification s'arrête dès qu'on ferme les deux terminaux : ce n'est pas un service permanent.

<a id="e6-2"></a>

### Exigence E6.2 : Créer un flow d'ingestion

**Statut : VALIDÉ ET TESTÉ.** Flow exécuté et testé sur les cas valides et invalides.

**Question possible** : « Comment de nouvelles images entrent-elles dans le système ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py#L67-L75) | `find_batches` | 67–75 | repère les lots marqués `READY` |
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py#L92-L158) | `check_batch` | 92–158 | contrôle paires, couleurs, dimensions, doublons |
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py#L161-L189) | `ingestion` | 161–189 | accepte ou refuse, puis prévient le réentraînement |

- **Ouvrir** : `Ctrl+P`, puis `src/flows/ingestion.py:67`
- **À montrer** : `check_batch`, puis l'exécution dans l'interface.
- **À expliquer** : On dépose un dossier, on ajoute un fichier vide `READY`. Le flow contrôle tout et écrit un rapport. Un lot invalide est refusé avec ses raisons.
- **Résultat attendu** : Lot accepté, puis message « en attente d'une autorisation explicite ».
- **Tests** :
  - `test_ingestion_accepts_valid_batch_once_and_leaves_data_untouched` ([`tests/test_flows.py`, l. 169–181](../../tests/test_flows.py#L169-L181)) : lot valide, une seule fois.
  - `test_ingestion_rejects_invalid_batches` ([`tests/test_flows.py`, l. 184–210](../../tests/test_flows.py#L184-L210)) : lots invalides refusés.
- **Interface / URL** : Prefect (à démarrer), <http://127.0.0.1:4200>
- **Preuve** : Exécution du 14/12/2026 : 10 s, [`docs/09_demonstration.md`, l. 79](../../docs/09_demonstration.md#L79).
- **Limite, à ne pas prétendre** : Les quasi-doublons ne sont pas détectés à l'ingestion. `data/` n'est jamais modifié. Les images doivent déjà être étiquetées.

<a id="e6-3"></a>

### Exigence E6.3 : Créer un flow de réentraînement périodique

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Planification et demande testées ; l'entraînement n'a jamais tourné.

**Question possible** : « Votre modèle se réentraîne-t-il tout seul ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L165-L184) | `retraining` | 165–184 | enchaîne demande, accord, entraînement |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L62-L74) | `write_request` | 62–74 | écrit la demande avec un identifiant unique |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L77-L85) | `refusal` | 77–85 | explique pourquoi l'entraînement est refusé |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L133-L145) | `run_training` | 133–145 | lancerait l'entraînement dans un dossier isolé |

- **Ouvrir** : `Ctrl+P`, puis `src/flows/retraining.py:165`
- **À montrer** : La fonction `refusal` : trois raisons de refuser.
- **À expliquer** : Le déclenchement est automatique : chaque mois, ou dès qu'un lot est accepté ou qu'un drift apparaît avec de nouvelles images. L'entraînement attend une personne, une variable et un GPU.
- **Résultat attendu** : État `AttenteAutorisation` dans Prefect.
- **Tests** :
  - `test_blocked_without_explicit_approval` ([`tests/test_flows.py`, l. 314–327](../../tests/test_flows.py#L314-L327)) : pas d'accord, pas d'entraînement.
  - `test_approved_candidate_is_isolated` ([`tests/test_flows.py`, l. 350–388](../../tests/test_flows.py#L350-L388)) : candidat isolé (doublure, sans apprentissage).
- **Interface / URL** : Prefect (à démarrer), <http://127.0.0.1:4200>
- **Preuve** : Demande créée lors de l'essai du 14/12/2026.
- **Limite, à ne pas prétendre** : **Aucun réentraînement réel n'a été exécuté.** Dire « la demande est automatique », jamais « le réentraînement est automatique ».

<a id="e6-4"></a>

### Exigence E6.4 : Gérer les dépendances et les erreurs

**Statut : VALIDÉ ET TESTÉ.** Cas d'erreur couverts par des tests.

**Question possible** : « Que se passe-t-il si une étape échoue ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/flows/__init__.py`](../../src/flows/__init__.py#L57-L82) | `run_command` | 57–82 | délai maximal, arrête aussi les sous-processus |
| [`src/flows/__init__.py`](../../src/flows/__init__.py#L85-L92) | `report_failure` | 85–92 | écrit l'échec dans un fichier |
| [`src/flows/pipeline.py`](../../src/flows/pipeline.py#L25-L35) | `check_protections` | 25–35 | vérifie avant de lancer |
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py#L92-L158) | `check_batch` | 92–158 | deux nouvelles tentatives |

- **Ouvrir** : `Ctrl+P`, puis `src/flows/__init__.py:57`
- **À montrer** : `run_command`, puis le décorateur `retries` de `check_batch`.
- **À expliquer** : Les erreurs passagères sont réessayées. Une erreur réelle arrête la suite et reste visible. Un lot en panne n'empêche pas les autres d'être traités.
- **Résultat attendu** : L'exécution en échec apparaît en rouge dans Prefect.
- **Tests** :
  - `test_run_command_reports_failure_and_kills_children` ([`tests/test_flows.py`, l. 152–163](../../tests/test_flows.py#L152-L163)) : échec signalé.
  - `test_ingestion_retries_then_isolates_a_failing_batch` ([`tests/test_flows.py`, l. 221–241](../../tests/test_flows.py#L221-L241)) : nouvelle tentative puis isolement.
- **Interface / URL** : Prefect (à démarrer), <http://127.0.0.1:4200>
- **Preuve** : Tests `tests/test_flows.py`, verts en CI.
- **Limite, à ne pas prétendre** : Aucune notification n'est envoyée en cas d'échec : il faut regarder l'interface.


## Étape 7 — CI/CD/CT (cahier p. 3)

<a id="e7-1"></a>

### Exigence E7.1 : Mettre en place une CI : style, tests unitaires et d'intégration à chaque push

**Statut : VALIDÉ ET TESTÉ.** Exécution réelle réussie sur GitHub.

**Question possible** : « Que se passe-t-il à chaque push ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L5-L8) | — | 5–8 | déclenchement : push, pull request, manuel |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L40-L81) | `ml` | 40–81 | style et tests du pipeline |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L129-L167) | `backend` | 129–167 | style et tests de l'API |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L169-L236) | `frontend` | 169–236 | ESLint, TypeScript, Vitest, build |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L83-L127) | `compose` | 83–127 | configuration Docker et règles d'alerte |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L238-L350) | `docker` | 238–350 | construction des images et test de fumée |
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml#L352-L367) | `report` | 352–367 | bilan ; échoue si un job est ignoré |

- **Ouvrir** : `Ctrl+P`, puis `.github/workflows/ci-tests.yml:5`
- **À montrer** : L'exécution verte sur GitHub, puis le résumé des tests.
- **À expliquer** : Sept jobs s'enchaînent automatiquement. Un seul échec rend l'ensemble rouge. Le rapport affiche aussi les tests ignorés et leur raison.
- **Résultat attendu** : 7 jobs verts sur 7.
- **Test** : L'exécution elle-même : 49250529853, commit `1ad86c8`.
- **Interface / URL** : GitHub Actions, <https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853>
- **Preuve** : ML 123 réussis et 4 ignorés ; API 243 et 10 ; frontend 144 et 5 ; Docker 14 contrôles sur 14.
- **Limite, à ne pas prétendre** : Le vrai modèle n'est pas testé en CI (remote privé). Ne pas dire « la CI valide les prédictions ».

<a id="e7-2"></a>

### Exigence E7.2 : CD : construire et publier les images automatiquement

**Statut : CONFIGURÉ MAIS NON VALIDÉ.** Workflow écrit, aucune exécution sur GitHub.

**Question possible** : « Qui construit l'image livrée ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml#L35-L85) | `build` | 35–85 | récupère le modèle, construit, publie sur GHCR |
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml#L38-L41) | — | 38–41 | conditions, dont `CD_ENABLED` |

- **Ouvrir** : `Ctrl+P`, puis `.github/workflows/cd.yml:35`
- **À montrer** : Les lignes 38 à 41 : le verrou `CD_ENABLED`.
- **À expliquer** : Après une CI verte sur `main`, ce workflow construirait et publierait les images, étiquetées avec le commit. Il est prêt mais désactivé.
- **Résultat attendu** : Le jury voit un fichier complet et un verrou explicite.
- **Test** : Syntaxe vérifiée par `actionlint` ; les mêmes commandes ont été lancées à la main.
- **Interface / URL** : GitHub Actions, CD, <https://github.com/AWHind/smartmunicipality-ai/actions>
- **Preuve** : [`docs/06_deploiement.md`, l. 172](../../docs/06_deploiement.md#L172).
- **Limite, à ne pas prétendre** : **Jamais exécuté.** Il manque un runner auto-hébergé, des variables et le fichier sur `main`. Ne pas dire que des images sont sur GHCR.

<a id="e7-3"></a>

### Exigence E7.3 : CD : déployer automatiquement en staging, puis en production

**Statut : CONFIGURÉ MAIS NON VALIDÉ.** Le script est testé, l'automatisation GitHub ne l'est pas.

**Question possible** : « Comment une version arrive-t-elle en production ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml#L87-L109) | `staging` | 87–109 | déploiement en staging |
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml#L111-L118) | `production` | 111–118 | déploiement en production après approbation |
| [`deploy/deploy.py`](../../deploy/deploy.py#L121-L143) | `deploy` | 121–143 | script appelé par les deux jobs |
| [`deploy/deploy.py`](../../deploy/deploy.py#L94-L111) | `check` | 94–111 | contrôles après démarrage |

- **Ouvrir** : `Ctrl+P`, puis `.github/workflows/cd.yml:87`
- **À montrer** : La ligne qui interdit la production sans staging, [`deploy/deploy.py`, l. 124](../../deploy/deploy.py#L124).
- **À expliquer** : La production n'accepte que la version déjà saine en staging. Aujourd'hui, une personne lance ce script à la main.
- **Résultat attendu** : `python deploy/deploy.py staging status` affiche l’historique des versions saines ; la dernière est en service.
- **Test** : `test_production_accepts_only_the_version_healthy_in_staging` ([`tests/test_deploy.py`, l. 51–57](../../tests/test_deploy.py#L51-L57)) : la règle est appliquée.
- **Interface / URL** : Staging, <http://localhost:3200>
- **Preuve** : Staging réel au commit `1ad86c8` ; production essayée dans une pile temporaire, supprimée ensuite.
- **Limite, à ne pas prétendre** : Le **déclenchement automatique** n'a jamais tourné et **aucune production n'est en service**. L'approbation humaine dépend d'un réglage GitHub non créé.

<a id="e7-4"></a>

### Exigence E7.4 : CT : réentraîner sur nouvelles données ou dégradation des métriques

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Déclenchement fait et testé ; entraînement, comparaison et promotion restent manuels.

**Question possible** : « Qu'est-ce qui déclenche un nouvel entraînement ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py#L161-L189) | `ingestion` | 161–189 | nouvelles données → demande |
| [`src/flows/drift.py`](../../src/flows/drift.py#L103-L118) | `drift` | 103–118 | drift → demande |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L48-L59) | `unused_batches` | 48–59 | cherche les lots pas encore utilisés |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L77-L85) | `refusal` | 77–85 | bloque sans accord |

- **Ouvrir** : `Ctrl+P`, puis `src/flows/ingestion.py:161`
- **À montrer** : Le schéma de [`docs/08_reentrainement.md`](../../docs/08_reentrainement.md).
- **À expliquer** : Deux événements créent une demande : des données nouvelles acceptées, ou un drift accompagné de nouvelles images. On ne peut pas mesurer le vrai mIoU en service sans photos étiquetées, donc on surveille le drift à la place.
- **Résultat attendu** : Une demande apparaît, aucun entraînement ne part.
- **Tests** :
  - `test_accepted_batch_triggers_a_request_not_a_training` ([`tests/test_flows.py`, l. 394–402](../../tests/test_flows.py#L394-L402)) : données nouvelles.
  - `test_drift_triggers_a_request_only_with_new_data` ([`tests/test_flows.py`, l. 461–477](../../tests/test_flows.py#L461-L477)) : drift.
- **Interface / URL** : Prefect (à démarrer), <http://127.0.0.1:4200>
- **Preuve** : Essais du 14/12/2026.
- **Limite, à ne pas prétendre** : Pas de CT complet : accord humain obligatoire, aucun entraînement exécuté, « dégradation des métriques » remplacée par le drift.

<a id="e7-5"></a>

### Exigence E7.5 : Séparer les environnements dev, staging et production

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Dev documenté, staging en service ; production seulement essayée, puis supprimée.

**Question possible** : « Quelles différences entre vos environnements ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/06_deploiement.md`](../../docs/06_deploiement.md#L11) | texte « Environnements » | 11 | tableau des trois environnements |
| [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml) | — | fichier entier | images lues dans un registre |
| [`deploy/staging.env.example`](../../deploy/staging.env.example) | — | fichier entier | réglages du staging, sans secret |
| [`deploy/production.env.example`](../../deploy/production.env.example) | — | fichier entier | réglages de production, sans secret |
| [`backend/app/security.py`](../../backend/app/security.py#L71-L89) | `validate_security` | 71–89 | refuse une configuration dangereuse en production |

- **Ouvrir** : `Ctrl+P`, puis `docs/06_deploiement.md:11`
- **À montrer** : Le tableau des environnements, puis `docker ps`.
- **À expliquer** : Mêmes images partout, seuls les réglages changent. Chaque pile a ses ports, son réseau et ses données.
- **Résultat attendu** : La pile `sm-staging` tourne à côté de l'application habituelle (port 3000), qui en est indépendante.
- **Test** : `test_production_refuses_insecure_configuration` ([`backend/tests/test_security.py`, l. 40–63](../../backend/tests/test_security.py#L40-L63)) : configuration dangereuse refusée.
- **Interface / URL** : Staging, <http://localhost:3200>
- **Preuve** : 5 conteneurs `sm-staging-*` sains.
- **Limite, à ne pas prétendre** : `/health` du staging affiche `"environment": "production"` : c'est le **niveau de sécurité**, pas une production. La pile `sm-production` n'existe pas aujourd'hui.


## Étape 8 — Déploiement (cahier p. 4)

<a id="e8-1"></a>

### Exigence E8.1 : Déployer sur le cloud ou en local

**Statut : VALIDÉ ET TESTÉ.** Le cahier accepte le local ; pile en service et contrôlée.

**Question possible** : « Où votre application est-elle déployée ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docker-compose.yml`](../../docker-compose.yml#L28-L55) | `backend` | 28–55 | service API |
| [`docker-compose.yml`](../../docker-compose.yml#L58-L83) | `frontend` | 58–83 | service web, démarre après l'API |
| [`deploy/deploy.py`](../../deploy/deploy.py#L114-L118) | `start` | 114–118 | télécharge, démarre et attend que tout soit sain |
| [`frontend/smartmunicipality-ai-redesign/next.config.mjs`](../../frontend/smartmunicipality-ai-redesign/next.config.mjs#L18) | texte « source: '/api/backend » | 18 | relais du navigateur vers l'API |

- **Ouvrir** : `Ctrl+P`, puis `docker-compose.yml:28`
- **À montrer** : L'application sur le port 3200, puis `docker ps --filter name=sm-staging`.
- **À expliquer** : Le navigateur ne parle qu'au frontend, qui relaie vers l'API sur un réseau interne. L'API n'est visible que depuis ce poste.
- **Résultat attendu** : Page d'accueil affichée ; 5 conteneurs `healthy`.
- **Test** : `test_health_checks` ([`tests/test_deploy.py`, l. 93–101](../../tests/test_deploy.py#L93-L101)) : contrôles après déploiement.
- **Interface / URL** : Application staging, <http://localhost:3200>
- **Preuve** : Réponse 200 et modèle `R1-fp32-125c50ee` chargé, relevés pendant l'audit.
- **Limite, à ne pas prétendre** : Déploiement **local** uniquement. Aucun serveur distant, aucun cloud.

<a id="e8-2"></a>

### Exigence E8.2 : Utiliser un registry Docker

**Statut : VALIDÉ ET TESTÉ.** Publication et lecture réellement faites, en local.

**Question possible** : « Où sont vos images ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml#L6) | texte « image: ${REGISTRY » | 6 | images lues dans le registre |
| [`deploy/deploy.py`](../../deploy/deploy.py#L65-L76) | `compose` | 65–76 | passe la version à Docker Compose |

- **Ouvrir** : `Ctrl+P`, puis `docker-compose.deploy.yml:6`
- **À montrer** : http://localhost:5000/v2/_catalog dans le navigateur.
- **À expliquer** : Un registre est un dépôt d'images. Le nôtre est local. Chaque image porte le numéro du commit, jamais `latest`.
- **Résultat attendu** : La liste contient `smartmunicipality-backend` et `smartmunicipality-frontend`.
- **Test** : `test_ambiguous_tags_are_refused` ([`tests/test_deploy.py`, l. 86–90](../../tests/test_deploy.py#L86-L90)) : `latest` refusé.
- **Interface / URL** : Registre local, <http://localhost:5000/v2/_catalog>
- **Preuve** : Staging déployé depuis ce registre.
- **Limite, à ne pas prétendre** : Registre local seulement. **Rien n'a été publié sur GHCR.**

<a id="e8-3"></a>

### Exigence E8.3 : Mettre en place un mécanisme de rollback

**Statut : VALIDÉ ET TESTÉ.** Les deux retours ont été joués réellement sur le staging.

**Question possible** : « Que faites-vous si la nouvelle version est cassée ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`deploy/deploy.py`](../../deploy/deploy.py#L121-L143) | `deploy` | 121–143 | retour automatique si la version n'est pas saine |
| [`deploy/deploy.py`](../../deploy/deploy.py#L146-L153) | `rollback` | 146–153 | retour demandé à la main |
| [`src/models/promote.py`](../../src/models/promote.py#L69-L79) | `rollback` | 69–79 | retour de l'alias du modèle |

- **Ouvrir** : `Ctrl+P`, puis `deploy/deploy.py:121`
- **À montrer** : Le bloc `except DeployError`, [`deploy/deploy.py`, l. 131](../../deploy/deploy.py#L131).
- **À expliquer** : Si un contrôle échoue, l'ancienne version est relancée toute seule. Le modèle est dans l'image : code et modèle reviennent ensemble.
- **Résultat attendu** : L'ancienne version est en service, le script sort avec le code 1.
- **Tests** :
  - `test_unhealthy_version_is_rolled_back_and_not_recorded` ([`tests/test_deploy.py`, l. 60–67](../../tests/test_deploy.py#L60-L67)) : automatique.
  - `test_manual_rollback` ([`tests/test_deploy.py`, l. 77–83](../../tests/test_deploy.py#L77-L83)) : manuel.
- **Interface / URL** : Staging, <http://localhost:3200>
- **Preuve** : Version cassée : retour en 2 min 21. Retour manuel : 16 s, [`docs/06_deploiement.md`, l. 146](../../docs/06_deploiement.md#L146).
- **Limite, à ne pas prétendre** : Les images reviennent en arrière, **pas les données**. Courte coupure à chaque déploiement.


## Étape 9 — Monitoring (cahier p. 4)

<a id="e9-1"></a>

### Exigence E9.1 : Journaliser prédictions et erreurs de façon structurée

**Statut : VALIDÉ ET TESTÉ.** Actif sur le staging et testé.

**Question possible** : « Que gardez-vous dans les journaux ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L56-L68) | `JsonFormatter` | 56–68 | une ligne JSON par événement |
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L220-L253) | `Monitoring._prediction` | 220–253 | contenu d'un événement `prediction` |
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L255-L274) | `Monitoring.request` | 255–274 | contenu d'un événement `error` |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/monitoring.py:56`
- **À montrer** : `docker logs --tail 20 sm-staging-backend-1`.
- **À expliquer** : Chaque prédiction laisse une ligne : version du modèle, luminosité, durée, surface et confiance par classe. Jamais d'image, de nom de fichier, de position ni d'identité.
- **Résultat attendu** : Une ligne `"event": "prediction"` après chaque analyse.
- **Tests** :
  - `test_prediction_is_logged_as_json` ([`backend/tests/test_monitoring.py`, l. 71–94](../../backend/tests/test_monitoring.py#L71-L94)) : format.
  - `test_no_personal_data_in_logs_or_metrics` ([`backend/tests/test_monitoring.py`, l. 201–243](../../backend/tests/test_monitoring.py#L201-L243)) : confidentialité.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Lignes lues sur le staging pendant l'audit.
- **Limite, à ne pas prétendre** : Les journaux repartent de zéro quand le conteneur est recréé : pas d'archivage.

<a id="e9-2"></a>

### Exigence E9.2 : Suivre les métriques de performance en production

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Métriques techniques validées en staging ; ni production, ni qualité réelle du modèle.

**Question possible** : « Comment savez-vous que le service va bien ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L103-L155) | `Monitoring.__init__` | 103–155 | définit les métriques `sm_…` |
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L280-L317) | `MonitoringMiddleware` | 280–317 | mesure chaque requête |
| [`docker-compose.monitoring.yml`](../../docker-compose.monitoring.yml#L22-L54) | `prometheus` | 22–54 | collecte toutes les 15 secondes |
| [`monitoring/grafana/dashboards/smartmunicipality.json`](../../monitoring/grafana/dashboards/smartmunicipality.json) | — | fichier entier | tableau de bord |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/monitoring.py:103`
- **À montrer** : Le tableau Grafana « SmartMunicipality-AI ».
- **À expliquer** : Prometheus lit les compteurs de l'API, Grafana les dessine : requêtes, erreurs, latence, zones par classe.
- **Résultat attendu** : API et modèle « en service », version `R1-fp32-125c50ee`.
- **Test** : `test_metrics_count_requests_predictions_and_classes` ([`backend/tests/test_monitoring.py`, l. 276–295](../../backend/tests/test_monitoring.py#L276-L295)) : compteurs exacts.
- **Interface / URL** : Grafana, <http://127.0.0.1:3201>
- **Preuve** : 27 requêtes sur 27 renvoient des données ; médiane 0,61 s et p95 1,01 s vues par le client.
- **Limite, à ne pas prétendre** : Surveillance du **staging local**, pas d'une production. Le mIoU n'est pas suivi en service : il faudrait des photos étiquetées. L'application du port 3000 n'est pas surveillée.

<a id="e9-3"></a>

### Exigence E9.3 : Détecter le drift des données et des prédictions

**Statut : VALIDÉ ET TESTÉ.** Mécanisme exécuté et testé ; sa pertinence sur de vraies photos reste à prouver.

**Question possible** : « Comment détectez-vous que les photos ont changé ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py#L40-L59) | `features` | 40–59 | mesures tirées d'un journal de prédiction |
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py#L76-L91) | `compare` | 76–91 | test de Kolmogorov-Smirnov, mesure par mesure |
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py#L94-L102) | `compare_group` | 94–102 | conclut : stable, avertissement ou drift |
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py#L116-L141) | `detect` | 116–141 | compare les 200 dernières prédictions à la référence |
| [`monitoring/drift/reference.csv`](../../monitoring/drift/reference.csv) | — | fichier entier | référence, 496 images de validation |
| [`src/monitoring/evidently_report.py`](../../src/monitoring/evidently_report.py#L19-L23) | `main` | 19–23 | rapport visuel, sans effet sur la décision |

- **Ouvrir** : `Ctrl+P`, puis `src/monitoring/drift.py:40`
- **À montrer** : Les seuils, [`src/monitoring/drift.py`, l. 32](../../src/monitoring/drift.py#L32), puis la section Drift de Grafana.
- **À expliquer** : On compare deux distributions, par exemple la luminosité d'avant et d'aujourd'hui. Il y a drift si la moitié des mesures d'un groupe s'écartent nettement. Il faut au moins 50 prédictions.
- **Résultat attendu** : Images inchangées : stable. Images assombries : drift.
- **Tests** :
  - `test_same_distribution_is_stable` ([`tests/test_drift.py`, l. 67–73](../../tests/test_drift.py#L67-L73)) : pas de fausse alerte.
  - `test_demonstration_log_still_shows_a_drift` ([`tests/test_drift.py`, l. 174–182](../../tests/test_drift.py#L174-L182)) : le journal d'exemple déclenche bien un drift.
- **Interface / URL** : Grafana, section Drift, <http://127.0.0.1:3201>
- **Preuve** : Essais et 400 découpages aléatoires, [`docs/07_monitoring.md`, l. 122](../../docs/07_monitoring.md#L122).
- **Limite, à ne pas prétendre** : Essayé sur des images de **validation**, dont certaines assombries exprès. **Jamais validé sur de vraies photos.** Un drift ne prouve pas une baisse de qualité.

<a id="e9-4"></a>

### Exigence E9.4 : Configurer des alertes Prometheus et Grafana

**Statut : VALIDÉ ET TESTÉ.** Règles chargées, testées et déclenchées.

**Question possible** : « Quand êtes-vous prévenus d'un problème ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml#L12) | texte « alert: ApiInjoignable » | 12 | API arrêtée |
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml#L51) | texte « alert: ModeleNonCharge » | 51 | modèle absent |
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml#L36) | texte « alert: LatenceInferenceElevee » | 36 | lenteur |
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml#L85) | texte « alert: DriftDetecte » | 85 | drift |
| [`monitoring/prometheus/alerts_test.yml`](../../monitoring/prometheus/alerts_test.yml) | — | fichier entier | tests des règles |

- **Ouvrir** : `Ctrl+P`, puis `monitoring/prometheus/alerts.yml:12`
- **À montrer** : La page *Alerts* de Prometheus, puis la règle `DriftDetecte`.
- **À expliquer** : Une règle est une condition et une durée. Par exemple : API illisible pendant 2 minutes. Huit règles couvrent service, modèle et drift.
- **Résultat attendu** : 8 règles, toutes vertes (`inactive`).
- **Tests** :
  - [`monitoring/prometheus/alerts_test.yml`](../../monitoring/prometheus/alerts_test.yml) : séries simulées vérifiées par `promtool` en CI.
  - `test_drift_metrics_are_those_of_the_alerts_and_dashboard` ([`tests/test_flows.py`, l. 452–458](../../tests/test_flows.py#L452-L458)) : noms de métriques cohérents.
- **Interface / URL** : Prometheus, <http://127.0.0.1:9290/alerts>
- **Preuve** : 8 règles saines et 2 cibles `up`, relevées pendant l'audit. Trois alertes déjà déclenchées en essai.
- **Limite, à ne pas prétendre** : **Aucun e-mail ni message n'est envoyé.** Les seuils sont des choix de l'équipe.

<a id="e9-5"></a>

### Exigence E9.5 : Définir une procédure de réentraînement et de mise à jour du modèle

**Statut : IMPLÉMENTÉ MAIS NON TESTÉ.** Procédure écrite et morceaux testés ; jamais exécutée pour un nouveau modèle.

**Question possible** : « Comment remplaceriez-vous R1 par un meilleur modèle ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/08_reentrainement.md`](../../docs/08_reentrainement.md#L35) | texte « Procédure » | 35 | sept étapes |
| [`src/flows/retraining.py`](../../src/flows/retraining.py#L99-L130) | `prepare_candidate` | 99–130 | prépare un candidat isolé |
| [`src/models/promote.py`](../../src/models/promote.py#L54-L66) | `promote` | 54–66 | pose l'alias après contrôles |
| [`backend/app/config.py`](../../backend/app/config.py#L26-L35) | `VARIANTS` | 26–35 | fichier et empreinte du modèle servi, à mettre à jour |

- **Ouvrir** : `Ctrl+P`, puis `docs/08_reentrainement.md:35`
- **À montrer** : Le tableau « Ce qui est automatique, et ce qui ne l'est pas ».
- **À expliquer** : Nouvelles données, demande, accord, entraînement isolé, comparaison sur la validation, export, staging, puis production.
- **Résultat attendu** : Le jury voit une procédure complète et un retour arrière prévu.
- **Tests** :
  - `test_refused_without_gpu` ([`tests/test_flows.py`, l. 339–347](../../tests/test_flows.py#L339-L347)) : pas de GPU, pas d'entraînement.
  - `test_promotion_then_rollback` ([`tests/test_promote.py`, l. 49–61](../../tests/test_promote.py#L49-L61)) : promotion et retour.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Promotion de R1 réalisée en suivant l'étape 7.
- **Limite, à ne pas prétendre** : Procédure **jamais jouée en entier**. L'export, l'enregistrement et la mise à jour de l'empreinte sont manuels.


## Livrables et conseils (cahier p. 4 à 6)

<a id="l1"></a>

### Exigence L1 : README : installation, usage, architecture

**Statut : VALIDÉ ET TESTÉ.** Contenu demandé présent, commandes utilisées réellement.

**Question possible** : « Par quoi commence un nouveau venu ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`README.md`](../../README.md#L142) | texte « Prérequis » | 142 | installation |
| [`README.md`](../../README.md#L319) | texte « Démarrage local » | 319 | usage |
| [`README.md`](../../README.md#L65) | texte « Architecture » | 65 | architecture |

- **Ouvrir** : `Ctrl+P`, puis `README.md:142`
- **À montrer** : Le sommaire du README.
- **À expliquer** : Il permet d'installer, de lancer et de comprendre le projet, et renvoie vers `docs/` pour le détail.
- **Résultat attendu** : Toutes les sections demandées sont présentes.
- **Test** : Pas de test ; commandes rejouées par la CI et le staging.
- **Interface / URL** : GitHub, <https://github.com/AWHind/smartmunicipality-ai>
- **Preuve** : [`README.md`](../../README.md).
- **Limite, à ne pas prétendre** : La branche `main` affiche encore l'ancien README.

<a id="l2"></a>

### Exigence L2 : Schéma d'architecture

**Statut : VALIDÉ ET TESTÉ.** Schéma présent et conforme au code lu pendant l'audit.

**Question possible** : « Dessinez-moi votre système. »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/00_architecture.md`](../../docs/00_architecture.md#L3) | texte « Vue d'ensemble » | 3 | schéma complet |
| [`docs/00_architecture.md`](../../docs/00_architecture.md#L63) | texte « Choix techniques » | 63 | raison de chaque choix |

- **Ouvrir** : `Ctrl+P`, puis `docs/00_architecture.md:3`
- **À montrer** : Slide 5, ou le schéma dans l'aperçu Markdown.
- **À expliquer** : Données, modèle, orchestration, intégration, service, surveillance ; et une personne avant tout entraînement.
- **Résultat attendu** : Le jury suit le chemin d'une image à une alerte.
- **Test** : Pas de test : document.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`docs/00_architecture.md`](../../docs/00_architecture.md).
- **Limite, à ne pas prétendre** : Le schéma montre aussi la production et la CD, qui ne sont pas actives : le préciser.

<a id="l3"></a>

### Exigence L3 : Guide de déploiement pas à pas

**Statut : VALIDÉ ET TESTÉ.** Guide utilisé pour de vrais déploiements locaux.

**Question possible** : « Quelqu'un d'autre peut-il déployer votre projet ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/06_deploiement.md`](../../docs/06_deploiement.md#L25) | texte « Déployer pas à pas » | 25 | cinq étapes |
| [`docs/06_deploiement.md`](../../docs/06_deploiement.md#L75) | texte « Retour arrière » | 75 | que faire en cas de problème |

- **Ouvrir** : `Ctrl+P`, puis `docs/06_deploiement.md:25`
- **À montrer** : Les cinq étapes numérotées.
- **À expliquer** : Récupérer le modèle, choisir un registre, configurer, construire, déployer.
- **Résultat attendu** : Chaque étape a sa commande.
- **Test** : Pas de test automatique ; procédure suivie pour déployer `03ae31f` et `1ad86c8`.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Staging en service.
- **Limite, à ne pas prétendre** : Les commandes de l'étape 4 sont en **Bash** (Git Bash), pas en PowerShell. Jamais suivi par une autre personne.

<a id="l4"></a>

### Exigence L4 : Rapport de monitoring et de performance

**Statut : VALIDÉ ET TESTÉ.** Rapport présent, mesures réelles.

**Question possible** : « Où sont vos résultats de surveillance ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/07_monitoring.md`](../../docs/07_monitoring.md#L155) | texte « Performance du modèle » | 155 | qualité et latence |
| [`docs/07_monitoring.md`](../../docs/07_monitoring.md#L166) | texte « Vérifications du 14/12/2026 » | 166 | essais sur le staging |
| [`reports/final_test/report.md`](../../reports/final_test/report.md) | — | fichier entier | rapport du test final |

- **Ouvrir** : `Ctrl+P`, puis `docs/07_monitoring.md:155`
- **À montrer** : Le tableau « Performance du modèle ».
- **À expliquer** : Il réunit la qualité du modèle, la latence, les alertes et les essais de drift.
- **Résultat attendu** : Chiffres lisibles avec leur source.
- **Test** : Pas de test : document appuyé sur des mesures.
- **Interface / URL** : Grafana, <http://127.0.0.1:3201>
- **Preuve** : [`docs/07_monitoring.md`](../../docs/07_monitoring.md).
- **Limite, à ne pas prétendre** : Mesures de staging avec des images de validation, pas de trafic réel d'usagers.

<a id="l5"></a>

### Exigence L5 : Démonstration en direct de 10 minutes

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Commandes jouées dans l'ordre ; présentation orale à répéter.

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/09_demonstration.md`](../../docs/09_demonstration.md#L57) | texte « Déroulé » | 57 | déroulé officiel |
| [`docs/audit/09_parcours_demo_complet.md`](../../docs/audit/09_parcours_demo_complet.md) | — | fichier entier | version détaillée pour s'entraîner |

- **Ouvrir** : `Ctrl+P`, puis `docs/09_demonstration.md:57`
- **À montrer** : Suivre le parcours étape par étape.
- **À expliquer** : De l'ingestion à la surveillance, sans lancer d'entraînement.
- **Résultat attendu** : Dix étapes en dix minutes.
- **Test** : Commandes enchaînées le 14/12/2026 : 46 s, aucune erreur.
- **Interface / URL** : Toutes, voir le parcours
- **Preuve** : [`preuves/repetition_demo.txt`](preuves/repetition_demo.txt).
- **Limite, à ne pas prétendre** : L'**oral en 10 minutes** n'a pas été répété.

<a id="l6"></a>

### Exigence L6 : Slides : architecture, choix, résultats, MLflow, orchestrateur

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Contenu demandé présent, noms de l'équipe manquants.

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`docs/presentation/SmartMunicipality-AI.pptx`](../../docs/presentation/SmartMunicipality-AI.pptx) | — | fichier entier | 14 slides |

- **Ouvrir** : `Ctrl+P`, puis `docs/presentation/SmartMunicipality-AI.pptx`
- **À montrer** : Slides 5 (architecture), 6 (choix), 4 (résultats), 8 (MLflow), 9 (Prefect).
- **À expliquer** : Une idée par slide, les chiffres viennent des rapports.
- **Résultat attendu** : 14 slides.
- **Test** : Pas de test.
- **Interface / URL** : PowerPoint
- **Preuve** : Texte des 14 slides lu pendant l'audit.
- **Limite, à ne pas prétendre** : La slide 1 contient encore **« [Nom 1], [Nom 2], [Nom 3] (à compléter) »**.

<a id="c1"></a>

### Exigence C1 : Relancer tout le pipeline depuis zéro en une commande

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Une commande existe, mais elle ne refait pas l'entraînement.

**Question possible** : « Peut-on tout reconstruire avec une seule commande ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`dvc.yaml`](../../dvc.yaml#L10-L114) | `stages` | 10–114 | les quatre étapes |
| [`src/flows/pipeline.py`](../../src/flows/pipeline.py#L54-L68) | `pipeline` | 54–68 | contrôle seul avec `--check-only` |

- **Ouvrir** : `Ctrl+P`, puis `dvc.yaml:10`
- **À montrer** : `dvc repro --dry`.
- **À expliquer** : Une seule commande, `dvc repro`, relance ce qui a changé. Les deux premières étapes sont gelées exprès pour protéger R1.
- **Résultat attendu** : Rien à relancer.
- **Tests** :
  - `test_frozen_train_never_runs_in_toy_project` ([`tests/test_dvc_pipeline.py`, l. 437–472](../../tests/test_dvc_pipeline.py#L437-L472)) : l'étape gelée ne part jamais.
  - `test_missing_checkpoint_is_restored_by_pull_in_toy_project` ([`tests/test_dvc_pipeline.py`, l. 475–484](../../tests/test_dvc_pipeline.py#L475-L484)) : un modèle absent se récupère.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : [`dvc.lock`](../../dvc.lock) ; évaluation et export recalculés à l'identique dans un clone, [`preuves/clone_repro.txt`](preuves/clone_repro.txt).
- **Limite, à ne pas prétendre** : « Depuis zéro » est faux tel quel : il faut l'accès aux remotes privés, et l'entraînement ne repart pas.

<a id="c2"></a>

### Exigence C2 : Collaborer en équipe avec Git

**Statut : PARTIELLEMENT IMPLÉMENTÉ.** Branches présentes ; la collaboration n'est pas prouvée par le dépôt.

**Question possible** : « Qui a fait quoi ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`README.md`](../../README.md#L88) | texte « Structure du dépôt » | 88 | organisation commune |

- **Ouvrir** : `Ctrl+P`, puis `README.md:88`
- **À montrer** : `git log --oneline` et les branches.
- **À expliquer** : Présenter à l'oral la répartition réelle du travail, sans l'inventer.
- **Résultat attendu** : 24 commits, 2 branches.
- **Test** : Aucun.
- **Interface / URL** : GitHub, <https://github.com/AWHind/smartmunicipality-ai>
- **Preuve** : `git shortlog -sn --all`.
- **Limite, à ne pas prétendre** : Les 24 commits ont **un seul auteur**, et les pull requests n'ont pas été vérifiées. Git ne prouve donc pas le travail à plusieurs.


## Fonctionnalités de l'application (au-delà du cahier)

<a id="f1"></a>

### Exigence F1 : Connexion de l'utilisateur

**Statut : VALIDÉ ET TESTÉ.** Connexion réelle observée sur le staging le 14/12/2026.

**Question possible** : « Comment un utilisateur se connecte-t-il ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`frontend/smartmunicipality-ai-redesign/components/auth/login-form.tsx`](../../frontend/smartmunicipality-ai-redesign/components/auth/login-form.tsx#L20-L119) | `LoginForm` | 20–119 | formulaire, appelle `signInWithPassword` |
| [`frontend/smartmunicipality-ai-redesign/lib/supabase/client.ts`](../../frontend/smartmunicipality-ai-redesign/lib/supabase/client.ts#L9-L25) | `createClient` | 9–25 | client Supabase du navigateur |
| [`frontend/smartmunicipality-ai-redesign/proxy.ts`](../../frontend/smartmunicipality-ai-redesign/proxy.ts#L10-L33) | `proxy` | 10–33 | renvoie vers la connexion si personne n'est connecté |
| [`frontend/smartmunicipality-ai-redesign/lib/supabase/session-proxy.ts`](../../frontend/smartmunicipality-ai-redesign/lib/supabase/session-proxy.ts#L23-L76) | `updateSupabaseSession` | 23–76 | rafraîchit la session |

- **Ouvrir** : `Ctrl+P`, puis `frontend/smartmunicipality-ai-redesign/components/auth/login-form.tsx:20`
- **À montrer** : La page `/login`.
- **À expliquer** : Supabase gère les comptes et les mots de passe. Notre code ne voit qu'un jeton signé.
- **Résultat attendu** : Après connexion, on arrive sur le tableau de bord.
- **Test** : [`…/tests/pages.test.tsx`, l. 26](../../frontend/smartmunicipality-ai-redesign/tests/pages.test.tsx#L26) : l'authentification ne peut pas être désactivée par erreur.
- **Interface / URL** : Connexion, <http://localhost:3200/login>
- **Preuve** : Journal et compteurs du staging : une inspection créée et plusieurs listes lues avec un jeton valide, fournisseur `supabase.co`.
- **Limite, à ne pas prétendre** : Preuve d'**une seule** session. Les documents 06 et 09 disent encore « non validée » : ils datent d'avant.

<a id="f2"></a>

### Exigence F2 : Vérification du jeton et isolation entre utilisateurs

**Statut : VALIDÉ ET TESTÉ.** Tests complets et refus vérifié en service.

**Question possible** : « Comment empêchez-vous un utilisateur de lire les données d'un autre ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/auth.py`](../../backend/app/auth.py#L116-L154) | `SupabaseJWTVerifier.verify` | 116–154 | vérifie signature, émetteur, audience, expiration |
| [`backend/app/auth.py`](../../backend/app/auth.py#L185-L226) | `principal_dependency` | 185–226 | fournit l'utilisateur aux routes |
| [`backend/app/security.py`](../../backend/app/security.py#L71-L89) | `validate_security` | 71–89 | empêche un démarrage sans authentification en production |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/auth.py:116`
- **À montrer** : `verify`, puis une requête `/predict` sans jeton dans Swagger.
- **À expliquer** : L'API vérifie la signature du jeton avec les clés publiques de Supabase. Chaque requête est filtrée par propriétaire. La donnée d'un autre répond 404, comme si elle n'existait pas.
- **Résultat attendu** : Sans jeton : 401 `UNAUTHORIZED`.
- **Tests** :
  - `test_invalid_tokens_are_401` ([`backend/tests/test_auth.py`, l. 241–248](../../backend/tests/test_auth.py#L241-L248)) : jetons falsifiés refusés.
  - `test_user_b_cannot_see_or_touch_user_a_data` ([`backend/tests/test_auth.py`, l. 316–350](../../backend/tests/test_auth.py#L316-L350)) : isolation.
- **Interface / URL** : Swagger, <http://127.0.0.1:8200/docs>
- **Preuve** : 401 relevé pendant l'audit.
- **Limite, à ne pas prétendre** : L'isolation entre deux **vrais** comptes n'a pas été essayée, seulement en test.

<a id="f3"></a>

### Exigence F3 : Envoi d'une image (upload)

**Statut : VALIDÉ ET TESTÉ.** Testé des deux côtés et utilisé sur le staging.

**Question possible** : « Où se trouve l'upload d'image ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`frontend/smartmunicipality-ai-redesign/app/dashboard/road-damage/page.tsx`](../../frontend/smartmunicipality-ai-redesign/app/dashboard/road-damage/page.tsx#L8-L19) | `RoadDamagePage` | 8–19 | page |
| [`frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx#L70-L775) | `DetectionWorkspace` | 70–775 | zone de dépôt, bouton *Analyze* |
| [`frontend/smartmunicipality-ai-redesign/lib/image-validation.ts`](../../frontend/smartmunicipality-ai-redesign/lib/image-validation.ts#L17-L30) | `validateImageFile` | 17–30 | refuse mauvais format ou fichier trop gros |
| [`frontend/smartmunicipality-ai-redesign/lib/api/client.ts`](../../frontend/smartmunicipality-ai-redesign/lib/api/client.ts#L374-L382) | `analyzeAndSaveRoadImage` | 374–382 | un seul appel `POST /inspections` |
| [`backend/app/inspections.py`](../../backend/app/inspections.py#L189-L248) | `persist_prediction` | 189–248 | enregistre image, résultat et propriétaire |

- **Ouvrir** : `Ctrl+P`, puis `frontend/smartmunicipality-ai-redesign/app/dashboard/road-damage/page.tsx:8`
- **À montrer** : La page *Road Damage*, puis la fonction `analyze` du composant.
- **À expliquer** : Le navigateur vérifie le format, envoie l'image avec le jeton, et l'API revérifie tout. Une image déjà analysée n'est pas recalculée.
- **Résultat attendu** : « Saved as inspection #… » ; ou « Already analysed » pour une image déjà vue.
- **Tests** :
  - [`…/tests/road-workspace.test.tsx`, l. 80](../../frontend/smartmunicipality-ai-redesign/tests/road-workspace.test.tsx#L80) : un seul appel.
  - `test_same_image_is_deduplicated_without_any_write` ([`backend/tests/test_inspections.py`, l. 148–165](../../backend/tests/test_inspections.py#L148-L165)) : pas de doublon.
- **Interface / URL** : Analyse, <http://localhost:3200/dashboard/road-damage>
- **Preuve** : Inspection créée sur le staging à 09:22 UTC, en 0,98 s.
- **Limite, à ne pas prétendre** : JPEG, PNG, WebP, 15 Mo au maximum.

<a id="f4"></a>

### Exigence F4 : Affichage du masque, des zones et des statistiques

**Statut : VALIDÉ ET TESTÉ.** Rendu testé et utilisé.

**Question possible** : « Comment le résultat est-il affiché ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`frontend/smartmunicipality-ai-redesign/components/detection/results-panel.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/results-panel.tsx#L18-L129) | `ResultsPanel` | 18–129 | nombre de zones et statistiques |
| [`frontend/smartmunicipality-ai-redesign/components/detection/mask-view.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/mask-view.tsx#L9-L63) | `MaskView` | 9–63 | colore le masque |
| [`frontend/smartmunicipality-ai-redesign/components/detection/detection-overlay.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-overlay.tsx#L7-L103) | `DetectionOverlay` | 7–103 | cadres et contours sur la photo |
| [`backend/app/main.py`](../../backend/app/main.py#L177-L187) | `render_overlay` | 177–187 | image annotée côté API |

- **Ouvrir** : `Ctrl+P`, puis `frontend/smartmunicipality-ai-redesign/components/detection/results-panel.tsx:18`
- **À montrer** : Les vues *Overlay*, *Mask* et *Annotated*.
- **À expliquer** : Le masque donne une classe par pixel. Les zones en sont déduites. La confiance est la probabilité moyenne du modèle sur la zone, pas une garantie.
- **Résultat attendu** : Zones colorées et tableau par classe.
- **Test** : `test_annotated_matches_stored_mask_pixel_for_pixel` ([`backend/tests/test_annotated.py`, l. 54–80](../../backend/tests/test_annotated.py#L54-L80)) : image annotée fidèle.
- **Interface / URL** : Analyse, <http://localhost:3200/dashboard/road-damage>
- **Preuve** : Tests verts ; interface en service.
- **Limite, à ne pas prétendre** : Une zone est une **zone suspecte**, pas un défaut confirmé. L'interface le dit elle-même.

<a id="f5"></a>

### Exigence F5 : Chargement du modèle et contrôle de son empreinte

**Statut : VALIDÉ ET TESTÉ.** Contrôle testé et actif.

**Question possible** : « Comment êtes-vous sûrs de servir le bon modèle ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/config.py`](../../backend/app/config.py#L26-L35) | `VARIANTS` | 26–35 | fichier et empreinte attendus |
| [`backend/app/inference.py`](../../backend/app/inference.py#L220-L251) | `SegmentationEngine.load` | 220–251 | compare l'empreinte, puis charge |
| [`src/models/export_onnx.py`](../../src/models/export_onnx.py#L79-L102) | `compare` | 79–102 | compare PyTorch et ONNX |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/config.py:26`
- **À montrer** : Les premières lignes de `load`, puis `/health`.
- **À expliquer** : L'empreinte SHA-256 est comme une empreinte digitale du fichier. Si elle diffère, le modèle n'est pas chargé et `/predict` répond 503.
- **Résultat attendu** : `"model_loaded": true`, `"model_version": "R1-fp32-125c50ee"`.
- **Test** : `test_unexpected_sha_is_refused` ([`backend/tests/test_inference.py`, l. 185–193](../../backend/tests/test_inference.py#L185-L193)) : fichier modifié refusé.
- **Interface / URL** : Santé, <http://127.0.0.1:8200/health>
- **Preuve** : [`reports/pipeline/parity.json`](../../reports/pipeline/parity.json) : aucun pixel différent entre PyTorch et ONNX sur l'échantillon.
- **Limite, à ne pas prétendre** : Parité vérifiée sur 12 images, pas sur tout le jeu.

<a id="f6"></a>

### Exigence F6 : Historique, statistiques et carte

**Statut : VALIDÉ ET TESTÉ.** Testé et utilisé.

**Question possible** : « À quoi servent les autres pages ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`frontend/smartmunicipality-ai-redesign/app/dashboard/history/report-export.tsx`](../../frontend/smartmunicipality-ai-redesign/app/dashboard/history/report-export.tsx#L42-L306) | `AnalysisHistory` | 42–306 | historique et export CSV |
| [`frontend/smartmunicipality-ai-redesign/components/dashboard/overview.tsx`](../../frontend/smartmunicipality-ai-redesign/components/dashboard/overview.tsx#L33-L226) | `DashboardOverview` | 33–226 | indicateurs |
| [`frontend/smartmunicipality-ai-redesign/components/map/city-map.tsx`](../../frontend/smartmunicipality-ai-redesign/components/map/city-map.tsx#L16-L117) | `CityMap` | 16–117 | carte des photos géolocalisées |
| [`frontend/smartmunicipality-ai-redesign/hooks/use-inspections.ts`](../../frontend/smartmunicipality-ai-redesign/hooks/use-inspections.ts#L21-L24) | `useInspectionStats` | 21–24 | lit les statistiques de l'API |
| [`backend/app/inspections.py`](../../backend/app/inspections.py#L531-L617) | `compute_stats` | 531–617 | calcule les statistiques |

- **Ouvrir** : `Ctrl+P`, puis `frontend/smartmunicipality-ai-redesign/app/dashboard/history/report-export.tsx:42`
- **À montrer** : *Dashboard*, *History & Reports*, *City Map*.
- **À expliquer** : Tout vient des inspections de l'utilisateur connecté. Rien n'est inventé : une photo sans position n'apparaît pas sur la carte.
- **Résultat attendu** : Chiffres égaux au nombre d'analyses faites.
- **Test** : `test_stats_are_exact_and_isolated` ([`backend/tests/test_p3.py`, l. 179–223](../../backend/tests/test_p3.py#L179-L223)) : statistiques exactes.
- **Interface / URL** : Tableau de bord, <http://localhost:3200/dashboard>
- **Preuve** : Requêtes 200 sur `stats`, `trends` et `locations` relevées sur le staging.
- **Limite, à ne pas prétendre** : Avec peu d'analyses, les pages sont presque vides : c'est normal.

<a id="f7"></a>

### Exigence F7 : Sévérité suggérée, équipes et interventions

**Statut : VALIDÉ ET TESTÉ.** Fonction testée ; défaut CORS corrigé le 14/12/2026.

**Question possible** : « Le modèle donne-t-il la gravité ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/severity.py`](../../backend/app/severity.py#L40-L118) | `suggest_severity` | 40–118 | règle à seuils fixes |
| [`backend/app/teams.py`](../../backend/app/teams.py#L154-L394) | `build_teams_router` | 154–394 | équipes et affectations |
| [`frontend/smartmunicipality-ai-redesign/components/anomalies/assignment-panel.tsx`](../../frontend/smartmunicipality-ai-redesign/components/anomalies/assignment-panel.tsx#L25-L134) | `AssignmentPanel` | 25–134 | affectation à une équipe |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/severity.py:40`
- **À montrer** : Une inspection dans *Review & interventions*.
- **À expliquer** : Le modèle ne donne pas de gravité. Une règle simple propose un niveau, une personne le valide.
- **Résultat attendu** : Badge en pointillés « Suggested ».
- **Tests** :
  - `test_rule_thresholds` ([`backend/tests/test_severity.py`, l. 29–91](../../backend/tests/test_severity.py#L29-L91)) : seuils.
  - `test_assignment_lifecycle_keeps_history` ([`backend/tests/test_teams.py`, l. 106–155](../../backend/tests/test_teams.py#L106-L155)) : affectation et historique.
- **Interface / URL** : Revue, <http://localhost:3200/dashboard/anomalies>
- **Preuve** : Tests verts.
- **Limite, à ne pas prétendre** : Règle non calibrée sur le terrain. Le CORS refusait `PUT` (affectation d'une équipe en développement) : **corrigé**, [`backend/app/main.py`, l. 357](../../backend/app/main.py#L357), test `test_cors_allows_every_method_the_frontend_calls`.

<a id="f8"></a>

### Exigence F8 : Confidentialité des photos

**Statut : VALIDÉ ET TESTÉ.** Comportement testé.

**Question possible** : « Que faites-vous des données personnelles ? »

| Fichier | Fonction, classe ou clé | Lignes | Rôle |
|---|---|---|---|
| [`backend/app/privacy.py`](../../backend/app/privacy.py#L119-L137) | `strip_gps` | 119–137 | efface la position de la copie enregistrée |
| [`backend/app/gps.py`](../../backend/app/gps.py#L23-L49) | `read_exif_gps` | 23–49 | lit la position seulement si l'utilisateur le demande |
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py#L71-L80) | `strip_exception_values` | 71–80 | retire les valeurs des erreurs |

- **Ouvrir** : `Ctrl+P`, puis `backend/app/privacy.py:119`
- **À montrer** : `strip_gps`.
- **À expliquer** : La position n'est gardée que si l'utilisateur coche la case, et elle est retirée du fichier image. Les journaux ne contiennent ni nom, ni photo, ni position.
- **Résultat attendu** : Aucune donnée personnelle dans `docker logs`.
- **Test** : `test_stored_image_never_keeps_gps` ([`backend/tests/test_privacy.py`, l. 129–142](../../backend/tests/test_privacy.py#L129-L142)) : position effacée.
- **Interface / URL** : aucune, fichier à ouvrir dans VS Code
- **Preuve** : Tests verts, journaux relus pendant l'audit.
- **Limite, à ne pas prétendre** : Visages et plaques d'immatriculation ne sont **pas** floutés.
