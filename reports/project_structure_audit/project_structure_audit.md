# Audit de la structure du projet SmartMunicipality-AI

- Date : 2026-11-24 · dépôt racine du projet · HEAD `df25074`
- Nature : audit **en lecture seule**. Aucun fichier déplacé, supprimé ou modifié ; seul ce rapport
  a été créé. H: et G: non touchés ; aucun entraînement, aucune évaluation, aucun accès au test.

---

## 1. Documents de référence examinés

| Document | Emplacement | Statut pour le projet |
|---|---|---|
| **Guide du professeur** — *Projet de module Deep Learning Avancé 2026-2027* (H. Ghazouani, 11 p.) | `Downloads\Guide_Projet_Deep_Learning_Avance_MLops-11.pdf` | **Source de vérité** : exigences, arborescence imposée, jalons, barème, soutenance |
| **Cahier des charges** *SmartMunicipality AI* v1.0 (≈ 105 p.) | `Downloads\SmartMunicipality_AI_Cahier_des_charges.pdf` | Spécification de l'équipe ; **ne correspond plus à la réalisation** (voir § 3) |
| **Plan de groupe** *SmartMunicipality AI — Plan complet* (5 p.) | `Downloads\SmartMunicipality_AI_Guide_Complet_MLOps_3_Personnes-1.pdf` | Propositions d'implémentation (Pothole Mix + DroneWaste, U-Net / DeepLabV3+) — **cohérent avec la réalisation** |
| **Guide d'évaluation de mi-parcours** (7 p.) | `Downloads\SmartMunicipality-AI\Guide_Evaluation_Mi_Parcours.pdf` | Rapport 3-5 p. + pitch 4-5 diapos + Git à jour (20 % de la note du projet) ; README racine exigé |
| Guide d'implémentation interne | `GUIDE_IMPLEMENTATION_VS_CODE.md` (racine, 288 Ko, suivi par Git) | Synthèse des exigences P01-P26 et du plan ; décisions M1-M14 |

### Exigences obligatoires du professeur (rappel)

- **Backend FastAPI** : Swagger sur `localhost:8000/docs` ; Pydantic strict ; `GET /health`,
  `GET /model/metadata`, `POST /predict` (UploadFile), `POST /predict/visualize` ; erreurs 400 / 503.
- **Frontend React ou Angular** : framework CSS (Tailwind, MUI, shadcn…) ; drag & drop, galerie
  1 clic, webcam ; barres de progression animées, couleurs par classe, latence client **et** serveur.
- **MLOps** : DVC (données brutes **et checkpoints**, `.dvc` commités) ; MLflow (params, métriques,
  meilleur modèle en **Staging / Production**) ; **ONNX + ONNX Runtime** ; Dockerfiles multi-stage
  front/back + `docker-compose up --build` ; GitHub Actions (flake8/black/eslint, pytest inférence +
  endpoints, build des conteneurs).
- **Arborescence standardisée** à respecter « scrupuleusement » (§ 6 du guide).
- **Livrables** : dépôt Git, modèle MLOps, API, frontend, `rapport_technique.pdf` (LaTeX), `README.md`.
- **Soutenance 100 % technique, sans slides** : démo live (`docker-compose up`, upload, webcam,
  latences), revue MLOps (MLflow, DVC, Actions), revue de code dans l'IDE, questions individuelles.
- **Barème** : DL 6 · MLOps 5 · Full-stack 5 · Rapport/doc 2 · Soutenance 2.
- **5 erreurs critiques** : notebook-only, données/poids dans Git, fuite de données, interface
  « coquille vide », absence de tests automatisés en CI.

---

## 2. Inventaire du projet (état vérifié)

```
projet deep/                         [Git main, HEAD df25074, 4 commits, AUCUN remote]
├── .github/workflows/ci-tests.yml   suivi ; jamais exécuté (pas de remote GitHub)
├── .vscode/                         suivi
├── .dvc/ (config, config.local)     remote storage = H: (données) ; remote models = G: (local)
├── data.dvc                         suivi — data/ (13 024 fichiers, 3,93 Go) versionné DVC
├── data/                            ignoré par Git ; training/ validation/ testing/ (structure d'origine
│                                    Pothole Mix conservée) + processed/ (manifest + masques indexés)
├── configs/                         dataset.yaml, r1..r4 (suivis) ; final_test.yaml (NON suivi)
├── src/
│   ├── data/      audit, prepare, leakage, dataset           (suivis)
│   ├── models/    architecture, train, metrics, evaluate,     (suivis)
│   │              compare, run_all
│   │              test.py, export_onnx.py,                    (NON suivis)
│   │              onnx_fix_output_shape.py, benchmark.py,
│   │              quantize_onnx.py, compare_quantized.py
│   └── utils/     config, visualize                          (suivis)
├── tests/                           7 fichiers suivis + test_final_test.py (NON suivi) ; 35 tests OK
├── notebooks/colab_train.ipynb      suivi
├── models/
│   ├── onnx/                        FP32 corrigé + INT8 (DVC, remote G:) ; ONNX d'origine et
│   │                                qpreproc (audit, ignorés) ; métadonnées (portable suivie)
│   ├── checkpoints/<run>/best.pt    4 checkpoints (DVC, remote G:)
│   ├── staging/  production/        vides (squelette)
├── reports/                         audits données (suivis) ; final_test/, onnx_r1*/,
│                                    quantization_r1/, dvc_audit/, final_test_ledger.csv (NON suivis) ;
│                                    figures/ (ignoré, images du dataset)
├── backend/app/__init__.py          SEUL fichier du backend (vide)
├── frontend/smartmunicipality-ai-redesign/   application Next.js (NON suivie, dépôt Git imbriqué)
├── report/  logs/                   vides
├── mlflow/  mlruns/                 store MLflow local (ignorés) — registre v1 « candidate »
├── GUIDE_IMPLEMENTATION_VS_CODE.md  suivi (288 Ko)
├── requirements.txt / requirements.lock.txt / pytest.ini / .flake8 / .gitignore / .dvcignore
└── (absents) README.md, docker-compose.yml, Dockerfiles, dvc.yaml, params.yaml,
              rapport_technique.pdf, .env.example, docker-build.yml
```

Éléments hors dépôt pertinents : checkpoints et `last.pt` d'origine sur `H:\Mon Drive\smartmunicipality-runs\`
(lecture seule) ; sauvegardes vérifiées sur `G:\Mon Drive\smartmunicipality-g\` ; **un second dossier
projet** `Desktop\projet mlops\SmartMunicipality-AI` (autre dépôt Git avec PR d'un autre membre :
« Add road segmentation pipeline… ») — non examiné en détail, relation avec ce dépôt à clarifier.

### Frontend `frontend/smartmunicipality-ai-redesign` (constat)

- **Next.js** (React + TypeScript), Tailwind 4, shadcn, Recharts, Leaflet, SWR ; 21 dépendances.
- Pages : accueil, login / sign-up / mot de passe (**Supabase**), `dashboard/` (analytics, anomalies,
  history, map, road-damage, waste, settings), route `api/demo/session`.
- Client API `lib/api/client.ts` : appelle `/health`, `/model/metadata`, `/predict`, `/predict/visualize`
  (champ `task`) via `NEXT_PUBLIC_API_BASE_URL` ; attend un format **détection** (`bbox`, `class_name`,
  `confidence`, polygone `mask`, `inference_ms`, `model_version`) ; mode démo avec données fictives.
- Dépôt Git imbriqué (`origin` = dépôt GitHub personnel `smartmunicipality-ai-redesign`, 5+ commits) ;
  `node_modules`, `.next-dev`, `.env.local` présents mais ignorés par son propre `.gitignore`.
- Pas de script `lint` (ESLint exigé par le guide), pas de Dockerfile, pas de tests.

---

## 3. Écart majeur : cahier des charges ≠ projet réalisé

| Point | Cahier des charges v1.0 | Réalisé (vérifié) |
|---|---|---|
| Données | HighRPD + UAV-PDD2023 (**drone**, boîtes) + DroneWaste (masques) | **Pothole Mix v2** (images **au sol**, masques sémantiques) |
| Tâche | **Détection** (module 1) + segmentation d'instances (module 2) | **Segmentation sémantique** 3 classes (fond, fissure, nid-de-poule) |
| Modèles | YOLOv8n / YOLO11s, YOLO-seg, Mask R-CNN | U-Net/R34 (R1, R3, R4), DeepLabV3+/R50 (R2) |
| Métriques | mAP@0.5:0.95 | mIoU / Dice / précision / rappel par pixel |
| Module déchets | Obligatoire | **Non réalisé** |
| Base / métier | PostgreSQL/PostGIS, anomalies, priorisation, interventions | Absent |
| Frontend | React + Vite, 6 espaces | Next.js (redesign) avec espaces voisins, auth Supabase |

Le **plan de groupe** et le **guide d'implémentation** prévoient bien Pothole Mix + segmentation
U-Net/DeepLabV3+ : la réalisation suit ces documents, pas le cahier des charges v1.0. Le cahier
indique lui-même que « les écarts éventuels seront listés et justifiés dans le rapport ». **Décision
requise** : mettre à jour le cahier (avenant) ou documenter l'écart dans le rapport final, et
confirmer auprès de l'encadrant l'axe (3 = détection & segmentation) et l'abandon ou non du module
déchets (question déjà listée dans le guide § 2.5).

---

## 4. Conformité à l'arborescence imposée (guide § 6)

| Élément imposé | État | Remarque |
|---|---|---|
| `.github/workflows/ci-tests.yml` | ✅ présent | jamais exécuté (pas de remote) ; frontend/backend non couverts |
| `.github/workflows/docker-build.yml` | ❌ absent | |
| `data/raw/`, `data/processed/` | ⚠️ écart assumé | structure d'origine `training/validation/testing` conservée (décision documentée dans le guide) ; `processed/` présent |
| `src/data/dataset.py` | ✅ | |
| `src/models/architecture.py, train.py, evaluate.py` | ✅ | + scripts additionnels |
| `src/utils/gradcam.py` | ⚠️ écart assumé | `visualize.py` (le guide autorise « ou visualisations ») |
| `backend/` (Dockerfile, requirements, app/main, schemas, inference, tests/test_api.py) | ❌ quasi vide | seul `app/__init__.py` |
| `frontend/` (Dockerfile, package.json, src/components, services/api.js, App.jsx) | ⚠️ partiel | app Next.js dans un **sous-dossier** imbriqué, structure Next (`app/`, `components/`, `lib/api/`), pas de Dockerfile |
| `docker-compose.yml` | ❌ absent | |
| `.dvcignore` & `data.dvc` | ✅ | + `models/*.dvc` |
| `dvc.yaml` (optionnel) | ❌ absent | optionnel pour le professeur |
| `README.md` | ❌ absent | exigé aussi à mi-parcours |
| `rapport_technique.pdf` | ❌ absent | `report/` vide ; LaTeX non installé |

---

## 5. Problèmes d'organisation constatés

1. **Beaucoup de travail non commité** : 6 scripts `src/models/`, 1 test, `configs/final_test.yaml`,
   6 dossiers de rapports, le registre du test final. Le commit `039eaa4` ne contient pas le code qui a
   produit les résultats finaux (traçabilité incomplète tant que ce n'est pas commité).
2. **Aucun remote GitHub** pour ce dépôt : pas de CI exécutée, pas de PR, pas de collaboration visible
   (le barème et le guide de mi-parcours évaluent l'historique de commits des différents membres).
3. **Deux dépôts parallèles** (ce dépôt et `projet mlops\SmartMunicipality-AI`) et un **troisième** pour
   le frontend (`smartmunicipality-ai-redesign`) : risque de dispersion ; un seul dépôt doit être livré.
4. **Frontend imbriqué** avec son propre `.git` : un `git add frontend` créerait un lien vers ce dépôt
   sans ses fichiers. Il faut choisir : intégrer les sources (sans `.git`, `node_modules`, `.env.local`),
   sous-module Git, ou garder un dépôt séparé.
5. **Contrat API incompatible** : le frontend attend des détections (boîtes + polygones, `task`), le
   modèle produit un masque sémantique 512×512. Le backend devra convertir le masque (composantes
   connexes → boîte + polygone + score moyen) ou le frontend devra afficher un masque raster.
6. **Dépendances externes du frontend** : Supabase (authentification en ligne) et `@vercel/analytics` —
   à neutraliser pour une démo hors ligne en `docker compose up` (mode démo existant).
7. **Noms ambigus** : `src/models/test.py` (évaluation finale) se confond avec les tests ; un renommage
   casserait les références (rapports, SHA, MLflow) — à documenter plutôt qu'à renommer.
8. **Figures sous licence** : `reports/final_test/figures/qualitative_fixed_rule.png` contient des images
   du dataset (non commercial) et n'est pas ignoré ; à exclure ou à valider avant commit.
9. **`models/staging` et `models/production`** vides : la promotion (alias MLflow + copie) n'est pas faite.
10. **Dossiers vides** `report/`, `logs/` ; `GUIDE_IMPLEMENTATION_VS_CODE.md` (288 Ko) à la racine :
    document interne, à déplacer vers `docs/` (décision).
11. **CI** : `ci-tests.yml` ne couvre ni black sur le nouveau code (à vérifier), ni ESLint, ni build Docker.

---

## 6. Architecture cible proposée

Principe : **ne pas déplacer ce qui est référencé** (données, `configs/`, `src/`, `reports/` cités par
les SHA, MLflow et DVC) ; **ajouter** les composants manquants aux emplacements imposés.

```
smartmunicipality-ai/
├── .github/workflows/
│   ├── ci-tests.yml            # existant, étendu : backend + frontend (lint, tests)
│   └── docker-build.yml        # NOUVEAU : build images + test de fumée /health
├── data/  data.dvc  .dvcignore # INCHANGÉS (structure d'origine, écart documenté)
├── configs/                    # inchangé (+ final_test.yaml commité)
├── src/                        # inchangé (+ scripts ONNX/quantif/test commités)
├── models/
│   ├── checkpoints.dvc  onnx/*.dvc        # FAIT (remote G:)
│   └── production/              # NOUVEAU : modèle servi (ONNX FP32 ou INT8 + metadata), via DVC
├── backend/                    # NOUVEAU (exigé)
│   ├── Dockerfile (multi-stage)  requirements.txt  requirements-dev.txt
│   ├── app/ main.py  schemas.py  inference.py  (config, postprocess masque → réponse)
│   └── tests/ test_api.py  test_inference.py  conftest.py
├── frontend/                   # app React (Next.js existante intégrée À PLAT, sans .git)
│   ├── Dockerfile (multi-stage)  package.json  (eslint)  src|app/ components/ lib/api/
├── docker-compose.yml          # NOUVEAU : backend + frontend (+ mlflow ui optionnel)
├── reports/                    # inchangé ; figures avec images du dataset exclues de Git
├── report/main.tex             # NOUVEAU : sources LaTeX → rapport_technique.pdf
├── docs/                       # NOUVEAU (optionnel) : guide interne, avenant au cahier des charges
├── notebooks/  tests/          # inchangés
├── README.md                   # NOUVEAU (installation en une commande, licences, limites)
├── .env.example                # NOUVEAU (sans secret)
└── rapport_technique.pdf       # NOUVEAU (livrable final)
```

---

## 7. Plan d'organisation proposé (ordre, sans exécution)

| # | Étape | Fichiers | Risque | Dépend de |
|---|---|---|---|---|
| 1 | Décisions : cahier des charges (avenant / écart), module déchets, dépôt unique, frontend retenu | — | aucun | encadrant / équipe |
| 2 | Commits thématiques du travail existant (évaluation finale ; ONNX ; quantification ; audits) après `black`/`flake8`/`pytest` ; exclusion des figures sous licence | `src/models/*.py`, `tests/`, `configs/`, `reports/*` | faible | 1 |
| 3 | Remote GitHub (dépôt unique) + push + CI verte | `.git` | moyen (publication) | 1, 2 |
| 4 | Backend FastAPI + tests + Dockerfile (ONNX Runtime, prétraitement identique, conversion masque → réponse) | `backend/` | moyen | 2 |
| 5 | Intégration du frontend (copie à plat ou sous-module), adaptation au contrat, ESLint, mode hors ligne, Dockerfile | `frontend/` | moyen | 1, 4 |
| 6 | `docker-compose.yml` + `docker-build.yml` + `.env.example` | racine, `.github/` | faible | 4, 5 |
| 7 | Promotion MLflow (Staging → Production) + `models/production` via DVC | `mlflow/`, `models/` | faible | 4 |
| 8 | README, rapport LaTeX, tests finaux T1-T8, répétition soutenance | `README.md`, `report/` | faible | 4-7 |

---

## 8. Points à décider avant toute réorganisation

1. **Cahier des charges** : avenant (Pothole Mix, segmentation sémantique, module routes seul) ou
   justification de l'écart dans le rapport ? Validation par l'encadrant ?
2. **Module déchets** : abandonné, reporté, ou à réaliser (impact fort sur le planning) ?
3. **Dépôt de référence** : ce dépôt, ou celui de `projet mlops\SmartMunicipality-AI` (autre membre) ?
4. **Frontend** : intégrer l'application Next.js existante (et comment : copie à plat / sous-module) ;
   conserver ou désactiver Supabase pour la démo ?
5. **Modèle servi** : ONNX FP32 (référence) ou INT8 (plus léger, −0,013 IoU nid-de-poule) ?
6. **Figures contenant des images du dataset** : exclues de Git ou conservées ?
