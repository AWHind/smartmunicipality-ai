# Plan des travaux restants — SmartMunicipality-AI

- **Date** : 2026-11-24 · **HEAD** : `df25074` (`main`) · **Phase** : lecture seule (seul ce fichier a été créé)
- **Base** : `global_structure_audit.md`, `organization_plan.md`, `conformity_audit.md` ; vérifications
  ciblées ci-dessous (registre MLflow lu en SQLite `mode=ro&immutable=1`, fichiers du backend et du
  frontend, paquets du venv). Aucun entraînement, aucune évaluation, aucun accès au test, H:/G: non touchés.

---

## 1. État réel vérifié

### 1.1 MLflow Model Registry

| Élément | Valeur vérifiée | Source |
|---|---|---|
| Modèle enregistré | `smartmunicipality-roads` (avec description) | table `registered_models` |
| Versions | **une seule** : v1, `current_stage = None`, `status = READY`, run `69a484f5` (R1) | table `model_versions` |
| Source de v1 | `mlruns/4/69a484f5…/artifacts/registry/pytorch_model` (**PyTorch pickle**, pas ONNX) | idem |
| Alias | **`candidate` → v1** uniquement ; **aucun `staging` ni `production`** | table `registered_model_aliases` |
| Tags de version | `source_run_id`, `checkpoint_sha256`, `val_miou_fg`, `git_commit`, `data_dvc_md5`, `selected_by`, `final_test_miou_fg`, `stage=Candidate`, `stage_note` | table `model_version_tags` |
| Logged models (MLflow 3) | 0 | table `logged_models` |
| Code existant | `src/models/evaluate.py` : `register()` et `promote()` | lignes 203-243 |

⚠️ `evaluate.register()` ouvre `mlflow.start_run(run_id=…)` sur le run R1 : cela **repasse le run en
RUNNING puis FINISHED et modifie sa date de fin**, et suppose un rapport `reports/eval/…` qui n'existe pas.
→ **ne pas réutiliser tel quel** ; enregistrer la version ONNX via `MlflowClient` (comme à l'étape 2 MLflow).

### 1.2 Intégration ONNX dans une API

| Élément déjà présent | Preuve |
|---|---|
| Modèle de référence FP32 (sortie déclarée `['batch',3,512,512]`) | `models/onnx/R1_unet_resnet34_shapefix.onnx` (SHA `125c50ee…`, DVC) |
| Variante INT8 | `models/onnx/R1_unet_resnet34_int8.onnx` (SHA `a743fe62…`, DVC) |
| Contrat E/S + prétraitement + classes/couleurs, sans chemin machine | `models/onnx/R1_onnx_shapefix_metadata_portable.json` (Git) |
| Recette de prétraitement numpy/OpenCV **vérifiée** (écart 4,8e-7 vs `SegDataset`) | `src/models/export_onnx.py::reference_preprocess`, `reports/onnx_r1/export_report.md` |
| Options ORT mesurées (10 threads, séquentiel, `ORT_ENABLE_ALL`) | `src/models/benchmark.py::main`, `reports/onnx_r1_benchmark_ac/` |
| Latence ORT FP32 ≈ 295 ms, INT8 ≈ 274 ms (CPU, conditions variables) | `reports/onnx_r1_benchmark_ac/`, `reports/quantization_r1/benchmark.json` |
| Paquets backend installés dans le venv | fastapi 0.165.0, uvicorn 0.54.0, pydantic 2.14.4, python-multipart 0.0.34, onnxruntime 1.32.0, opencv-python-headless 5.1.0.95, pillow 13.0.0, numpy 2.5.4 |
| **Manquant** | `httpx` (**ABSENT**) — requis par `fastapi.testclient.TestClient` |

**Aucun code d'API n'existe** : rien dans le projet ne charge le modèle ONNX pour servir des requêtes.

### 1.3 Backend

| Élément | État |
|---|---|
| `backend/app/__init__.py` | présent, **vide** |
| `backend/tests/` | dossier **vide** |
| `main.py`, `schemas.py`, `inference.py`, `requirements*.txt`, `Dockerfile` | **absents** |

### 1.4 Frontend (`frontend/smartmunicipality-ai-redesign/`, dépôt Git imbriqué)

| Élément | État vérifié | Preuve |
|---|---|---|
| Client API | `/health`, `/model/metadata`, `/predict`, `/predict/visualize` ; `FormData` avec `file` + `task` ; base `NEXT_PUBLIC_API_BASE_URL` ; timeouts 5 s / 60 s | `lib/api/client.ts` |
| Contrat attendu | `PredictResponse { detections: [{class_name, confidence, bbox:[x1,y1,x2,y2], mask?:[[x,y]…]}], image_width, image_height, inference_ms, model_version? }` ; `PredictVisualizeResponse` = idem + `annotated_image` (base64) ; `HealthResponse { status, version?, uptime_seconds? }` ; `ModelMetadata { name, version, framework?, task?, classes[], input_size?, metrics?, trained_at? }` | `lib/api/types.ts` |
| `task` | `'road' | 'waste'` — pages `dashboard/road-damage` (road) et `dashboard/waste` (waste) | `app/dashboard/*/page.tsx` |
| Upload | glisser-déposer + sélecteur ; JPEG/PNG/WebP | `components/detection/detection-workspace.tsx` l. 25, 193-215 |
| Affichage | boîtes + polygones normalisés, filtre, sévérité dérivée de la confiance, nombre de détections, `inference_ms` | `detection-workspace.tsx`, `detection-overlay.tsx`, `client.ts::normalizePrediction` |
| Galerie | échantillons de démonstration (`ROAD_SAMPLES`, `WASTE_SAMPLES`) | `lib/demo/data.ts` |
| Webcam | **absente** | aucune occurrence `getUserMedia` |
| Latence client | **non mesurée** | aucune occurrence `performance.now` |
| ESLint / tests / Dockerfile | **absents** | pas de config ni de script `lint` |
| Réseau | Supabase (auth), `@vercel/analytics`, mode démo `NEXT_PUBLIC_DEMO_MODE` | `lib/supabase/`, `lib/demo-mode.ts` |

### 1.5 Docker, tests d'intégration, CI/CD

| Élément | Exigé ([G] = guide du professeur) | État |
|---|---|---|
| Dockerfile backend multi-stage | [G] p. 7 § 5.3 | absent |
| Dockerfile frontend multi-stage | [G] p. 7 § 5.3 | absent |
| `docker-compose.yml` (`up --build`) | [G] p. 6-7 | absent (Docker installé ; démon arrêté lors d'un audit précédent) |
| Tests pytest inférence + endpoints | [G] p. 7, p. 11 (erreur 5) | absents (35 tests pipeline ML seulement) |
| CI lint (flake8, black, eslint) | [G] p. 7 | `ci-tests.yml` : black + flake8 + pytest ; jobs backend/frontend conditionnés à `backend/requirements.txt` et `frontend/package-lock.json` ; pas d'ESLint |
| CI build des conteneurs | [G] p. 7 (`docker-build.yml`) | absent |
| CI exécutée | [G] p. 8 (jalon 4) | jamais (aucun remote) |
| Black local | — | 1 fichier à reformater (`tests/test_final_test.py`) |

---

## 2. Éléments manquants (exigés)

1. Moteur d'inférence ONNX côté backend (prétraitement identique, post-traitement du masque).
2. API FastAPI : `GET /health`, `GET /model/metadata`, `POST /predict`, `POST /predict/visualize`, Pydantic strict, Swagger, 400/503.
3. Tests pytest de l'inférence et des endpoints (+ `httpx`).
4. Version ONNX du modèle servi dans le Registry avec alias `staging` puis `production` ; `models/production/`.
5. Dockerfiles backend et frontend ; `docker-compose.yml`.
6. Frontend : branchement réel (contrat segmentation), webcam, latence client, ESLint, Dockerfile, démo hors ligne.
7. CI : remote GitHub, ESLint, tests API, `docker-build.yml`.

Hors de ce plan (étape d'organisation ultérieure, déjà planifiée) : README, `docs/`, notebooks pédagogiques,
rapport LaTeX, commits thématiques.

---

## 3. Dépendances entre les tâches

```mermaid
flowchart LR
  D0[Décisions<br/>contrat, modèle servi,<br/>EXIF, httpx] --> T1
  T1[T1 Moteur d'inférence<br/>backend/app/inference.py] --> T2[T2 API FastAPI<br/>main.py · schemas.py]
  T2 --> T3[T3 Registry + models/production]
  T2 --> T4[T4 Dockerfile backend]
  T2 --> T5[T5 Frontend branché]
  T4 --> T6[T6 docker-compose]
  T5 --> T6
  T3 --> T6
  T6 --> T7[T7 GitHub + CI complète]
  T7 --> T8[T8 Tests d'intégration<br/>et répétition démo]
```

- **T1 est la base de tout** : l'API (T2), le frontend (contrat), Docker et la CI (tests d'inférence) en dépendent.
- T3 (Registry) peut se faire en parallèle de T4/T5 une fois T2 fixé (le modèle servi et ses métadonnées sont définis en T1-T2).
- T7 dépend d'une décision Git (remote) indépendante du code ; elle peut être avancée si vous le souhaitez.

---

## 4. Plan de réalisation progressif

| Tâche | Fichiers (à créer sauf mention) | Contenu | Validation (testable) | Ne pas toucher |
|---|---|---|---|---|
| **T1 Moteur d'inférence** | `backend/app/config.py`, `backend/app/inference.py`, `backend/tests/test_inference.py`, `backend/requirements.txt`, `backend/requirements-dev.txt` | Chargement ONNX + métadonnées portables (vérif. SHA) ; prétraitement = recette vérifiée ; sortie logits → masque argmax → remise à la taille d'origine (plus proche voisin) ; statistiques par classe ; composantes connexes → `bbox` + polygone + confiance moyenne ; mesure `inference_ms` | voir § 5 | modèles, données, `src/`, MLflow |
| **T2 API FastAPI** | `backend/app/main.py`, `backend/app/schemas.py`, `backend/tests/test_api.py`, `backend/tests/conftest.py` | 4 endpoints ; Pydantic strict (`extra='forbid'`) ; 400 fichier non image ; 503 modèle absent ; `task='waste'` → réponse explicite (décision) ; CORS ; Swagger `/docs` | `pytest backend/tests` vert (TestClient) ; `/docs` répond ; 400/503 testés ; parité réponse vs moteur T1 | idem |
| **T3 Registry + production** | `models/production/model.onnx` + `metadata.json` (copie, DVC), script de promotion **nouveau** via `MlflowClient` (sans `start_run`) | Version ONNX v2 rattachée au run R1 ; alias `staging` → `production` ; tags SHA | alias visibles dans l'UI ; SHA `models/production` = SHA source ; run R1 inchangé (statut, end_time) | runs, métriques, v1 |
| **T4 Dockerfile backend** | `backend/Dockerfile`, `backend/.dockerignore` | Multi-stage `python:3.13-slim`, sans torch ; modèle monté en lecture seule | `docker build` OK ; conteneur `/health` = ok ; taille d'image raisonnable | — |
| **T5 Frontend** | intégration dans `frontend/` (décision), `lib/api/*` adapté, composant webcam, mesure de latence client, `eslint.config.mjs`, `Dockerfile` | Contrat T2 ; mode hors ligne (sans Supabase/Vercel pour la démo) | `npm run build` + `npm run lint` ; démo locale contre l'API | backend |
| **T6 Compose** | `docker-compose.yml`, `.env.example` | backend + frontend (+ `mlflow ui` optionnel) | `docker compose up --build` sur clone propre ; parcours upload → masque → latences | — |
| **T7 CI/CD** | `.github/workflows/ci-tests.yml` (étendu), `docker-build.yml` ; remote GitHub | black/flake8/pytest backend + ML, eslint, build images | Actions vertes | — |
| **T8 Intégration** | (tests manuels consignés) | cas : image valide, non-image (400), modèle absent (503), image en niveaux de gris, très grande/petite image, photo avec EXIF, image hors distribution ; **images de validation ou externes, jamais le test** | grille de recette remplie | test final |

---

## 5. Première tâche : T1 — moteur d'inférence ONNX du backend

**Pourquoi en premier** : c'est le cœur dont dépendent l'API, le frontend, Docker et les tests de la CI ;
elle se teste seule (sans réseau, sans frontend) ; elle réutilise directement ce qui est déjà validé
(modèle ONNX, métadonnées portables, recette de prétraitement, options ORT) ; elle ne touche à aucun
résultat existant.

| Rubrique | Détail |
|---|---|
| Objectif | Une classe `SegmentationEngine` (sans dépendance à torch) qui reçoit des octets d'image et renvoie : masque de classes à la taille d'origine, statistiques par classe, régions (`bbox`, polygone, confiance), `inference_ms`, version du modèle |
| Fichiers à créer | `backend/app/config.py` (chemins `MODEL_PATH`, `METADATA_PATH`, threads ORT par variables d'environnement) ; `backend/app/inference.py` ; `backend/tests/test_inference.py` ; `backend/requirements.txt` (onnxruntime, numpy, opencv-python-headless, pillow, fastapi, uvicorn, python-multipart, pydantic) ; `backend/requirements-dev.txt` (pytest, httpx, black, flake8) |
| Fichiers lus (non modifiés) | `models/onnx/R1_unet_resnet34_shapefix.onnx` (ou INT8 selon décision), `models/onnx/R1_onnx_shapefix_metadata_portable.json`, `src/models/export_onnx.py` (recette de référence, pour le test de parité uniquement) |
| Critères de validation | 1) prétraitement backend = `SegDataset('val')` à ≤ 1e-4 sur les 12 images de validation de la règle fixe (2 par source) ; 2) logits backend = session ORT directe (identiques) ; 3) masque renvoyé de taille (H, W) d'origine, valeurs ∈ {0,1,2} ; 4) tests synthétiques du post-traitement (composantes connexes, polygones dans l'image, statistiques sommant à 1) ; 5) SHA du modèle vérifié au chargement, erreur explicite si absent (préparera le 503) ; 6) `backend/app` n'importe pas torch ; 7) black + flake8 verts |
| Données utilisées par les tests | validation uniquement (comme pour la parité ONNX) + images synthétiques ; **jamais le split test** |
| Hors périmètre | endpoints HTTP (T2), Docker, frontend, Registry |

---

## 6. Risques et décisions nécessitant votre approbation

| # | Décision / risque | Options | Recommandation |
|---|---|---|---|
| 1 | **Contrat de réponse** | (a) format actuel du frontend (régions : `bbox` + polygone + confiance, dérivées des composantes connexes) ; (b) masque raster (PNG base64) ; (c) les deux + statistiques par classe | **(c)** : compatible avec le frontend existant, fidèle à la segmentation |
| 2 | **Modèle servi** | ONNX FP32 (référence, parité parfaite) ou INT8 (÷4 taille, −0,013 IoU nid-de-poule) | FP32 par défaut, INT8 sélectionnable par variable d'environnement |
| 3 | **Orientation EXIF à l'inférence** | (a) comme à l'entraînement (sans correction) ; (b) appliquer l'EXIF (masque aligné sur l'image affichée par le navigateur) | **(b)** pour l'API (photos de téléphone), documenté ; parité testée sur images sans EXIF |
| 4 | **`task='waste'`** (page déchets du frontend) | 503/422 explicite « module non disponible » ; masquer la page | Réponse explicite côté API ; décision d'interface à l'étape frontend |
| 5 | **Installer `httpx`** dans le venv (modification d'environnement) | oui / non | Oui (requis par TestClient), version figée dans `requirements-dev.txt` |
| 6 | **Promotion Registry** : ne pas réutiliser `evaluate.register()` (rouvre le run R1) | nouveau script via `MlflowClient` ; sauvegarde du store sur G: avant | Nouveau script + sauvegarde préalable (autorisation G:) |
| 7 | **Frontend** : intégration à plat dans `frontend/`, Supabase/Vercel, lockfile | — | à trancher avant T5 (pas avant T1) |
| 8 | **Travail non commité** pendant le développement | commit intermédiaire maintenant ou à l'étape d'organisation | au minimum, ne rien supprimer ; un commit intermédiaire réduirait le risque (votre choix) |

---

## 7. Résumé

La prochaine tâche est **T1 : le moteur d'inférence ONNX du backend** (`backend/app/inference.py` +
tests). Tout le reste — l'API, le frontend, Docker, la CI et le passage en production dans le Registry —
s'appuie dessus. Elle réutilise uniquement des éléments déjà validés (modèle ONNX, métadonnées, recette
de prétraitement), se teste sans réseau sur des images de validation, et ne modifie aucun résultat.
Avant de la commencer, il faut valider : le format de réponse, le modèle servi (FP32/INT8), la règle
EXIF et l'installation de `httpx`.
