# T4 — Dockerisation du backend FastAPI + ONNX Runtime

Date : 2026-11-25 · Image : `smartmunicipality-backend:t4` (ID `bc3510da68a1`) · Résultats bruts : `reports/project_structure_audit/T4_docker_validation.json`

## 1. Audit initial

| Point | Constat |
|---|---|
| Docker | Client 29.8.0 installé, **moteur arrêté** (`com.docker.service` arrêté en démarrage manuel ; WSL `docker-desktop` arrêtée). Rien à installer. Docker Desktop a été démarré **avec votre accord**, sans modifier aucun réglage. Moteur ensuite : 29.8.0, VM Linux avec 12 CPU et 7,6 Go. |
| Docker existant | Aucun Dockerfile ni `.dockerignore` dans le dépôt (frontend exclu de la recherche). |
| Backend | `backend/app/{config,inference,main,schemas}.py`, `backend/requirements.txt` (8 dépendances épinglées, sans PyTorch). Point d'entrée `backend.app.main:app` (imports relatifs, `backend/` sans `__init__.py` : package d'espace de noms). |
| Résolution des chemins (T1) | `config.py` : `REPO_ROOT = Path(__file__).resolve().parents[2]` ; modèle par défaut `REPO_ROOT/models/onnx/R1_unet_resnet34_shapefix.onnx`, métadonnées `REPO_ROOT/models/onnx/R1_onnx_shapefix_metadata_portable.json`, SHA256 vérifié au chargement. Si le code est placé dans `/app/backend/app/`, alors `REPO_ROOT=/app` : **aucune variable d'environnement n'est nécessaire et aucune modification de T1/T2**. |
| Modèle FP32 | Présent localement (DVC), 97 745 474 o, SHA256 `125c50ee…61de7`. |
| Contraintes Windows | Contexte de build sous Windows : les fichiers arrivent en mode 0755, corrigé par `--chmod=0644`. Python de l'environnement local : 3.13.13. |
| Alimentation | **Sur batterie** pendant toute la session (BatteryStatus 1, 42 % → 41 %). |

## 2. Configuration Docker créée

- `backend/Dockerfile` : construction en deux étapes.
  1. **`deps`** : `python:3.13-slim`, création d'un venv `/opt/venv`, puis `pip install --only-binary=:all: -r backend/requirements.txt`. Cette étape échoue si `torch` est trouvable.
  2. **`runtime`** : même image de base, copie du venv, du code `backend/app/`, du modèle FP32 et de ses métadonnées portables. Ensuite : utilisateur `app` (uid/gid 10001), `EXPOSE 8000`, `HEALTHCHECK`, et `CMD uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-server-header`.
- `backend/Dockerfile.dockerignore` : fichier d'exclusion propre à ce Dockerfile (BuildKit), en **liste blanche**. Tout est exclu, puis seuls `backend/requirements.txt`, `backend/app/**`, le modèle FP32 et ses métadonnées portables sont admis. Le contenu de l'image a été vérifié (§4) : seuls les fichiers admis y figurent.

Commandes, à lancer depuis la racine du dépôt :

```
docker build -f backend/Dockerfile -t smartmunicipality-backend:t4 .
docker run --rm -p 127.0.0.1:8000:8000 --read-only --tmpfs /tmp:rw,size=64m \
  --cap-drop ALL --security-opt no-new-privileges --memory 2g smartmunicipality-backend:t4
```

## 3. Choix techniques

| Choix | Raison |
|---|---|
| `python:3.13-slim` (Debian 13), digest `sha256:7249d5587b78…1fce50` | Même version mineure que l'environnement validé (3.13). Image officielle, petite. Le digest est consigné pour la traçabilité ; on peut l'épingler via `--build-arg PYTHON_IMAGE=python:3.13-slim@sha256:…`. |
| Contexte = racine du dépôt, Dockerfile dans `backend/` | Il faut à la fois `backend/` et `models/onnx/`, sans modifier les chemins de T1. |
| Modèle **intégré à l'image** | L'image est autonome et reproductible ; T1 vérifie le SHA256 au démarrage. Il est toujours possible de monter un autre fichier via `MODEL_PATH` + `MODEL_SHA256`, sans reconstruire. |
| FP32 seulement | Conforme à la consigne. L'INT8 n'est pas copié (liste blanche) ; `MODEL_VARIANT=fp32` est fixé explicitement. |
| Roues binaires uniquement, versions épinglées | Aucune compilation ni dépendance système (`apt`). Toutes les roues Linux existaient pour Python 3.13. |
| Construction en deux étapes | pip et les fichiers temporaires d'installation ne restent pas dans l'étape finale. |
| Non-root, code et modèle propriété de root | L'utilisateur d'exécution ne peut pas modifier le code ni le modèle (`touch /app/x` donne Permission denied). |
| `HEALTHCHECK` sur `model_loaded` | `/health` répond toujours 200, y compris en mode dégradé. Le container n'est déclaré `healthy` que si le modèle est réellement chargé. |
| 1 worker uvicorn | Un worker charge une session ONNX d'environ 340 Mo. La montée en charge (plusieurs workers ou réplicas) est un choix de déploiement ultérieur. |
| Exécution durcie | `--read-only` avec `--tmpfs /tmp` (fichiers temporaires multipart), `--cap-drop ALL`, `no-new-privileges`, `--memory 2g`, port publié sur `127.0.0.1` seulement. |

## 4. Image construite

- Construction sans erreur. Installation des dépendances environ 106 s, les reconstructions suivantes utilisent le cache.
- Taille : **268 Mo compressés**, 893 Mo sur disque. Le venv pèse 376 Mo (onnxruntime, opencv, numpy) et le modèle 98 Mo.
- Contenu de `/app` : **7 fichiers**. Ce sont `backend/app/{__init__,config,inference,main,schemas}.py`, `models/onnx/R1_unet_resnet34_shapefix.onnx` (SHA256 `125c50ee…` vérifié **dans l'image**) et `R1_onnx_shapefix_metadata_portable.json` (SHA `5d9b6d3d…`).
- Absents de l'image : données, checkpoints, notebooks, MLflow (`mlflow/`, `mlruns/`), INT8, `.env`, `.git`, tests et frontend.
- **PyTorch absent** (`find_spec('torch')` = None). Paquets installés : fastapi 0.165.0, onnxruntime 1.32.0, opencv-python-headless 5.1.0.95, numpy 2.5.4 (et leurs dépendances).
- Python 3.13.18 dans l'image contre 3.13.13 en local. C'est un écart de correctif sans effet observé (parité exacte, voir §7).

## 5. Démarrage du container

- **healthy en environ 6 s.** Logs : `Application startup complete`, `Uvicorn running on http://0.0.0.0:8000`.
- Un seul avertissement, bénin : `onnxruntime … Failed to persist telemetry device ID; using an in-memory identifier`. Il est dû au système de fichiers en lecture seule et ne bloque rien.
- Configuration constatée :
  - `user=app:app`, `ReadonlyRootfs=true`, `CapDrop=[ALL]`, `no-new-privileges`, `Privileged=false` ;
  - port unique `8000/tcp` publié sur `127.0.0.1` ;
  - **0 volume monté** ;
  - mémoire au repos après les tests : 463 Mo sur 2 Go.

## 6. Routes API (appels HTTP réels depuis l'hôte vers le container)

| Route ou cas | Résultat |
|---|---|
| `GET /health` | 200, `status=ok`, `model_loaded=true`, `CPUExecutionProvider`, `model_version=R1-fp32-125c50ee` |
| `GET /model/info` | 200, R1 unet+resnet34, fp32, classes `background/crack/pothole`, `val_miou_fg=0.5412`, SHA `125c50ee…`, opset 17 |
| `GET /model/metadata` | 200, **identique** à `/model/info` |
| `GET /docs`, `/openapi.json` | 200 ; 5 routes documentées |
| `POST /predict` (validation) | 200 (voir §7) |
| `POST /predict/visualize` (PNG) | 200 `image/png` 1300×1300 ; en-têtes `X-Inference-Ms`, `X-Total-Ms`, `X-Model-Version`, `X-Regions-Count=17`, `X-Image-Width/Height`, `Cache-Control: no-store` |
| `POST /predict/visualize?response_format=json` | 200, `annotated_image` décodable en 1300×1300 |
| `task=waste` (`/predict` et `/predict/visualize`) | **400 `TASK_NOT_SUPPORTED`** |
| Fichier non image / fichier vide | 400 `INVALID_IMAGE` |
| Tâche inconnue / fichier manquant / `response_format=gif` | 422 `VALIDATION_ERROR` |
| Fichier de 16 Mo (limite 15 Mo) | 413 `FILE_TOO_LARGE` |
| `GET /predict` / route inconnue | 405 / 404 |
| CORS (`Origin: http://localhost:3000`) | autorisé |
| Logs | 77 requêtes, **aucune erreur 500** |

Le cas 503 (modèle absent) n'a pas été provoqué dans Docker, parce que le modèle est intégré à l'image. Il est couvert par les tests T2 (`test_startup_with_missing_model_is_degraded_not_fatal`, `test_predict_503_when_model_not_loaded`).

## 7. Prédiction réelle sur Validation

**Règle des images** : 12 images, les 2 premières de chaque source du split **val** dans l'ordre du manifeste. Le split est vérifié par assertion. Le split test n'a pas été lu.

**Première image** : `data/validation/cnr-road-dataset/images/007.jpg` (1300×1300).
- 200 ;
- 17 zones (crack et pothole) ;
- part de pixels : fond 90,2 %, crack 0,21 %, pothole 9,6 % ;
- masque 1300×1300, valeurs {0, 1, 2}.
- Exemple de zone : crack, confiance 0,717, bbox [881,1 ; 223,4 ; 980,1 ; 256,4], contour de 15 points.

**Parité Docker (Linux) / moteur local (Windows)** sur les 12 images :
- masques identiques **12/12**, 0 pixel différent ;
- même nombre de zones **12/12** ;
- écart maximal entre boîtes **0,0**.

## 8. Latences et conditions de mesure

**Conditions** :
- PC **sur batterie** (42 % → 41 %), i7-1255U ;
- Docker Desktop (VM WSL2, 12 vCPU), container limité à 2 Go, 1 worker ;
- requêtes HTTP séquentielles depuis l'hôte (httpx), 2 requêtes de chauffe puis 3 passages sur les 12 images de validation, soit **36 mesures** ;
- images de 400×400 à 2560×1440.

| Mesure (ms) | médiane | moyenne | p95 | min | max |
|---|---|---|---|---|---|
| aller-retour client | 777,9 | 794,1 | 984,5 | 647,9 | 1161,7 |
| serveur total | 710,3 | 740,3 | 886,9 | 633,8 | 1077,3 |
| dont inférence ONNX | 616,0 | 630,2 | 757,2 | 571,5 | 806,3 |
| dont décodage | 40,5 | 62,3 | 183,0 | 5,1 | 237,0 |
| dont prétraitement | 9,5 | 10,0 | 16,2 | 5,4 | 18,5 |
| dont post-traitement | 37,3 | 37,8 | 58,3 | 17,1 | 80,8 |

**Ces chiffres ne sont pas un benchmark définitif.** Ils ont été mesurés sur batterie, avec le CPU probablement bridé, dans une VM. Le benchmark de référence sur secteur, hors Docker, donnait une inférence ORT médiane d'environ 295 ms (`reports/onnx_r1_benchmark_ac`). L'écart observé (×2 environ) ne peut pas être attribué à Docker seul. À remesurer sur secteur, dans Docker et hors Docker, dans les mêmes conditions.

## 9. Tests

| Test | Résultat |
|---|---|
| `docker build` | OK |
| Démarrage et healthcheck | healthy |
| Routes, erreurs, prédiction réelle (validation) | OK (§6, §7) |
| Parité Docker / local (12 images de validation) | identique |
| PyTorch absent de l'image | vérifié |
| Aucune dépendance à H: ou G: | 0 volume monté ; aucun chemin H:/G: dans les fichiers texte de `/app` ; variables d'environnement sans chemin hôte (`MODEL_VARIANT=fp32`, `MAX_UPLOAD_MB=15`) |
| `pytest backend/tests` en local après T4 | **45 passed** |

## 10. Fichiers créés ou modifiés

- **Créés :**
  - `backend/Dockerfile` ;
  - `backend/Dockerfile.dockerignore` ;
  - `reports/project_structure_audit/T4_docker_backend_report.md` ;
  - `reports/project_structure_audit/T4_docker_validation.json`.
- **Créés hors dépôt :**
  - l'image Docker `smartmunicipality-backend:t4` (le container de test a été arrêté et supprimé) ;
  - le script de vérification HTTP, dans le scratchpad de session (non versionné).
- **Modifiés :** aucun fichier existant.

## 11. Limitations

1. **Latences mesurées sur batterie**, donc indicatives (§8).
2. **Reproductibilité** : les dépendances directes sont épinglées, mais leurs dépendances transitives (starlette, protobuf, etc.) ne le sont pas, et il n'y a pas de hachages pip. Pour une construction strictement reproductible : un fichier de verrouillage avec `--require-hashes` et un digest d'image de base épinglé. C'est à traiter avec l'organisation et la CI.
3. **Modèle inclus dans l'image** : chaque changement de modèle impose une nouvelle image, ou un montage via `MODEL_PATH`/`MODEL_SHA256`. Le modèle doit être présent localement au moment du build (`dvc pull`).
4. **Télémétrie ONNX Runtime** : avertissement bénin en système de fichiers en lecture seule.
5. **Image non publiée** dans un registre, et pas de signature ni d'analyse de vulnérabilités. Hors périmètre de T4.
6. **CORS** : l'origine par défaut est `http://localhost:3000`, configurable par `CORS_ORIGINS`.
7. **Docker Desktop** reste démarré sur le poste. Il peut être arrêté depuis son interface.

## 12. Confirmation explicite

- **H:** : non lu ni écrit par le container, qui n'a aucun volume monté.
- **G:** : aucun accès.
- **Backups** : aucun backup touché.
- **MLflow** : base, artefacts et aliases non modifiés. `production` n'a pas été posé ; la décision est en attente.
- **T1 et T2** : aucun fichier modifié ; 45/45 tests réussis.
- **Final Test** : non relancé. **Le split test n'a été ni lu ni utilisé** ; seules des images `data/validation/` ont servi, et cela est vérifié par assertion.
- **Entraînement et évaluation** : aucun relancé.
- **Données, métriques, checkpoints** : aucun modifié.
- **Fichiers et git** : aucun fichier déplacé, renommé ou supprimé ; aucun commit ni push.
- **Hors périmètre** : aucun Docker Compose, frontend ou CI/CD commencé.
