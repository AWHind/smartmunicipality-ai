# Backend SmartMunicipality-AI — FastAPI + ONNX Runtime

API de segmentation routière (R1 U-Net/ResNet-34, ONNX FP32 par défaut, sans PyTorch), avec une
persistance optionnelle des inspections (P1), protégée par l'authentification Supabase et isolée
par utilisateur (P2).

## Installation

Depuis la racine du dépôt (Python 3.13) :

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements-dev.txt   # Windows
# source .venv/bin/activate && pip install -r backend/requirements-dev.txt   # Linux/macOS
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc              # modèle (si absent)
```

## Lancement

Toujours depuis la **racine du dépôt** (le code calcule les chemins à partir de son emplacement).

**Sans persistance** (comportement identique à T2/T4 ; rien n'est écrit) :

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**Avec persistance** (SQLite pour le développement) — placer la base et le stockage **hors du
dépôt** (jamais dans `data/`, suivi par DVC) :

```powershell
# PowerShell
$env:DATABASE_URL = "sqlite:///C:/sm-data/smartmunicipality.db"
$env:STORAGE_DIR  = "C:/sm-data/storage"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```bash
# bash
DATABASE_URL="sqlite:////srv/sm-data/smartmunicipality.db" STORAGE_DIR=/srv/sm-data/storage \
  python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

PostgreSQL (prévu pour Docker Compose, P6) : `DATABASE_URL=postgresql+psycopg://user:motdepasse@hôte:5432/base`.

Swagger : http://127.0.0.1:8000/docs

## Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `MODEL_VARIANT` | `fp32` | `fp32` ou `int8` (voir `app/config.py`) |
| `MODEL_PATH`, `MODEL_SHA256`, `METADATA_PATH` | variante | Modèle explicite et empreinte attendue |
| `MIN_REGION_PIXELS`, `MAX_REGIONS_PER_CLASS`, `POLYGON_EPSILON` | 16, 100, 1.0 | Post-traitement des régions |
| `MAX_UPLOAD_MB` | 15 | Taille maximale d'un envoi |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Origines autorisées (GET, POST, PATCH, PUT) ; `*` refusé en production |
| `APP_ENV` | `development` | `development`, `test` ou `production`. Valeur inconnue : démarrage refusé. En `production`, l'API **refuse de démarrer** sauf si `AUTH_MODE=supabase`, `SUPABASE_URL` défini, `PUBLIC_PREDICT=false` et aucun `*` dans `CORS_ORIGINS` |
| `PUBLIC_PREDICT` | `true` hors production, `false` en production | `false` : `/predict` et `/predict/visualize` exigent un jeton (le frontend l'envoie toujours) |
| `DATABASE_URL` | — | URL SQLAlchemy. **Avec `STORAGE_DIR`, active la persistance** |
| `STORAGE_DIR` | — | Dossier des images et masques (créé au démarrage) |
| `DB_ECHO` | `0` | `1` : journalise le SQL **avec ses valeurs** (noms de fichiers, positions…) : développement uniquement |
| `METRICS_PORT` | — | Port interne des métriques Prometheus. Vide ou `0` : désactivé |
| `METRICS_HOST` | `127.0.0.1` | Adresse d'écoute des métriques |
| `AUTH_MODE` | `supabase` | `supabase` : jeton obligatoire sur `/inspections` ; `local` : aucun jeton, propriétaire fixe `local` (développement/démo, à ne pas exposer). Toute autre valeur = `supabase` |
| `SUPABASE_URL` | — | `https://<ref>.supabase.co` (même valeur que `NEXT_PUBLIC_SUPABASE_URL` du frontend). Obligatoire en mode `supabase` |
| `SUPABASE_JWT_AUDIENCE` | `authenticated` | Audience attendue (`aud`) |
| `SUPABASE_JWKS_URL` | `<SUPABASE_URL>/auth/v1/.well-known/jwks.json` | Clés publiques de vérification |
| `AUTH_LEEWAY_SECONDS` | `10` | Tolérance d'horloge sur `exp` |
| `JWKS_REFRESH_COOLDOWN_SECONDS` | `60` | Délai minimal entre deux rechargements du JWKS déclenchés par un `kid` inconnu (un jeton forgé ne provoque pas une requête sortante par appel) |

Aucune clé secrète Supabase n'est nécessaire : ni clé service-role, ni secret JWT.

Si `DATABASE_URL` ou `STORAGE_DIR` manque, les routes `/inspections` répondent
`503 PERSISTENCE_DISABLED`. Si la base est injoignable au démarrage, l'API démarre quand même et
répond `503 PERSISTENCE_UNAVAILABLE` (raison dans `detail`) ; l'inférence reste disponible.

## Authentification (P2)

Les routes `/inspections*` exigent `Authorization: Bearer <jeton d'accès Supabase>`
(le frontend l'envoie depuis la session de l'utilisateur connecté). Le projet Supabase signe ses
jetons en **ES256** (clé asymétrique publiée dans son JWKS) ; le backend vérifie :
signature (algorithmes asymétriques ES256/RS256 uniquement — `HS256` et `none` refusés),
`exp`/`iat`, `iss` = `<SUPABASE_URL>/auth/v1`, `aud` = `authenticated`, `sub` non vide,
`role` = `authenticated`, utilisateur non anonyme.

- Jeton absent, mal formé, expiré, de signature invalide ou non conforme → `401 UNAUTHORIZED`
  (`detail.reason` : `missing`, `malformed`, `expired`, `invalid` ; en-tête `WWW-Authenticate`).
- JWKS injoignable → `503 AUTH_UNAVAILABLE` ; `SUPABASE_URL` absent en mode supabase →
  `503 AUTH_NOT_CONFIGURED`.
- L'identité est uniquement le `sub` du jeton vérifié ; aucun identifiant envoyé autrement n'est lu.
  Aucun jeton n'est journalisé.
- `/health`, `/model/*`, `/predict*` restent publics (inférence sans état, rien n'est enregistré).

**Isolation** : chaque inspection appartient à son créateur (`created_by` = `sub`). Toutes les
requêtes SQL filtrent sur le propriétaire ; l'inspection d'un autre utilisateur — métadonnées,
régions, notes, statut, sévérité, image d'origine, masque — répond `404 INSPECTION_NOT_FOUND`,
exactement comme une inspection inexistante. La déduplication est faite par propriétaire : si B
envoie la même image que A, B obtient sa propre inspection (seul le fichier, identifié par son
contenu, est partagé dans le stockage ; le nom de fichier est enregistré par inspection).

## Position GPS, statistiques et tendances (P3)

- `POST /inspections` accepte `store_gps=true|false` (défaut **false**). Si `true` **et** que la photo
  contient un GPS EXIF valide, la position est enregistrée (table `inspection_locations`, source
  `exif`). Aucune position n'est jamais estimée. La réponse indique `gps_status` :
  `not_requested`, `stored`, `not_in_image`, `storage_unavailable` (base en version 2), `existing`
  (inspection déjà existante renvoyée telle quelle).
- `GET /inspections/stats` : inspections, images distinctes, régions par classe, statuts, sévérités
  **manuelles** (`unset` = non évaluée), latence d'inférence (moyenne, médiane, p95, min, max),
  positions enregistrées.
- `GET /inspections/trends?bucket=day|week|month&periods=1..366` : inspections et régions par période
  (UTC ; semaines ISO du lundi ; périodes vides = zéros réels).
- `GET /inspections/locations?limit=1..2000` : positions GPS réelles uniquement.
- `GET /inspections?has_location=true|false` : filtre sur la présence d'une position.

Toutes ces routes exigent l'authentification et ne portent que sur les inspections de l'appelant
(requêtes SQL agrégées, sans requête par ligne).

## Journaux et métriques (`app/monitoring.py`)

**Journaux** : une ligne JSON par événement sur la sortie standard, avec `timestamp` (UTC), `level`,
`event` et `request_id` (identifiant aléatoire propre à la requête).

| Événement | Contenu |
|---|---|
| `prediction` | version du modèle, dimensions, luminosité et contraste moyens, temps par étape, puis par classe : part de pixels, confiance moyenne, nombre de zones |
| `error` (statut ≥ 400) | méthode, **modèle** de route, statut, code d'erreur, durée, type de l'exception éventuelle |
| `metrics_server_started`, `metrics_server_failed`, `monitoring_failed` | état de la surveillance |

Jamais écrits : image, nom de fichier, position GPS, identité, adresse IP, jeton, URL réelle, message
d'exception. Pour cette raison, le journal d'accès d'Uvicorn (IP et URL, dont `?q=<nom de fichier>`) est
coupé, et ses traces d'erreur ne gardent que le type et les lignes de code. Exception : `DB_ECHO=1`.

**Métriques** : désactivées par défaut, servies sur un **port séparé** et jamais par l'API, dont le
frontend relaie toutes les routes. Ne pas publier ce port à l'extérieur : il n'a pas d'authentification.

```powershell
$env:METRICS_PORT = "9100"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# puis http://127.0.0.1:9100/metrics
```

| Métrique | Étiquettes |
|---|---|
| `sm_http_requests_total` | `method`, `route`, `status` |
| `sm_http_request_duration_seconds` (histogramme) | `method`, `route` |
| `sm_errors_total` | `code` |
| `sm_predictions_total` | `model_version` |
| `sm_prediction_duration_seconds` (histogramme) | `stage` : `decode`, `preprocess`, `inference`, `postprocess`, `total` |
| `sm_detected_regions_total`, `sm_images_with_class_total` | `class_name` (`crack`, `pothole`) |
| `sm_class_pixel_ratio`, `sm_region_confidence` (histogrammes) | `class_name` |
| `sm_model_loaded` | — |

Les compteurs repartent de zéro au redémarrage. Ils supposent un seul processus Uvicorn
(`--workers 1`, comme dans l'image Docker).

## Migration de base (P1 → P2 → P3 → v4)

Une base n'est **jamais modifiée automatiquement**. Schéma version 1 (P1) : `/inspections` répond
`503 PERSISTENCE_UNAVAILABLE` (« migration requise »). Schéma version 2 (P2) : **compatible**, tout
fonctionne sauf l'enregistrement des positions (`gps_status = storage_unavailable`, carte vide avec
explication). La migration 2 → 3 est **additive** (création de la table `inspection_locations`,
aucune table existante modifiée). Pour migrer :

```bash
python -m backend.app.migrate status   # lecture seule (code 2 si migration nécessaire)
python -m backend.app.migrate apply    # lit DATABASE_URL (ou --database-url)
```

**Arrêtez d'abord tout serveur qui utilise la base.** SQLite : copie de sauvegarde vérifiée par
SHA256 (`<base>.pre-migrate-v<version>-<horodatage>.bak`) puis reconstruction de la table `inspections` en une
transaction (comptages, clés étrangères et intégrité vérifiés avant validation ; annulation sinon).
PostgreSQL : faites un `pg_dump` avant. Effets : colonne `inspections.original_filename` (copiée
depuis `images`), unicité `(created_by, image_id, model_version_id, params_key)`, index
`ix_inspections_created_by`, table `schema_version`. Aucune ligne supprimée. Les inspections P1 restent
**sans propriétaire** : conservées, invisibles par l'API, jamais attribuées automatiquement.

### Migration 3 → 4 (équipes d'intervention) — appliquée le 14/12/2026 sur la pile de test (port 3100)

Une base en version 3 (ou 2) reste **entièrement utilisable sans écriture** : seules les routes
d'équipes répondent `503 TEAMS_UNAVAILABLE` et `/health` indique `features.teams = false`.
La migration 3 → 4 est **additive** : création des tables `teams` (`owner_id`, `name`, `active`,
unicité `(owner_id, name)`) et `inspection_assignments` (`inspection_id`, `team_id`, `assigned_by`,
`assigned_at`, `ended_at`, `note`) ; aucune table existante n'est modifiée, aucune ligne supprimée.
Prérequis : (1) autorisation explicite ; (2) arrêt de tout serveur utilisant la base ;
(3) `migrate status` pour vérifier la version ; (4) `migrate apply` (sauvegarde SHA256 automatique
`<base>.pre-migrate-v3-<horodatage>.bak` pour SQLite ; `pg_dump` préalable pour PostgreSQL) ;
(5) redémarrage de l'API. Aucune équipe ni aucun employé n'est créé : les équipes sont saisies par
chaque utilisateur (Paramètres du frontend).

## Routes

| Route | Description |
|---|---|
| `GET /health`, `GET /model/info`, `GET /model/metadata` | État et modèle (inchangés) |
| `POST /predict`, `POST /predict/visualize` | Inférence sans état (inchangées) |
| `POST /inspections` | Image + `task=road` : inférence **réelle** puis enregistrement. `201` (créée) ou `200` (`deduplicated: true`) |
| `GET /inspections` | Liste paginée : `page`, `page_size` (≤ 100), `status`, `severity`, `class_name`, `has_regions`, `created_from`, `created_to`, `q` (nom de fichier, recherche littérale : `%` et `_` ne sont pas des jokers), `team_id` (v4), `sort` (`-created_at`, `created_at`, `-region_count`, `region_count`) |
| `GET /inspections/{id}` | Détail : régions, statistiques par classe, modèle, paramètres, temps, historique |
| `GET /inspections/{id}/image` | Image d'origine (octets tels qu'envoyés) |
| `GET /inspections/{id}/mask` | Masque PNG (valeur = indice de classe ; en-tête `X-Mask-Classes`) |
| `GET /inspections/{id}/annotated` | Image annotée PNG rendue depuis l'image **et** le masque enregistrés (aucune nouvelle inférence ; palette du modèle chargé seulement si ses classes sont identiques ; sinon `503 ANNOTATION_UNAVAILABLE` ; incohérence image/masque : `500 ANNOTATION_MISMATCH`) |
| `GET /teams`, `POST /teams`, `PATCH /teams/{id}` | Équipes de l'appelant (schéma v4) : création, renommage, désactivation (`409 TEAM_EXISTS`) |
| `GET /inspections/{id}/assignments`, `PUT /inspections/{id}/assignment` | Historique et affectation (`team_id: null` retire) ; l'affectation courante est **close** (`ended_at`), jamais supprimée ; affecter passe le statut à `assigned` (sauf `resolved`) avec historique ; `409 TEAM_INACTIVE` |
| `PATCH /inspections/{id}` | Saisie **manuelle** : `status`, `severity` (`null` efface), `notes`, `comment` (historique) |

Statuts : `new`, `in_review`, `confirmed`, `false_positive`, `assigned`, `resolved`.
Sévérités : `low`, `medium`, `high`, `critical` — **uniquement manuelles** (`severity_source = "manual"`) ;
le modèle n'en produit pas. Une **sévérité suggérée** (`suggested_severity`, détail
`suggested_severity_detail` : niveau, `rule_version = r1-heuristic-1`, raisons, grandeurs) est
calculée à la volée à partir des sorties enregistrées du modèle (règle documentée dans
`app/severity.py`, seuils fixes non calibrés sur le terrain) ; elle n'est jamais enregistrée comme
sévérité validée. `GET /inspections/stats` expose aussi `suggested_severity_counts`.

Erreurs : corps `{code, message, detail}` — `TASK_NOT_SUPPORTED`, `INVALID_IMAGE` (400),
`UNAUTHORIZED` (401), `INSPECTION_NOT_FOUND` (404), `FILE_TOO_LARGE` (413),
`VALIDATION_ERROR` (422), `STORAGE_ERROR`, `ANNOTATION_MISMATCH` (500), `MODEL_NOT_LOADED`,
`PERSISTENCE_DISABLED`, `PERSISTENCE_UNAVAILABLE`, `AUTH_NOT_CONFIGURED`, `AUTH_UNAVAILABLE`,
`TEAMS_UNAVAILABLE`, `ANNOTATION_UNAVAILABLE` (503) ; `TEAM_NOT_FOUND` (404), `TEAM_EXISTS`,
`TEAM_INACTIVE` (409).

## Persistance : règles

- **Même résultat que `/predict`** : une inspection passe par le même chemin d'inférence.
- **Déduplication par SHA256** : une image déjà analysée par le même modèle (SHA256 ONNX) avec les
  mêmes paramètres de post-traitement renvoie l'inspection existante, sans aucune écriture. Avec un
  autre modèle ou d'autres paramètres, une nouvelle inspection est créée et le fichier image existant
  est réutilisé.
- **Stockage** : `STORAGE_DIR/images/<xx>/<sha256>.<ext>` et `STORAGE_DIR/masks/<xx>/<sha256>.png`.
  Écriture atomique ; un fichier existant n'est jamais écrasé (contenu revérifié ; corruption →
  `500 STORAGE_ERROR`, fichier laissé tel quel) ; lectures vérifiées par SHA256.
- **Tables** (schéma créé pour une base vide ; jamais modifiées ni supprimées au démarrage) :
  `images`, `model_versions`, `inspections`, `regions`, `class_stats`, `status_history`,
  `schema_version`.
- Les résultats du modèle (régions, statistiques) ne sont jamais modifiés après coup ; seuls statut,
  sévérité et notes changent, avec historique.

## Tests

```bash
python -X utf8 -m pytest backend/tests -v          # 254 tests (T1, T2, P1–P3, sécurité, GPS, sévérité, équipes, images annotées, surveillance)
python -m black --check backend && python -m flake8 backend
```

Les tests P1/P2 utilisent une base SQLite et un stockage temporaires ; les jetons des tests P2 sont
signés par une clé EC P-256 générée pour l'occasion (aucune donnée d'authentification réelle).
Les tests sur modèle réel n'utilisent que des images du split **validation** (ou une image synthétique
pour la latence) et sont ignorés si le modèle est absent. La latence a un plafond large (3 s en médiane
pour `/predict` sur CPU) : elle détecte une régression, ce n'est pas un benchmark.

## Limitations connues

- **Inférence** : `/predict*` est anonyme hors production (`PUBLIC_PREDICT=true`) ; ni quota ni
  limitation de débit.
- **Pas de révocation immédiate** : un jeton reste valable jusqu'à son `exp` (durée de vie
  Supabase, 1 h par défaut), même après déconnexion.
- **Pas de rôles** (administrateur) : chaque utilisateur ne voit que ses inspections et ses équipes ;
  les équipes ne sont pas des comptes (pas d'accès des membres).
- **Migrations** : explicites (1 → 2 → 3 → 4), sans Alembic.
- `AUTH_MODE=local` désactive l'authentification : à réserver à un usage local.
- **PostgreSQL** : pilote installé et URL acceptée, mais non testé contre un serveur réel
  (tests sur SQLite) ; à valider avec Docker Compose (P6).
- **GPS EXIF** : les **nouvelles** images sont stockées sans le bloc GPS (effacement sans perte,
  pixels et autres métadonnées identiques) ; la position n'est conservée que dans
  `inspection_locations`, sur demande (`store_gps`). Les fichiers **déjà stockés** ne sont pas
  modifiés (aucune réécriture rétroactive).
- **Pas de suppression** d'inspection ni de nettoyage du stockage dans cette phase.
- L'image Docker T4 n'inclut pas encore ces changements (non reconstruite) ; sans
  `DATABASE_URL`/`STORAGE_DIR`, son comportement reste celui de T4.
