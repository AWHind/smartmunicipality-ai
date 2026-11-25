# Audit global de structure, d'organisation, de pipeline et de conformité — SmartMunicipality-AI

- **Date** : 2026-11-24 · **Dépôt** : racine du projet · **HEAD** : `df25074` (`main`)
- **Nature** : audit **strictement en lecture seule**. Seul ce fichier a été créé. Aucun fichier du projet
  modifié, déplacé, renommé ou supprimé ; aucun entraînement ni évaluation ; aucun accès au split test ;
  aucune commande Git/DVC modifiante ; H: et G: non touchés ; notebook lue sans exécution ; contenu des
  fichiers `.env*` non lu.
- **Convention** : chaque constat renvoie à une preuve (fichier, commande en lecture, document). Les
  éléments non vérifiés sont marqués **[hypothèse]** ou **[à vérifier]**.

---

## 1. Résumé exécutif

Le projet a **terminé et sécurisé toute la partie scientifique et la gestion des modèles** : données
auditées et versionnées (DVC), 4 expériences R1-R4 tracées (MLflow), sélection sur validation, évaluation
finale unique sur le test avec bootstrap, export ONNX avec parité parfaite, quantification INT8 évaluée,
modèles et checkpoints versionnés par DVC (remote G:). Le niveau de rigueur (registres, SHA256, seuils
fixés à l'avance, protections anti-réévaluation) est **excellent**.

Ce qui manque relève de la **chaîne applicative et de la livraison**, exigée par le guide du professeur :
API FastAPI, intégration du frontend (déjà riche mais en mode démonstration), Docker/Compose, CI exécutée
sur GitHub, Model Registry en Staging/Production, README et rapport LaTeX. L'organisation souffre surtout
de **travail non commité** (scripts et rapports des étapes récentes), d'**un dépôt sans remote**, d'**un
frontend dans un dépôt Git imbriqué** et d'une **documentation d'origine (cahier des charges v1.0) qui
décrit un autre périmètre** (choix libre du groupe, à documenter).

**Aucune restructuration risquée n'est nécessaire** : les manques se comblent par des ajouts. Les données,
les configurations et les scripts référencés par DVC, MLflow et les SHA doivent rester en place.

---

## 2. Références consultées

| Référence | Emplacement | Usage |
|---|---|---|
| **[G]** Guide du professeur, 11 p. | `Downloads\Guide_Projet_Deep_Learning_Avance_MLops-11.pdf` | Exigences obligatoires (§ 5 p. 6-7), arborescence (§ 6 p. 7), jalons (§ 7 p. 8), barème (§ 8 p. 10), soutenance et erreurs critiques (§ 9 p. 11) |
| **[MP]** Évaluation de mi-parcours, 7 p. | `Downloads\SmartMunicipality-AI\Guide_Evaluation_Mi_Parcours.pdf` | Livrables mi-parcours (rapport, pitch, Git, README) |
| **[CDC]** Cahier des charges v1.0, ≈ 105 p. | `Downloads\SmartMunicipality_AI_Cahier_des_charges.pdf` | Engagements internes (autre périmètre : drone, YOLO, PostGIS) |
| **[PG]** Plan de groupe, 5 p. | `Downloads\SmartMunicipality_AI_Guide_Complet_MLOps_3_Personnes-1.pdf` | Pothole Mix + U-Net/DeepLabV3+ (cohérent avec la réalisation) |
| Guide interne | `GUIDE_IMPLEMENTATION_VS_CODE.md` (suivi Git) | Décisions M1-M14, plan Ph0-Ph9 |
| Audits précédents | `reports/project_structure_audit/project_structure_audit.md`, `reports/project_conformity_audit/conformity_audit.md` | Revérifiés ici |
| Rapports techniques | `reports/final_test/`, `reports/onnx_r1/`, `reports/onnx_r1_shapefix/`, `reports/onnx_r1_benchmark_ac/`, `reports/quantization_r1/`, `reports/dvc_audit/`, `reports/data_audit.json`, `reports/leakage_summary.json` | Preuves des résultats |
| README | **absent** (`README.md` inexistant) | — |

Points des audits précédents **corrigés ou confirmés** :
- Confirmé : le choix Pothole Mix / segmentation sémantique est une liberté ([G] p. 2 § 3 ; p. 6 § 5.1 cite « masque de segmentation »).
- Précisé : `backend/` contient `app/__init__.py` **et** un dossier vide `backend/tests/` (le rapport précédent ne mentionnait que le premier).
- Précisé : le frontend possède glisser-déposer, galerie de démonstration et affichage de la latence serveur, mais **ni webcam, ni latence client, ni ESLint, ni Dockerfile** (recherche de `getUserMedia`, `performance.now`, configuration ESLint : aucune occurrence).

---

## 3. État actuel du projet

| Domaine | État | Preuve |
|---|---|---|
| Données Pothole Mix v2 | ✅ versionnées (DVC, 13 024 fichiers, 3,93 Go), auditées | `data.dvc`, tags `data-raw-v1` / `data-processed-v1`, `reports/data_audit.json` |
| Préparation (masques indexés, manifest) | ✅ | `src/data/prepare.py`, `data/processed/manifest.csv`, `class_stats.json` |
| Fuite de données | ✅ contrôlée (drapeaux, périmètres de sensibilité) | `src/data/leakage.py`, `reports/leakage_summary.json` |
| Entraînement R1-R4 | ✅ terminé (Colab + Kaggle) | `configs/r*.yaml`, MLflow exp. 4, `summary.json` sur H: |
| Sélection sur validation | ✅ R1 (val mIoU fg 0,5412) | `reports/final_test/selection_by_validation.json` |
| Évaluation finale test | ✅ une seule fois | `reports/final_test/`, `reports/final_test_ledger.csv` |
| MLflow tracking + métriques test | ✅ (store local) | `mlflow/mlflow.db`, `mlruns/` |
| Model Registry | 🟡 v1 alias `candidate` | registre MLflow |
| ONNX FP32 + parité + benchmark | ✅ | `reports/onnx_r1*/` |
| INT8 | ✅ évalué (candidat) | `reports/quantization_r1/` |
| DVC des modèles | ✅ (remote G:, commit `df25074`) | `models/checkpoints.dvc`, `models/onnx/*.dvc` |
| API FastAPI | ❌ | `backend/app/__init__.py` vide, `backend/tests/` vide |
| Frontend | 🟡 riche, mode démo, contrat « détection » | `frontend/smartmunicipality-ai-redesign/` |
| Docker / Compose | ❌ | aucun fichier |
| CI GitHub | 🟡 workflow écrit, jamais exécuté | `.github/workflows/ci-tests.yml`, `git remote -v` vide |
| README / rapport LaTeX | ❌ | absents |

---

## 4. Structure actuelle commentée

```
projet deep/
├── .github/workflows/ci-tests.yml   [Git] CI lint+tests ; jobs backend/frontend conditionnels ; jamais exécutée
├── .vscode/                         [Git] réglages éditeur
├── .dvc/                            config [Git] (remote storage = chemin Colab) ; config.local [ignoré]
│                                    (storage = H:, models = G:) ; cache [ignoré, 13 026 objets] ; tmp
├── .dvcignore  .flake8  pytest.ini  [Git]
├── .gitignore                       [Git] /data, mlflow/, mlruns/, runs/, reports/figures/, ONNX d'audit…
├── data.dvc                         [Git] pointeur DVC de data/
├── data/                            [DVC] structure d'origine du dataset (NE PAS DÉPLACER)
│   ├── training/ validation/ testing/<source>/{images,masks}   images brutes (2,7 / 0,4 / 0,8 Go)
│   ├── processed/{manifest.csv, class_stats.json, masks/}      masques indexés (référencés par le manifest)
│   └── readme.txt  SOURCE.md        provenance et licences
├── configs/                         dataset.yaml, r1..r4 [Git] ; final_test.yaml [NON SUIVI]
├── src/                             code ML (scripts, pas de notebook)
│   ├── data/      audit, prepare, leakage, dataset                      [Git]
│   ├── models/    architecture, train, metrics, evaluate, compare, run_all [Git]
│   │              test.py (évaluation finale), export_onnx, onnx_fix_output_shape,
│   │              benchmark, quantize_onnx, compare_quantized           [NON SUIVIS]
│   └── utils/     config, visualize                                     [Git]
├── tests/                           7 fichiers [Git] + test_final_test.py [NON SUIVI] ; 35 tests
├── notebooks/colab_train.ipynb      [Git] orchestration Colab (sans sorties enregistrées)
├── models/                          [binaires DVC, ignorés par Git]
│   ├── checkpoints/<run>/best.pt    4 checkpoints (≈ 401 Mo) — checkpoints.dvc [Git]
│   ├── onnx/                        FP32 corrigé + INT8 (DVC) ; ONNX d'origine + qpreproc (audit, ignorés) ;
│   │                                métadonnées : portable [Git], 2 autres [NON SUIVIES, audit]
│   └── staging/  production/        VIDES
├── reports/                         audits données [Git] ; final_test/, onnx_r1*/, quantization_r1/,
│                                    dvc_audit/, project_*_audit/, final_test_ledger.csv [NON SUIVIS] ;
│                                    figures/ [ignoré : images du dataset]
├── mlflow/  mlruns/                 store MLflow local [ignorés] (2,4 Mo + 111 Mo)
├── backend/app/__init__.py          vide ; backend/tests/ VIDE
├── frontend/smartmunicipality-ai-redesign/   application Next.js — DÉPÔT GIT IMBRIQUÉ [NON SUIVI]
├── report/  logs/                   VIDES
├── GUIDE_IMPLEMENTATION_VS_CODE.md  [Git] guide interne (288 Ko)
├── requirements.txt  requirements.lock.txt   [Git] dépendances d'entraînement
└── (absents) README.md, docker-compose.yml, Dockerfiles, .env.example, dvc.yaml, rapport_technique.pdf
```

Hors dépôt : runs d'origine (`best.pt`, `last.pt`, historiques) sur `H:\Mon Drive\smartmunicipality-runs\`
(lecture seule) ; sauvegardes vérifiées sur `G:\Mon Drive\smartmunicipality-g\` (`mlops_backup_*`,
`mlflow_step2_backup_*`, `dvc-models/`) ; second dossier projet `Desktop\projet mlops\SmartMunicipality-AI`
(dépôt d'un autre membre avec PR) **[relation à clarifier]** ; scripts de sauvegarde/migration MLflow
dans le scratchpad temporaire de session (non versionnés).

**Fichiers volumineux (> 10 Mo, hors `data/`, `.venv`, caches)** : uniquement `models/` (4 × `best.pt`
93-102 Mo, 3 ONNX FP32 93 Mo, INT8 24 Mo) — tous **ignorés par Git** et, pour ceux retenus, **versionnés
par DVC**. Aucun binaire suivi par Git (`git ls-files` sans `.pt/.onnx/.db`).

**Dossiers vides** : `backend/tests`, `logs`, `models/production`, `models/staging`, `report`.

**Sous-dépôt Git** : `frontend/smartmunicipality-ai-redesign/.git` (origin : dépôt GitHub personnel `smartmunicipality-ai-redesign`).

**Fichiers sensibles (présence seulement)** : `frontend/.../.env.local` (ignoré) et `.env.example`
(non ignoré, à vérifier qu'il ne contient aucune valeur réelle) ; aucun autre fichier de type credentials/secret.

---

## 5. Audit des notebooks

Une seule notebook dans le projet.

| Élément | `notebooks/colab_train.ipynb` |
|---|---|
| Objectif | Orchestration **reproductible** de l'entraînement R1-R4 sur Colab GPU |
| Étapes (31 cellules) | 1 paramètres Drive · 2 montage Drive (2e compte, garde-fous) · 3 GPU/versions · 4 clone du git bundle · 5 dépendances figées + `pip freeze` sur Drive · 6 remote DVC, `dvc pull`, `dvc status`, contrôle d'intégrité (3340/496/504) · 7 vérification des loaders (train/val seulement) · 8 restauration du store MLflow depuis Drive · 9 tests de fumée R1/R2 · 10 test de reprise · 11 mesure du budget GPU · 12 `run_all` (R1→R4, reprise) · 13 état des runs · 14 évaluation finale via `run_all --evaluate` |
| Dépendances | `src/models/train.py`, `run_all.py`, `src/data/dataset.py`, configs `r1..r4`, remote DVC, Drive `smartmunicipality-runs` |
| Sorties enregistrées | **Aucune** (0 sortie ; `execution_count` nul partout) : aucun résultat dans la notebook — les résultats sont dans MLflow, H: et `reports/` |
| Répétitions | Aucune (notebook unique) |
| Cellules à signaler | Cellule 14 (évaluation sur le test) **obsolète** : l'évaluation finale a été faite par `src/models/test.py` ; elle est bloquée par `assert TRAINING_FINAL` (= `False`), mais si on la débloque, `evaluate.py` ne consulte pas `reports/final_test_ledger.csv` → **risque de seconde évaluation du test** |
| Risques de réexécution | Cellules 9-12 (entraînement, GPU) ; cellule 14 (test). Ne jamais réexécuter |
| Rôle final | Preuve de reproductibilité de l'entraînement (revue MLOps) |
| Recommandation | **Conserver** ; **documenter** (README) ; signaler la cellule 14 comme obsolète (modification à décider séparément) |

Notebooks **non présentes** : les sessions Kaggle (fin de R3, R4) — leur provenance est tracée par les
tags MLflow (`execution_environment = kaggle`, `migration.*`) **[le notebook Kaggle lui-même n'est pas dans le dépôt]**.
Pas de notebook d'exploration : l'exploration est faite par des **scripts** (`src/data/audit.py`) et
documentée dans `reports/data_audit.json` et le guide interne. Correspondance avec la structure demandée :

| Étape demandée | Réalisée par |
|---|---|
| 1 Data exploration | `src/data/audit.py` → `reports/data_audit.json`, planches `reports/figures/` |
| 2 Data preparation | `src/data/prepare.py` → `data/processed/` |
| 3 Masks / vérifications | `audit.py check`, `leakage.py`, tests `test_dataset.py`, `test_leakage.py` |
| 4-5 Training U-Net / DeepLabV3+ | `src/models/train.py` + configs, orchestré par `colab_train.ipynb` / `run_all.py` |
| 6 Comparaison | `src/models/test.py` (bootstrap), MLflow |
| 7 Évaluation et analyse | `src/models/test.py` → `reports/final_test/` |
| 8 ONNX et optimisation | `export_onnx.py`, `onnx_fix_output_shape.py`, `benchmark.py`, `quantize_onnx.py`, `compare_quantized.py` |

Il n'est **pas** recommandé de créer des notebooks pour remplir cette structure.

---

## 6. Audit Data Preparation

| Point | Constat | Preuve |
|---|---|---|
| Source / version | Pothole Mix v2, Mendeley, DOI 10.17632/kfth5g2xk3.2, public | `data/SOURCE.md`, `data/readme.txt` |
| Licence | Deux mentions (CC BY NC 3.0 / CC BY-NC-SA 4.0) ; usage non commercial | `data/SOURCE.md` |
| Structure | `training|validation|testing/<6 sources>/{images,masks}` (structure d'origine conservée) | `configs/dataset.yaml` |
| Appariement | 3340 / 496 / 504 paires, 0 orphelin, tailles image = masque | `reports/data_audit.json` |
| Classes | 3 : background (0), crack (1), pothole (2) ; masques RGB décodés par palette, 0 pixel hors palette | `configs/dataset.yaml`, `prepare.py`, `data_audit.json` |
| Déséquilibre | train : fond 98,3 %, fissure 1,2 %, nid-de-poule 0,45 % | `data/processed/class_stats.json` |
| Lecture / EXIF | PIL sans correction d'orientation (masques alignés sur les dimensions brutes ; 155/250 crack500 train concernées) | `src/data/dataset.py`, `data_audit.json` |
| Resize / normalisation | `A.Resize(512,512)` bilinéaire (masque au plus proche voisin), normalisation ImageNet fixe | `dataset.py` |
| Augmentation | **train uniquement** : flip H, Affine (±15 % échelle, ±10°), luminosité/contraste ; graine par worker | `dataset.py` (`build_transform`, `seed_worker`) |
| Split | Split officiel conservé (non modifié) | manifest `split` |
| Fuite | Drapeaux par règles de noms (edmcrack600, crack500, cracks-and-potholes) + dHash ; test : 117/504 signalées, 387 « faible risque » | `src/data/leakage.py`, `reports/leakage_summary.json`, `near_duplicates.csv` |
| Traçabilité | `data.dvc` (`efebef2d….dir`), tags Git, empreinte DVC dans chaque run MLflow | `data.dvc`, tags MLflow `dvc_data_md5` |
| Cohérence avec le déploiement | Recette numpy/OpenCV de référence = `SegDataset` (écart 4,8e-7), documentée dans les métadonnées ONNX | `reports/onnx_r1/export_report.md`, `models/onnx/R1_onnx_shapefix_metadata_portable.json` |

Risques : revue visuelle complète des planches d'audit non terminée (guide interne § 18.4) ; licences des
sous-datasets à citer dans README/rapport ; la décision EXIF côté API reste à prendre (photos de téléphone).

---

## 7. Audit Training et expériences

| Élément | Constat | Preuve |
|---|---|---|
| Expériences | R1 U-Net/ResNet-34 WCE+Dice ; R2 DeepLabV3+/ResNet-50 WCE+Dice ; R3 U-Net/R34 WCE ; R4 U-Net/R34 Dice | `configs/r1..r4.yaml` |
| Protocole commun | graine 42, 512 px, 30 époques max, batch 8, AdamW lr 3e-4 (wd 1e-4), CosineAnnealing, AMP, patience 8 sur mIoU val fg | configs, `src/models/train.py` l. 299-304, 435 |
| Pondération | WCE : poids 1/√fréquence calculés sur le train seul ; interdits avec Dice seule | `train.py` l. 79-87, 214 |
| Sélection | meilleur mIoU de validation (fond exclu) | `best.pt` (`val_miou_fg`), `selection_by_validation.json` |
| Résultats val | R1 0,5412 (ép. 15, arrêt anticipé ép. 23) ; R2 0,5190 (ép. 25) ; R3 0,4569 (ép. 30) ; R4 0,5134 (ép. 28) | `summary.json` (H:), MLflow |
| Reprise | `last.pt` (état complet) ; R3 repris sur Kaggle (run MLflow distinct relié par tag) | `train.py`, tags `resumed_from_mlflow_run` |
| Environnements | Colab (R1, R2, R3 ép. 1-20), Kaggle (R3 ép. 21-30, R4) — versions de torch différentes | tags `env.*` |
| Reproductibilité | graines fixées, dépendances figées (notebook), `requirements.lock.txt` (CPU local) ; **non bit-exacte** (GPU différents) | — |
| Limite | 30 époques ont pu limiter R2-R4 (meilleure époque proche de la fin) | `summary.json` |

Rien n'est à relancer. Le workflow réel est : `audit → prepare → leakage → train (Colab/Kaggle, MLflow) →
sélection val → test unique → ONNX → INT8 → DVC modèles`.

---

## 8. Audit modèles et ONNX

| Fichier | Rôle | Gestion | Utile au projet final |
|---|---|---|---|
| `models/checkpoints/<run>/best.pt` ×4 | Poids sélectionnés R1-R4 | DVC (G:), copies de H: | ✅ traçabilité (R1 = source de l'export) |
| `last.pt` ×4 (H: uniquement) | États de reprise | hors dépôt, non DVC | ❌ pour la livraison ; conserver sur H: |
| `models/onnx/R1_unet_resnet34_shapefix.onnx` | **Référence FP32** (sortie déclarée corrigée) | DVC | ✅ modèle de référence |
| `models/onnx/R1_unet_resnet34_int8.onnx` | **Variante INT8** (24,7 Mo) | DVC | ✅ variante légère |
| `models/onnx/R1_unet_resnet34.onnx` | Export d'origine (annotation fausse) | ignoré, audit | ⚙️ intermédiaire (traçabilité) |
| `models/onnx/R1_unet_resnet34_fp32_qpreproc.onnx` | Entrée de quantification | ignoré, audit | ⚙️ intermédiaire régénérable |
| `R1_onnx_shapefix_metadata_portable.json` | Contrat E/S, provenance, prétraitement | Git | ✅ sera exposé par `/model/metadata` |
| `R1_onnx_metadata.json`, `R1_onnx_shapefix_metadata.json` | Métadonnées d'audit (chemins H:) | non suivis | ⚙️ audit (référencés par SHA256SUMS) |
| Registre MLflow `smartmunicipality-roads` v1 | Modèle PyTorch R1, alias `candidate` | store local | 🟡 Staging/Production à faire pour le modèle servi |
| `models/staging/`, `models/production/` | Vides | — | à alimenter (copie DVC du modèle servi) |

Présentation recommandée : « **R1 ONNX FP32 = référence** (parité 0 pixel différent avec PyTorch) ;
**INT8 = variante** (÷4 en taille, ≈ ×1,46 en latence, −0,0033 mIoU fg, −0,013 IoU nid-de-poule) ».
Le choix du modèle servi est une décision (§ 20).

---

## 9. Audit de la pipeline

| Étape | Statut | Preuve | Automatisation possible |
|---|---|---|---|
| Dataset | ✅ terminé | `data.dvc` | — |
| Exploration | ✅ (scripts) | `audit.py`, `data_audit.json` | `dvc.yaml` (stage audit) |
| Data preparation | ✅ | `prepare.py`, manifest | `dvc.yaml` (stage prepare) |
| Data validation / fuite | ✅ | `leakage.py`, `*_risk_flags.csv` | `dvc.yaml` |
| Training | ✅ (GPU distant) | MLflow, H: | ⚠️ non automatisable localement (GPU) |
| Validation / sélection | ✅ | `selection_by_validation.json` | — |
| Evaluation (test) | ✅ **une seule fois** | `reports/final_test/` | ❌ ne doit pas être automatisée (unicité) |
| Export ONNX | ✅ | `reports/onnx_r1*` | `dvc.yaml` possible |
| Quantification | ✅ expérimental (candidat) | `reports/quantization_r1/` | `dvc.yaml` possible |
| Model Registry | 🟡 partiel | registre v1 `candidate` | script de promotion |
| API | ❌ | — | — |
| Frontend | 🟡 démo | `frontend/…` | — |
| Docker | ❌ | — | — |
| CI/CD | 🟡 écrite, non exécutée | `ci-tests.yml` | GitHub Actions |

**`dvc.yaml`** : optionnel selon [G] p. 7. Pertinent **seulement** pour documenter et rejouer
`prepare` (et éventuellement `export_onnx`) ; **à ne pas** créer pour train/test (GPU distant, test
unique). Recommandation : ne pas le créer, sauf si le temps le permet après les exigences obligatoires.

### Représentation visuelle proposée (README / rapport)

```mermaid
flowchart LR
  A[Pothole Mix v2<br/>DVC data.dvc] --> B[Audit & EDA<br/>audit.py]
  B --> C[Préparation<br/>prepare.py → manifest + masques]
  C --> D[Contrôle de fuite<br/>leakage.py]
  D --> E[Entraînement R1–R4<br/>train.py · Colab/Kaggle · MLflow]
  E --> F[Sélection sur validation<br/>R1 U-Net/R34]
  F --> G[Test final unique<br/>test.py · bootstrap]
  F --> H[Export ONNX + parité<br/>export_onnx.py]
  H --> I[INT8 statique<br/>quantize_onnx.py]
  H --> J[DVC modèles · remote G:]
  I --> J
  J --> K[MLflow Registry<br/>Staging → Production]
  K --> L[API FastAPI<br/>ONNX Runtime]
  L --> M[Frontend React]
  L --> N[Docker Compose]
  M --> N
  N --> O[CI/CD GitHub Actions]
  classDef done fill:#d4edda;
  classDef todo fill:#f8d7da;
  class A,B,C,D,E,F,G,H,I,J done;
  class K,L,M,N,O todo;
```

---

## 10. Audit Git / DVC

| Point | Constat (lecture seule) |
|---|---|
| HEAD / branches | `df25074` sur `main` ; une seule branche ; **aucun remote** |
| Historique | 5 commits (`dea1265` données+pipeline, `f0c7562` masques+orchestration, `039eaa4` docs DVC, `df25074` modèles DVC), auteur unique |
| Tags | `data-raw-v1`, `data-processed-v1` |
| Suivis | 57 fichiers (code src d'origine, tests d'origine, configs r1-r4, rapports d'audit données, `.dvc`, guide) |
| **Non suivis (à commiter)** | `src/models/{test,export_onnx,onnx_fix_output_shape,benchmark,quantize_onnx,compare_quantized}.py`, `tests/test_final_test.py`, `configs/final_test.yaml`, `reports/{final_test,onnx_r1,onnx_r1_benchmark_ac,onnx_r1_shapefix,quantization_r1,dvc_audit,project_*_audit}/`, `reports/final_test_ledger.csv` |
| Non suivis (à garder hors Git) | `models/onnx/R1_onnx_metadata.json`, `R1_onnx_shapefix_metadata.json` (audit, chemins H:) ; `frontend/` (dépôt imbriqué, décision) |
| Ignorés | `/data`, `mlflow/`, `mlruns/`, `runs/`, `logs/`, `reports/figures/`, binaires de `models/`, ONNX d'audit |
| DVC | `data.dvc` (remote `storage` = H: via `config.local`, chemin Colab dans `config`) ; `models/checkpoints.dvc`, `models/onnx/*.dvc` (`remote: models` = G:, **défini seulement dans `config.local`**) |
| Qualité | `flake8` : 0 erreur ; `black --check` : **1 fichier à reformater** (`tests/test_final_test.py`) |
| Risques | Figure `reports/final_test/figures/qualitative_fixed_rule.png` (8,8 Mo, images du dataset) non ignorée ; `.env.example` du frontend non ignoré [contenu à vérifier par l'équipe] ; `dvc status -c` ne vérifie pas les sorties à `remote:` (limite DVC 3.67.1, documentée) |

### Stratégie de commits proposée (par thème)

1. `style(tests): format test_final_test.py with black`
2. `feat(eval): final test evaluation script, config and tests` — `src/models/test.py`, `configs/final_test.yaml`, `tests/test_final_test.py`
3. `docs(reports): final test results and ledger` — `reports/final_test/` (sans la figure contenant des images du dataset, décision) + `reports/final_test_ledger.csv`
4. `feat(onnx): ONNX export, output-shape fix and CPU benchmark` — 3 scripts + `reports/onnx_r1*/`
5. `feat(quant): INT8 static quantization experiment` — 2 scripts + `reports/quantization_r1/`
6. `docs(audit): DVC and project audits` — `reports/dvc_audit/`, `reports/project_*_audit/`

---

## 11. Audit MLflow

| Point | Constat |
|---|---|
| Store | local `mlflow/mlflow.db` (SQLite, schéma `f4a9b2c7d1e6`, MLflow 3.18) + `mlruns/` ; chemins d'artefacts relatifs (lancer l'UI depuis la racine) ; provenance dans `mlflow/LOCAL_STORE_PROVENANCE.json` |
| Expériences | 0 Default, 1 smoke-tests, 2 resume-check, 3 timing, **4 smartmunicipality-roads** |
| Runs exp. 4 | R1 `69a484f5`, R2 `3820b5ed`, R3 `a802c8db` (ép. 1-20, KILLED, interrompu) + `0540acc0` (ép. 21-30), R4 `11d12b06` — 26 params, ≈ 32 métriques d'entraînement + 124 métriques `final_test_*` par run, tags `git_commit`, `dvc_data_md5`, `final_test.*` |
| Artefacts | config, figures (courbes, grille val), history, `final_test/` (13 fichiers), `registry/pytorch_model` (R1) |
| Registry | `smartmunicipality-roads` v1 (R1 PyTorch, pickle), alias `candidate` ; **pas de Staging/Production** |
| Sauvegardes | original sur H: (non modifié) ; G: `mlops_backup_*`, `mlflow_step2_backup_*` ; copie locale `Desktop\smartmunicipality_mlflow_backups\` |
| Cohérence | métriques test = `summary_global.csv` (vérifié lors de l'intégration) |

À documenter : commande `mlflow ui --backend-store-uri sqlite:///mlflow/mlflow.db` depuis la racine ;
nécessité de `MLFLOW_ALLOW_MODEL_CODE_EXECUTION=true` pour recharger le modèle pickle ; les deux runs de R3 ;
la promotion future (version ONNX → `staging` → `production`, cf. `evaluate.promote` existant).

---

## 12. Audit frontend

| Point | Constat | Preuve |
|---|---|---|
| Framework | Next.js (React 19 [à vérifier], TypeScript), Tailwind 4, shadcn, Recharts, Leaflet, SWR ; 21 dépendances | `package.json` |
| Pages | accueil, login/sign-up/mot de passe, `dashboard/` (analytics, anomalies, history, map, road-damage, waste, settings) | `app/` |
| Client API | `/health`, `/model/metadata`, `/predict`, `/predict/visualize` via `NEXT_PUBLIC_API_BASE_URL` ; champ `task` | `lib/api/client.ts` |
| Format attendu | **détection** : `detections[{bbox, class_name, confidence, mask:[[x,y]...]}]`, `image_width/height`, `inference_ms`, `model_version` | `lib/api/client.ts` |
| Compatibilité segmentation | 🟡 : le masque sémantique devra être converti (composantes connexes → boîte + polygone + score) **ou** le frontend devra afficher un masque raster | — |
| Upload / glisser-déposer | ✅ | `detection-workspace.tsx` l. 193-215 |
| Galerie | 🟡 échantillons de démonstration | `lib/demo/data.ts` |
| Webcam | ❌ | aucune occurrence `getUserMedia` |
| Latence | serveur ✅ (affiche `inference_ms`) ; client ❌ | `detection-workspace.tsx` l. 123 |
| Barres de progression | ❓ composant présent, usage non confirmé | `components/ui/progress.tsx` |
| Réseau / hors ligne | Supabase (authentification), `@vercel/analytics` ; mode démo existant (`NEXT_PUBLIC_DEMO_MODE`) | `lib/supabase/`, `lib/demo-mode.ts` |
| ESLint / tests / Docker | ❌ / ❌ / ❌ | pas de config ni script `lint` ; pas de `Dockerfile` |
| Dépôt | Git imbriqué, origin GitHub personnel, historique v0/Vercel | `.git` imbriqué |
| Gestionnaires | `package-lock.json` **et** `pnpm-lock.yaml` (double) | racine du frontend |

Architecture recommandée : backend FastAPI qui renvoie à la fois un **masque encodé** (PNG/RLE ou
polygones par composante) et des **statistiques par classe** (part de pixels, confiance moyenne →
barres de progression), `inference_ms` serveur, version du modèle ; frontend en mode hors ligne pour la
démo (Supabase/Vercel désactivés), webcam via `getUserMedia`, latence client par `performance.now()`.

---

## 13. Audit Docker / CI/CD

| Élément | Exigé par [G] | État |
|---|---|---|
| Dockerfile backend multi-stage | ✅ p. 7 § 5.3 | ❌ absent |
| Dockerfile frontend multi-stage | ✅ p. 7 § 5.3 | ❌ absent |
| `docker-compose.yml`, `up --build` | ✅ p. 6-7 | ❌ absent (Docker installé) |
| CI lint flake8/black | ✅ p. 7 | 🟡 écrit ; black échoue localement sur 1 fichier |
| CI eslint | ✅ p. 7 | ❌ |
| CI pytest inférence + endpoints | ✅ p. 7, p. 11 | 🟡 35 tests pipeline ; aucun test API |
| CI build conteneurs (`docker-build.yml`) | ✅ p. 7 | ❌ |
| CI exécutée (Actions vertes) | ✅ p. 8 (jalon 4) | ❌ pas de remote |
| Monitoring / dérive | ❓ (vision p. 1 ; exemple [MP] p. 3) | ❌ — facultatif à confirmer |

---

## 14. Audit documentation

| Document | Exigé | État |
|---|---|---|
| `README.md` (installation 1 clic) | ✅ [G] p. 7, p. 10 ; [MP] p. 7 | ❌ |
| `rapport_technique.pdf` (LaTeX) | ✅ [G] p. 7, p. 10 | ❌ ; `report/` vide ; LaTeX non installé |
| Cahier des charges | document de l'équipe | 🟡 v1.0 décrit un autre périmètre → v2 ou justification |
| Documentation technique | recommandée | 🟡 riche mais dispersée (guide interne, rapports) |
| Reproduction / démonstration | ✅ (README, soutenance [G] p. 11) | ❌ instructions à rédiger |
| Livrables mi-parcours | [MP] p. 6 | ❓ aucun tag/commit correspondant dans ce dépôt |

---

## 15. Problèmes, redondances et risques

| # | Problème | Gravité | Justification |
|---|---|---|---|
| 1 | Travail récent non commité (6 scripts, 1 test, 1 config, 7 dossiers de rapports) | Élevée | Traçabilité du code des résultats finaux |
| 2 | Aucun remote GitHub, une branche, un auteur | Élevée | [G] p. 2 objectif 5, p. 8 jalon 1 ; [MP] p. 6 critère 3 |
| 3 | Trois dépôts (celui-ci, `projet mlops\SmartMunicipality-AI`, frontend) | Élevée | Un seul dépôt doit être livré |
| 4 | Frontend en dépôt Git imbriqué, double lockfile | Moyenne | `git add frontend` = lien vide ; builds non déterministes |
| 5 | Contrat API frontend « détection » vs modèle « segmentation » | Moyenne | Intégration |
| 6 | Cellule 14 de la notebook obsolète et risquée | Moyenne | Seconde évaluation du test possible si débloquée ; idem `evaluate.py --split test`, `run_all --evaluate` (ledger différent) |
| 7 | Remote DVC `models` seulement en `config.local` | Moyenne | `dvc pull` impossible sur un autre poste sans configuration |
| 8 | Figure de rapport avec images du dataset non ignorée | Moyenne | Licence non commerciale, décision D4 |
| 9 | `black` : 1 fichier non conforme | Faible | CI rouge |
| 10 | Dossiers vides (`report`, `logs`, `backend/tests`, `models/staging|production`) | Faible | Seront remplis ; pas à supprimer |
| 11 | Nom `src/models/test.py` ambigu | Faible | Référencé par SHA (MLflow, rapports) : **ne pas renommer**, documenter |

**Redondances (aucune suppression proposée)** :
- Trois métadonnées ONNX (`R1_onnx_metadata.json`, `R1_onnx_shapefix_metadata.json`, `…_portable.json`) : seule la portable est utile à la livraison ; les deux autres sont référencées par des manifestes SHA → **à conserver hors Git**.
- Deux ONNX FP32 (d'origine et corrigé) + qpreproc : un seul est servi ; les autres sont des intermédiaires d'audit (ignorés) → **conserver**.
- `reports/onnx_r1/benchmark.json` (mesuré sur batterie, invalidé) remplacé par `reports/onnx_r1_benchmark_ac/` → **conserver, documenter** comme remplacé.
- Deux audits de structure (`project_structure_audit.md`, ce rapport) et l'audit de conformité : historiques → conserver.

---

## 16. Arborescence cible proposée

```
smartmunicipality-ai/                         (dépôt unique, remote GitHub)
├── .github/workflows/
│   ├── ci-tests.yml                          existant, étendu (backend, eslint)
│   └── docker-build.yml                      à créer
├── data/  data.dvc  .dvcignore               INCHANGÉS
├── configs/                                  inchangé
├── src/{data,models,utils}/                  inchangé (+ scripts récents commités)
├── notebooks/colab_train.ipynb               inchangé (documenté)
├── tests/                                    inchangé (tests ML)
├── models/
│   ├── checkpoints.dvc  onnx/*.dvc           FAIT
│   └── production/                           modèle servi (+ métadonnées), via DVC
├── backend/                                  à créer : Dockerfile, requirements.txt, app/{main,schemas,inference}.py, tests/
├── frontend/                                 React (Next.js) à plat : Dockerfile, package.json, app/, components/, lib/
├── docker-compose.yml  .env.example          à créer
├── reports/                                  inchangé (+ index des rapports dans le README)
├── report/main.tex                           à créer → rapport_technique.pdf
├── docs/                                     optionnel (guide interne, cahier des charges v2)
├── mlflow/  mlruns/                          locaux (ignorés), documentés
└── README.md                                 à créer
```

---

## 17. Tableau des changements structurels proposés (aucun exécuté)

| Élément actuel | Action envisagée | Destination | Justification | Risques | Dépendances |
|---|---|---|---|---|---|
| `data/training|validation|testing`, `data/processed` | **Conservation** + documentation | — | Référencés par `data.dvc`, manifest, tags, `dvc_data_md5` MLflow, test final | Déplacer casserait la traçabilité | — |
| `src/models/test.py` | **Conservation** + documentation | — | SHA dans MLflow/rapports | Renommer casse les références | — |
| `configs/`, `reports/*` | **Conservation** | — | Chemins cités dans les rapports et MLflow | — | — |
| `frontend/smartmunicipality-ai-redesign/` | **Déplacement** (copie à plat des sources, sans `.git`, `node_modules`, `.next-dev`, `.env.local`) **ou** sous-module | `frontend/` | Arborescence [G] p. 7 | Perte d'historique (copie) ; secrets ; double lockfile | Décision dépôt/frontend |
| `GUIDE_IMPLEMENTATION_VS_CODE.md` | **Déplacement** optionnel | `docs/` | Racine plus lisible | Liens internes | Aucune |
| `models/onnx/<modèle servi>` | **Création future** (copie DVC) | `models/production/` | Séparer servi / audit | Duplication (DVC) | Choix FP32/INT8 |
| ONNX d'audit, métadonnées d'audit | **Conservation** hors Git | — | Référencés par SHA256SUMS | — | — |
| `reports/final_test/figures/qualitative_fixed_rule.png` | **Exclusion Git** (règle `.gitignore`) | — | Licence | Aucune | Décision |
| `report/`, `logs/`, `backend/tests/`, `models/staging|production` | **Conservation** (remplis plus tard) | — | Emplacements prévus | — | — |
| `backend/`, `docker-compose.yml`, `.env.example`, `README.md`, `report/main.tex`, `docker-build.yml` | **Création future** | voir § 16 | Exigences [G] | — | Étapes 3-8 |
| Cellule 14 de la notebook | **Documentation** (modification éventuelle à décider) | — | Évaluation finale déjà faite | Réévaluation du test | Décision |
| Aucune | **Suppression** | — | Aucune suppression nécessaire | — | — |

---

## 18. Pipeline visuelle proposée

Voir § 9 (diagramme Mermaid, compatible GitHub). Version texte :

```
Pothole Mix (DVC) → Audit/EDA → Préparation → Contrôle de fuite → Entraînement R1–R4 (MLflow)
   → Sélection (validation) → Test final unique → Export ONNX (parité) → INT8 → DVC modèles
   → [à faire] Registry Staging/Production → API FastAPI → Frontend → Docker Compose → CI/CD
```

---

## 19. Plan d'action par étapes

| Étape | Objectif | Fichiers | Actions | Prérequis | Risques | Validation | Ne pas toucher |
|---|---|---|---|---|---|---|---|
| 0 Décisions | Fixer le cadre | — | Répondre au § 20 | — | — | Accord écrit | — |
| 1 Organisation | Rendre le dépôt propre | `.gitignore`, `tests/test_final_test.py` | black ; règle d'exclusion de la figure ; documenter cellule 14 | 0 | Faible | flake8/black/pytest verts | données, checkpoints, MLflow, rapports |
| 2 Git / GitHub | Historique lisible + remote | dépôt | 6 commits thématiques (§ 10) ; remote ; push ; CI | 0, 1 | Publication | Actions vertes | binaires, `.env*` |
| 3 API FastAPI + tests | Exigence [G] § 5.1 | `backend/` | `main.py`, `schemas.py`, `inference.py` (ORT, prétraitement identique), tests, Dockerfile | 2 | Contrat | pytest API, `/docs`, 400/503 | modèles DVC, test |
| 4 MLflow Registry | Staging/Production | `mlflow/`, `models/production` | enregistrer l'ONNX servi, alias | 3, choix modèle | Faible (sauvegarde préalable) | alias visibles | runs existants |
| 5 Frontend | Intégration réelle | `frontend/` | intégration à plat, contrat, webcam, latence client, barres, ESLint, mode hors ligne, Dockerfile | 0, 3 | Moyen | build + lint + démo | backend |
| 6 Docker | Lancement en une commande | `docker-compose.yml`, `.env.example` | compose backend + frontend (+ MLflow UI optionnel) | 3, 5 | Moyen | `docker compose up --build` sur clone propre | — |
| 7 CI/CD | Exigence [G] p. 7 | `.github/workflows/` | eslint, tests API, `docker-build.yml` | 2, 6 | Faible | Actions vertes | — |
| 8 README + rapport | Livrables | `README.md`, `report/` | rédaction, figures existantes, pipeline § 9 | 3-7 | Faible | relecture | résultats (citer, ne pas recalculer) |
| 9 Validation finale | Soutenance | — | tests T1-T8 (sans split test), répétition | 1-8 | — | démo chronométrée | test final |

---

## 20. Décisions nécessitant votre approbation

1. **Dépôt de référence** (ce dépôt / `projet mlops\SmartMunicipality-AI` / fusion).
2. **Intégration du frontend** (copie à plat ou sous-module) ; Supabase/Vercel conservés ou désactivés pour la démo ; un seul lockfile.
3. **Format de sortie de l'API** (masque encodé, polygones par composante, statistiques par classe).
4. **Modèle servi** : ONNX FP32 (référence) ou INT8.
5. **Remote DVC `models`** : déclaration versionnée (`.dvc/config`) ou documentation locale.
6. **Figure contenant des images du dataset** : exclusion de Git.
7. **Cellule 14 de la notebook** : documenter seulement, ou neutraliser.
8. **Cahier des charges** : v2 alignée ou justification des écarts dans le rapport.
9. **Monitoring/dérive** : à faire ou non (non exigé en [G] § 5).
10. **Mi-parcours** : livrables déjà rendus ? (aucune trace dans ce dépôt).
11. **Déplacement optionnel** du guide interne vers `docs/`.

---

## 21. Éléments protégés (à ne pas modifier, déplacer ni supprimer)

- `data/` (images, masques, `processed/`), `data.dvc`, tags `data-raw-v1`, `data-processed-v1`.
- `configs/r1..r4.yaml`, `configs/dataset.yaml`, `configs/final_test.yaml`.
- `src/` existant (notamment `train.py`, `evaluate.py`, `run_all.py`, `test.py`, scripts ONNX/quantification).
- `models/checkpoints/`, `models/onnx/*` (y compris intermédiaires d'audit), `models/*.dvc`.
- `reports/final_test/`, `reports/final_test_ledger.csv`, `reports/onnx_r1*/`, `reports/quantization_r1/`, `reports/dvc_audit/`, audits précédents, `SHA256SUMS.json`.
- `mlflow/`, `mlruns/` (store local et registre), `.dvc/config`, `.dvc/config.local`, `.dvc/cache`.
- `H:\Mon Drive\` (lecture seule, dont `last.pt`) ; sauvegardes `G:\Mon Drive\smartmunicipality-g\` (dont `dvc-models/`).
- Commits existants (`dea1265` → `df25074`) ; notebook `colab_train.ipynb` (ne jamais réexécuter).
- Le split test : aucune nouvelle évaluation.

---

## 22. Bilan final de l'audit

Le projet est **scientifiquement terminé, rigoureux et bien tracé** ; il lui manque la **couche
applicative et de livraison** exigée par [G] § 5 et § 6. L'organisation actuelle est saine sur le fond
(données et modèles hors Git, DVC, MLflow, rapports avec SHA), mais **incomplètement consolidée** : travail
récent non commité, absence de remote, frontend isolé dans son propre dépôt. La structure finale
recommandée **ajoute** `backend/`, `frontend/` (à plat), Docker, CI et documentation **sans déplacer**
les données ni les artefacts tracés. La première étape recommandée est de trancher les décisions 1 à 4
(§ 20), puis de consolider Git (étapes 1-2) avant de développer l'API.
