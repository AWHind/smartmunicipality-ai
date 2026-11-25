# Audit final de conformité et d'organisation — SmartMunicipality-AI

- Date : 2026-11-24 · dépôt racine du projet · HEAD `df25074` (branche `main`)
- Nature : audit **en lecture seule** ; seul ce rapport a été créé. Le rapport précédent
  (`reports/project_structure_audit/project_structure_audit.md`) est conservé comme référence.
- Aucun fichier modifié, déplacé ou supprimé ; H: et G: non touchés ; aucun entraînement, aucune
  évaluation, aucun accès au split test ; aucune commande DVC ou Git modifiante ; frontend non modifié.

## Sources citées

- **[G]** Guide du professeur, *Projet de module : Deep Learning Avancé 2026-2027*, H. Ghazouani,
  11 p. (`Downloads\Guide_Projet_Deep_Learning_Avance_MLops-11.pdf`). Référence obligatoire.
- **[MP]** *Évaluation de mi-parcours du projet*, 7 p. (`Downloads\SmartMunicipality-AI\Guide_Evaluation_Mi_Parcours.pdf`).
- **[CDC]** Cahier des charges *SmartMunicipality AI* v1.0 de l'équipe (`Downloads\SmartMunicipality_AI_Cahier_des_charges.pdf`).
- **[PG]** Plan de groupe *SmartMunicipality AI — Plan complet* (`Downloads\SmartMunicipality_AI_Guide_Complet_MLOps_3_Personnes-1.pdf`).

---

## 1. Corrections apportées à l'interprétation précédente

| Affirmation du rapport précédent | Correction |
|---|---|
| « Écart majeur : cahier des charges ≠ projet réalisé » (datasets drone, détection YOLO, mAP) | **Retirée comme non-conformité.** [G] p. 2 § 3 impose seulement « un et un seul axe majeur » et « un cas d'usage précis sur un jeu de données réel et public » ; [G] p. 4 § 4 présente les synopsis comme des exemples (« peuvent s'inspirer… ou proposer un sujet original »). Le choix Pothole Mix + U-Net / DeepLabV3+ + segmentation sémantique est une **liberté du groupe** (confirmée par l'encadrant selon vos indications). [G] p. 6 § 5.1 prévoit d'ailleurs explicitement « masque de segmentation » pour `/predict/visualize`. |
| Module déchets, PostgreSQL/PostGIS, carte, priorisation, 6 espaces React, Mask R-CNN « absents » | **Retirés des manques.** Ce sont des engagements internes de [CDC] v1.0, **pas des exigences de [G]**. Ils deviennent un point de **mise à jour documentaire** (le [CDC] décrit un autre périmètre). |
| « `dvc.yaml` absent » | [G] p. 7 § 6 le marque « (optionnel) » : **non requis**. |
| mAP@[.5:.95] / NMS de l'axe 3 | Défis cités pour la détection ([G] p. 3) ; le barème [G] p. 10 demande des « métriques d'évaluation adaptées ». mIoU / Dice / précision / rappel pixel sont adaptées à la segmentation sémantique : **choix justifié**, pas un manque. |
| Grad-CAM | Cité comme exemple d'axe 1 et de métrique ([G] p. 2, p. 10) ; **non requis** pour ce projet. |
| Monitoring / dérive | Mentionné dans la vision ([G] p. 1 § 1) et comme exemple de travail restant ([MP] p. 3) ; **absent des spécifications obligatoires** [G] § 5 et du barème : classé « recommandé, à confirmer ». |

---

## 2. Exigences : obligatoires, libres, réalisées

### 2.1 Obligatoires (preuve documentaire)

[G] § 5 « Spécifications Obligatoires » (p. 6-7), § 6 arborescence « à respecter scrupuleusement » (p. 7),
§ 7 jalons (p. 8), § 8 barème (p. 10), § 9 soutenance et erreurs critiques (p. 11) ; [MP] livrables (p. 6-7).

### 2.2 Laissées au groupe

Dataset, axe parmi les 4 (un seul), architectures, fonctions de perte, métriques « adaptées »,
framework React **ou** Angular, framework CSS parmi plusieurs, type de stockage DVC (S3 / GDrive / local,
[G] p. 6 fig. 1), mécanisme Staging/Production, organisation interne des rôles ([G] p. 2 « recommandé »).

### 2.3 Choix réalisés

Pothole Mix v2 (3 classes : fond, fissure, nid-de-poule) ; segmentation sémantique ; R1 U-Net/ResNet-34
WCE+Dice (retenu sur validation), R2 DeepLabV3+/ResNet-50 (modèle avancé), R3/R4 ablations de perte ;
PyTorch + segmentation-models-pytorch ; DVC sur Google Drive (H: données, G: modèles) ; MLflow local
SQLite ; ONNX opset 17 + ONNX Runtime ; INT8 statique ; frontend Next.js (React) + Tailwind + shadcn.

---

## 3. Tableau de conformité

Statuts : ✅ conforme · 🟡 partiellement conforme · ❌ absent · ❓ à vérifier.

### 3.1 Deep Learning et rigueur ([G] p. 10, dim. 1 — 6 pts)

| Exigence | Source | État réel | Preuve | Statut | Action |
|---|---|---|---|---|---|
| Un seul axe, dataset réel et public, cas d'usage précis | [G] p. 2 § 3 | Axe 3 (segmentation), Pothole Mix v2 (Mendeley, DOI 10.17632/kfth5g2xk3.2) | `data/SOURCE.md`, `data.dvc` | ✅ | Mentionner l'axe dans README/rapport |
| Architecture pertinente | [G] p. 10 | U-Net, DeepLabV3+ (encodeurs pré-entraînés) | `src/models/architecture.py`, `configs/r*.yaml` | ✅ | — |
| Prétraitement et augmentation rigoureux | [G] p. 10 | Resize 512, normalisation ImageNet fixe, augmentation train uniquement, lecture sans EXIF | `src/data/dataset.py` | ✅ | — |
| Pas de fuite de données | [G] p. 11 (erreur 3) | Audit doublons, drapeaux de risque, test évalué une fois, périmètres de sensibilité | `src/data/leakage.py`, `reports/*risk_flags.csv`, `reports/final_test/` | ✅ | — |
| Baseline vs modèle avancé | [G] p. 10 | R1 vs R2 + ablations R3/R4, bootstrap apparié | `reports/final_test/report.md` | ✅ | — |
| Métriques adaptées | [G] p. 10 | mIoU, Dice, précision, rappel (global, par classe, par source) | `src/models/metrics.py`, `metrics_R*.json` | ✅ | — |
| Optimisation des poids : quantification, ONNX Runtime | [G] p. 10 | Export ONNX, parité 0 px différent, INT8 (taille ÷4, latence ×1,46) | `reports/onnx_r1*/`, `reports/quantization_r1/` | ✅ | — |

### 3.2 MLOps et reproductibilité ([G] p. 6-7 § 5.3, p. 10 dim. 2 — 5 pts)

| Exigence | Source | État réel | Preuve | Statut | Action |
|---|---|---|---|---|---|
| DVC : données brutes versionnées, `.dvc` commités | [G] p. 6 § 5.3 | `data.dvc` (13 024 fichiers) commité, tags `data-raw-v1`, `data-processed-v1`, remote H: | `data.dvc`, `git tag` | ✅ | — |
| DVC : checkpoints de modèles versionnés | [G] p. 6 § 5.3 | `models/checkpoints.dvc` (4 `best.pt`) + 2 ONNX, remote `models` (G:) | commit `df25074` | 🟡 | Remote `models` défini seulement dans `.dvc/config.local` : à documenter (README) ou déclarer dans `.dvc/config` pour qu'un autre poste puisse `dvc pull` |
| MLflow : paramètres, métriques, artefacts | [G] p. 6 § 5.3, p. 10 | 10 runs (exp. 4 : R1-R4), 26 params, 32 métriques, artefacts + métriques du test final | `mlflow/mlflow.db`, `mlruns/` (locaux, ignorés par Git) | ✅ | Prévoir l'accès en soutenance (`mlflow ui` local) |
| Registre : meilleur modèle avec statut Production / Staging | [G] p. 6 § 5.3 | `smartmunicipality-roads` v1 (PyTorch R1), alias `candidate` uniquement | registre MLflow | 🟡 | Enregistrer le modèle ONNX servi ; alias/statut `staging` puis `production` |
| Export ONNX + inférence ONNX Runtime | [G] p. 6 § 5.3 | ONNX valide, ORT validé (scripts) ; pas encore utilisé par une API | `models/onnx/*.dvc`, `src/models/export_onnx.py` | 🟡 | Inférence ORT dans le backend |
| Dockerfiles multi-stage front et back | [G] p. 7 § 5.3 | Aucun | — | ❌ | Créer `backend/Dockerfile`, `frontend/Dockerfile` |
| `docker-compose up --build` en une commande | [G] p. 6 § 5, p. 7 § 5.3 | Aucun `docker-compose.yml` ; Docker installé | — | ❌ | Créer `docker-compose.yml` |
| CI : lint flake8 / black / eslint | [G] p. 7 § 5.3 | `ci-tests.yml` : black + flake8 + pytest ; jobs backend/frontend conditionnels ; **jamais exécuté** (pas de remote) ; black échoue sur 1 fichier local ; pas d'ESLint | `.github/workflows/ci-tests.yml` ; `black --check` : 1 fichier à reformater | 🟡 | Corriger le formatage, ajouter ESLint, pousser sur GitHub |
| CI : pytest sur fonctions d'inférence et endpoints API | [G] p. 7 § 5.3, p. 11 (erreur 5) | 35 tests CPU du pipeline ML ; aucun test d'API (pas d'API) | `tests/` | 🟡 | `backend/tests/test_api.py` |
| CI : build des conteneurs | [G] p. 7 § 5.3, p. 7 § 6 (`docker-build.yml`) | Absent | — | ❌ | `docker-build.yml` |
| Pas de données ni de poids dans Git | [G] p. 11 (erreur 2) | `/data`, `models/**` binaires, `mlruns/` ignorés ; aucun `.pt/.onnx/.db` suivi | `.gitignore`, `models/.gitignore`, `git ls-files` | ✅ | — |
| Monitoring / dérive | [G] p. 1 § 1 (vision) ; [MP] p. 3 (exemple) | Absent | — | ❓ | Non exigé en § 5 ; journal de latence côté API suffisant à confirmer avec l'encadrant |

### 3.3 Full-stack ([G] p. 6 § 5.1-5.2, p. 10 dim. 3 — 5 pts)

| Exigence | Source | État réel | Preuve | Statut | Action |
|---|---|---|---|---|---|
| Swagger sur `localhost:8000/docs` | [G] p. 6 § 5.1 | Pas d'application FastAPI | `backend/app/__init__.py` vide | ❌ | Créer `backend/app/main.py` |
| Schémas Pydantic stricts entrée/sortie | [G] p. 6 § 5.1 | — | — | ❌ | `backend/app/schemas.py` |
| `GET /health` (serveur, GPU, version modèle) | [G] p. 6 § 5.1 | — | — | ❌ | |
| `GET /model/metadata` (nom, architecture, métriques val, classes) | [G] p. 6 § 5.1 | Contenu disponible (métadonnées ONNX portables) | `models/onnx/R1_onnx_shapefix_metadata_portable.json` | ❌ | Exposer ce fichier |
| `POST /predict` (UploadFile → prétraitement → JSON) | [G] p. 6 § 5.1 | Recette de prétraitement définie et vérifiée (écart 4,8e-7) | `reports/onnx_r1/export_report.md` | ❌ | |
| `POST /predict/visualize` (masque de segmentation) | [G] p. 6 § 5.1 | Palette de couleurs définie | `configs/dataset.yaml` (`viz_colors`) | ❌ | |
| Erreurs 400 (non-image) et 503 (modèle absent) | [G] p. 6 § 5.1 | — | — | ❌ | + tests |
| Frontend React ou Angular | [G] p. 6 § 5.2 | Next.js (React, TypeScript) | `frontend/smartmunicipality-ai-redesign/package.json` | ✅ | — |
| Framework CSS (Tailwind, MUI, shadcn…) | [G] p. 6 § 5.2 | Tailwind 4 + shadcn | idem, `components.json` | ✅ | — |
| Ingestion : glisser-déposer | [G] p. 6 § 5.2 | `onDragOver` / `onDrop` / `input type=file` | `components/detection/detection-workspace.tsx` l. 193-215 | ✅ | — |
| Ingestion : galerie d'exemples en 1 clic | [G] p. 6 § 5.2 | Échantillons de démonstration (`samples`) | `detection-workspace.tsx`, `lib/demo/data.ts` | 🟡 | Remplacer par de vraies images de validation (licence à respecter) |
| Ingestion : webcam | [G] p. 6 § 5.2 | Aucune occurrence de `getUserMedia` / webcam | recherche dans `app/ components/ lib/ hooks/` | ❌ | Composant webcam |
| Scores en barres de progression animées | [G] p. 6 § 5.2 | Composant `ui/progress.tsx` présent ; usage dans l'analyse non confirmé | `components/ui/progress.tsx` | ❓ | Vérifier/brancher (pour la segmentation : part de pixels ou confiance moyenne par classe) |
| Rendu coloré par classe (boîtes ou masques) | [G] p. 6 § 5.2 | Superposition boîtes + polygones par classe | `components/detection/detection-overlay.tsx` | 🟡 | Adapter aux 3 classes et au masque sémantique |
| Latence affichée côté serveur | [G] p. 6 § 5.2 | `inference_ms` renvoyé par l'API affiché | `detection-workspace.tsx` l. 123, `lib/api/client.ts` | 🟡 | Dépend du backend |
| Latence mesurée côté client | [G] p. 6 § 5.2 | Aucune mesure (`performance.now` absent) | recherche | ❌ | Mesurer l'aller-retour |
| Frontend connecté à l'API | [G] p. 8 (jalon 4) | Client API prêt (`/health`, `/model/metadata`, `/predict`, `/predict/visualize`) mais contrat « détection » (bbox, polygone, champ `task`) | `lib/api/client.ts` | 🟡 | Définir le contrat segmentation commun backend/frontend |
| Pas d'interface « coquille vide » | [G] p. 11 (erreur 4) | Interface riche (tableau de bord, carte, historique) en mode démo | `app/dashboard/*` | 🟡 | Brancher sur résultats réels |

### 3.4 Documentation, rapport, organisation ([G] p. 7 § 6, p. 10 dim. 4-5)

| Exigence | Source | État réel | Preuve | Statut | Action |
|---|---|---|---|---|---|
| Arborescence standardisée | [G] p. 7 § 6 | Voir § 5 (écarts justifiés + manques backend/frontend/compose) | arborescence | 🟡 | Plan § 5 |
| `README.md` (installation en 1 clic) | [G] p. 7 § 6, p. 10 | Absent | — | ❌ | Créer |
| `rapport_technique.pdf` rédigé en LaTeX | [G] p. 7 § 6, p. 10 | Absent ; `report/` vide ; LaTeX non installé | — | ❌ | `report/main.tex` (ou Overleaf) |
| Code conforme PEP8 / ESLint | [G] p. 10 | flake8 OK ; black : 1 fichier ; pas d'ESLint côté frontend | commandes locales | 🟡 | Corriger |
| Dépôt Git structuré, branches, tests, CI | [G] p. 2 § 1 (objectif 5) | 5 commits, 1 auteur, 1 branche, **pas de remote** | `git log`, `git branch -a`, `git remote -v` | 🟡 | Remote GitHub, branches/PR |
| Dépôt GitHub (jalon 1) | [G] p. 8 § 7 | Pas de remote pour ce dépôt | `git remote -v` vide | ❌ | Choisir le dépôt de référence |
| Mi-parcours : rapport 3-5 p., pitch 4-5 diapos, commit/tag « jalon évaluation mi-parcours », README | [MP] p. 1, p. 6-7 | Aucun tag ni commit correspondant dans ce dépôt | `git tag -l` | ❓ | Vérifier si déjà rendu (autre dépôt ?) |
| Soutenance sans slides : démo `docker-compose up`, upload, webcam ; MLflow, DVC, Actions ; revue de code | [G] p. 11 § 9 | Prérequis manquants (compose, webcam, Actions) | — | ❌ (futur) | Préparer après intégration |
| Erreur critique 1 « Notebook-only » | [G] p. 11 | Code en scripts `src/` (✅) mais API et interface pas encore intégrées | `src/`, `backend/` | 🟡 | Priorité backend |

---

## 4. Vrais éléments manquants (exigés par [G])

1. **Backend FastAPI** complet : 4 endpoints, Pydantic strict, Swagger, 400/503, inférence ONNX Runtime.
2. **Tests Pytest de l'API et de l'inférence**, intégrés à la CI.
3. **Webcam** dans le frontend ; **latence client** ; barres de progression à confirmer ; branchement
   réel sur l'API (contrat segmentation).
4. **Dockerfiles multi-stage** (front, back) et **`docker-compose.yml`** lançable en une commande.
5. **CI GitHub** effectivement exécutée : remote, ESLint, `docker-build.yml` (build des conteneurs).
6. **Registre MLflow** avec statut Staging / Production pour le modèle servi.
7. **README.md** et **rapport technique LaTeX** (`rapport_technique.pdf`).
8. **Commit du travail existant** (scripts, configs, rapports) pour la traçabilité.

Déjà réalisés (à ne pas refaire) : données + DVC, audit et fuite, entraînements R1-R4, sélection,
test final, MLflow tracking, ONNX + parité + benchmark, INT8, DVC des modèles, interface frontend
(base), 35 tests pipeline.

Non exigés par [G] (engagements du [CDC] v1.0, à reformuler) : module déchets, PostGIS, carte,
priorisation, Mask R-CNN/YOLO, `dvc.yaml`, monitoring de dérive (à confirmer).

---

## 5. Architecture cible

```
smartmunicipality-ai/                    (dépôt de référence, remote GitHub)
├── .github/workflows/
│   ├── ci-tests.yml                     existant → étendu (backend, eslint)
│   └── docker-build.yml                 NOUVEAU
├── data/  data.dvc  .dvcignore          INCHANGÉS (structure d'origine, écart documenté)
├── configs/                             inchangé
├── src/{data,models,utils}/             inchangé (+ scripts ONNX/quantif/test final commités)
├── models/
│   ├── checkpoints.dvc  onnx/*.dvc      FAIT
│   └── production/                      NOUVEAU : ONNX servi + métadonnées (DVC)
├── backend/                             NOUVEAU (structure [G] p. 7)
│   ├── Dockerfile  requirements.txt
│   ├── app/{main.py, schemas.py, inference.py}
│   └── tests/test_api.py
├── frontend/                            React (Next.js) à plat : Dockerfile, package.json, app/, components/, lib/api/
├── docker-compose.yml  .env.example     NOUVEAUX
├── reports/                             inchangé
├── notebooks/  tests/                   inchangés
├── report/main.tex → rapport_technique.pdf
├── docs/                                optionnel (guide interne, avenant au CDC)
└── README.md                            NOUVEAU
```

### Déplacements envisagés (aucun exécuté)

| Chemin actuel | Chemin cible | Justification | Risques |
|---|---|---|---|
| `frontend/smartmunicipality-ai-redesign/*` (sources) | `frontend/` | [G] p. 7 § 6 : `frontend/Dockerfile`, `frontend/package.json` à la racine de `frontend/` | Dépôt Git imbriqué (historique perdu si copie à plat ; sinon sous-module) ; ne pas copier `node_modules`, `.next-dev`, `.env.local` ; frontend géré par un autre membre/dépôt → **accord requis** |
| `GUIDE_IMPLEMENTATION_VS_CODE.md` | `docs/` | Racine plus lisible | Faible (liens internes éventuels) — optionnel |
| `data/training|validation|testing` | `data/raw/...` | Correspondrait à l'arbre [G] p. 7 | **Déconseillé** : change le hash DVC, casse le manifest, les tags, `dvc_data_md5` des runs MLflow et la traçabilité du test final. Garder et documenter l'écart |
| `src/models/test.py` | (renommage) | Nom ambigu | **Déconseillé** : référencé par SHA dans MLflow et les rapports ; documenter |
| `models/onnx/<modèle servi>` | `models/production/` (copie DVC) | Séparer « servi » et « audit » | Faible ; dupliquer via DVC, pas de déplacement |

Aucun autre déplacement n'est nécessaire : les manques sont des **ajouts**.

---

## 6. Plan de travail priorisé

| # | Étape | Fichiers | Dépend de | Vérification |
|---|---|---|---|---|
| 1 | Décisions (dépôt de référence, frontend, modèle servi, CDC, mi-parcours) | — | — | Accord écrit |
| 2 | Formatage (black) puis commits thématiques du travail existant ; exclusion des figures contenant des images du dataset | `src/models/*.py`, `tests/`, `configs/`, `reports/` | 1 | pytest, flake8, black verts |
| 3 | Remote GitHub + push + CI exécutée | `.git` | 1, 2 | Actions vertes |
| 4 | Contrat API segmentation (JSON : classes, couleurs, masque encodé ou polygones, `inference_ms`, version) | `backend/app/schemas.py` | 1 | revue backend/frontend |
| 5 | Backend FastAPI + ORT + tests + Dockerfile | `backend/` | 4 | pytest API, `/docs`, 400/503 |
| 6 | Registre MLflow : ONNX servi en Staging puis Production ; `models/production` (DVC) | `mlflow/`, `models/` | 5 | alias visibles dans l'UI |
| 7 | Frontend : intégration à plat, contrat, webcam, latence client, barres, ESLint, Dockerfile, mode hors ligne | `frontend/` | 1, 4, 5 | build + lint + démo |
| 8 | `docker-compose.yml`, `.env.example`, `docker-build.yml` | racine, `.github/` | 5, 7 | `docker compose up --build` sur clone propre |
| 9 | README, rapport LaTeX, tests T1-T8, répétition soutenance | `README.md`, `report/` | 5-8 | relecture, démo chronométrée |

---

## 7. Risques et décisions nécessitant votre accord

1. **Dépôt de référence** : ce dépôt, celui de `Desktop\projet mlops\SmartMunicipality-AI` (autre membre,
   historique GitHub) ou fusion ? Impact : historique de collaboration évalué ([MP] p. 6).
2. **Frontend** : intégrer `smartmunicipality-ai-redesign` (copie à plat ou sous-module) ; garder
   Supabase/Vercel ou mode hors ligne pour la démo `docker compose`.
3. **Contrat API** : format de sortie segmentation (masque PNG/RLE vs polygones par composante).
4. **Modèle servi** : ONNX FP32 (référence) ou INT8.
5. **Remote DVC `models`** : le déclarer dans `.dvc/config` (versionné) ou documenter la configuration locale.
6. **Cahier des charges** : publier une v2 alignée sur la réalisation, ou justifier les écarts dans le rapport.
7. **Mi-parcours** : vérifier si les livrables [MP] ont déjà été rendus.
8. **Figures contenant des images du dataset** : exclusion de Git.
9. **Monitoring / dérive** : à faire ou non (non exigé en [G] § 5).
