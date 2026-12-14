# 03 — Explication technique

Douze domaines, avec pour chaque outil : ce que c'est, pourquoi, comment, où, avec quoi, la preuve et une question du jury.
Les détails ligne par ligne sont dans [07](07_guide_fichiers_soutenance.md).

```mermaid
flowchart TB
  DVC["DVC<br/>données, modèles, pipeline"] --> MLF["MLflow<br/>runs, registre"]
  DVC -->|"model.onnx"| IMG["Images Docker<br/>registre local"]
  GIT["Git"] --> CI["GitHub Actions<br/>CI active, CD désactivée"]
  IMG --> STG["Staging : Next.js + FastAPI"]
  STG -->|"port interne 9100"| PRO["Prometheus"] --> GRA["Grafana"]
  STG -->|"journal JSON"| PRE["Prefect : drift"] -->|"Pushgateway"| PRO
  PRE -.->|"demande, accord humain"| MLF
```

## A. Cadrage et données

| Point | Réponse |
|---|---|
| Définition | Pothole Mix v2 : photos de route et masques colorés (fissure, nid-de-poule) |
| Utilité | apprendre au modèle à reconnaître les défauts |
| Fonctionnement | audit des fichiers → masques convertis en classes 0, 1, 2 → manifeste qui liste chaque paire et son split |
| Où | `check` ([`src/data/audit.py`, l. 107–189](../../src/data/audit.py#L107-L189)), `main` ([`src/data/prepare.py`, l. 82–138](../../src/data/prepare.py#L82-L138)), [`configs/dataset.yaml`](../../configs/dataset.yaml) |
| Avec quoi | DVC pour le stockage, le notebook d'exploration pour l'analyse |
| Preuve | [`reports/data_audit.json`](../../reports/data_audit.json) ; notebook exécuté |
| Question du jury | « Vos résultats sont-ils trop optimistes ? » |
| Réponse | « Peut-être un peu : 99 images de validation sur 496 sont proches d'une image d'entraînement. Nous l'avons mesuré et publié, et le classement des modèles reste le même sans les images à risque du test. » |

## B. Modèle

| Point | Réponse |
|---|---|
| Définition | U-Net : réseau qui résume l'image puis la reconstruit pour classer chaque pixel. ResNet-34 : la partie qui résume, pré-entraînée sur ImageNet |
| Utilité | localiser les défauts, pas seulement dire qu'il y en a |
| Fonctionnement | perte WCE + Dice : la première donne plus de poids aux classes rares, la seconde mesure le recouvrement |
| Où | `build_model` ([`src/models/architecture.py`, l. 6–18](../../src/models/architecture.py#L6-L18)), `SegLoss` ([`src/models/train.py`, l. 59–76](../../src/models/train.py#L59-L76)), [`src/models/metrics.py`](../../src/models/metrics.py) |
| Avec quoi | `params.yaml` pour les réglages, MLflow pour les résultats |
| Preuve | [`reports/final_test/report.md`](../../reports/final_test/report.md) |
| Question du jury | « Pourquoi R1 alors que R2 est meilleur au test ? » |
| Réponse | « Le test sert à mesurer, pas à choisir. En validation R1 est devant (0,541 contre 0,519). Au test, l'écart de 0,007 n'est pas établi (p = 0,66), et R1 est plus léger. » |

**ONNX** : le checkpoint PyTorch est converti pour tourner sans PyTorch, sur processeur
([`src/models/export_onnx.py`](../../src/models/export_onnx.py), `main` ([`src/pipeline/export_stage.py`, l. 23–75](../../src/pipeline/export_stage.py#L23-L75))). Une version INT8, plus petite, existe ; elle perd
0,0033 de mIoU et n'est pas servie ([`reports/quantization_r1/quantization_report.md`](../../reports/quantization_r1/quantization_report.md)).

## C. DVC

| Point | Réponse |
|---|---|
| Définition | « Git pour les gros fichiers », plus un moteur d'étapes |
| Utilité | retrouver les données et le modèle exacts d'un commit |
| Fonctionnement | Git garde une empreinte ; le fichier est dans un dossier Google Drive privé. `dvc.yaml` décrit quatre étapes |
| Où | [`dvc.yaml`](../../dvc.yaml), [`dvc.lock`](../../dvc.lock), [`params.yaml`](../../params.yaml), [`data.dvc`](../../data.dvc), `models/**/*.dvc` |
| Avec quoi | Prefect lance DVC ; la CD (inactive) récupérerait le modèle avec |
| Preuve | récupération dans un clone : 4 342 fichiers identiques |
| Question du jury | « Pourquoi les étapes sont-elles gelées ? » |
| Réponse | « Pour qu'aucune commande ne réentraîne R1 par accident. Évaluation et export restent actifs. » |

## D. MLflow

| Point | Réponse |
|---|---|
| Définition | carnet de laboratoire des entraînements, plus un registre de modèles |
| Utilité | comparer R1 à R4 et savoir quel modèle est le bon |
| Fonctionnement | base SQLite locale ; chaque run garde réglages, métriques et fichiers ; des alias désignent une version |
| Où | `setup_mlflow` ([`src/utils/config.py`, l. 46–53](../../src/utils/config.py#L46-L53)), [`src/models/register_onnx_mlflow.py`](../../src/models/register_onnx_mlflow.py), [`src/models/promote.py`](../../src/models/promote.py) |
| Avec quoi | DVC, par l'empreinte des données ; l'API, par l'empreinte du modèle (comparée à la promotion, pas lue en service) |
| Preuve | 12 runs, alias `candidate`, `staging`, `production` sur R1 v1 |
| Question du jury | « L'API charge-t-elle le modèle depuis MLflow ? » |
| Réponse | « Non. Le modèle est dans l'image Docker et son empreinte est vérifiée. Ainsi, code et modèle reviennent en arrière ensemble. » |

## E. Backend

| Point | Réponse |
|---|---|
| Définition | FastAPI : outil Python pour créer une API, avec documentation automatique |
| Utilité | rendre le modèle utilisable par une application |
| Fonctionnement | vérification du jeton → lecture de l'image → inférence → zones → enregistrement |
| Où | `create_app` ([`backend/app/main.py`, l. 263–569](../../backend/app/main.py#L263-L569)), `SegmentationEngine` ([`backend/app/inference.py`, l. 205–372](../../backend/app/inference.py#L205-L372)), [`backend/app/auth.py`](../../backend/app/auth.py), [`backend/app/inspections.py`](../../backend/app/inspections.py) |
| Avec quoi | Supabase pour les jetons, SQLite pour les inspections, Prometheus pour les métriques |
| Preuve | 254 tests sur 254 en local ; 243 réussis et 10 ignorés en CI |
| Question du jury | « Que se passe-t-il si le modèle est absent ? » |
| Réponse | « L'API démarre, `/health` le signale et `/predict` répond 503. Le conteneur n'est pas déclaré sain, donc le déploiement est refusé. » |

## F. Frontend

| Point | Réponse |
|---|---|
| Définition | Next.js : application web basée sur React |
| Utilité | envoyer une photo et lire le résultat sans connaissance technique |
| Fonctionnement | le navigateur appelle `/api/backend/…`, que le serveur Next.js relaie vers l'API |
| Où | `proxy` ([`…/proxy.ts`, l. 10–33](../../frontend/smartmunicipality-ai-redesign/proxy.ts#L10-L33)), [`…/lib/api/client.ts`](../../frontend/smartmunicipality-ai-redesign/lib/api/client.ts), `DetectionWorkspace` ([`…/components/detection/detection-workspace.tsx`, l. 70–775](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx#L70-L775)) |
| Avec quoi | Supabase pour la session, l'API pour toutes les données |
| Preuve | 144 tests réussis et 5 ignorés en CI |
| Question du jury | « Et la page Waste ? » |
| Réponse | « Elle annonce que la fonction n'est pas disponible : aucun modèle de déchets n'a été entraîné. » |

## G. Docker et déploiement

| Point | Réponse |
|---|---|
| Définition | Docker emballe une application avec ses dépendances ; Compose en lance plusieurs ensemble |
| Utilité | même comportement partout |
| Fonctionnement | image étiquetée par le commit → registre local → `deploy.py` démarre, contrôle, revient en arrière si besoin |
| Où | [`backend/Dockerfile`](../../backend/Dockerfile), [`…/Dockerfile`](../../frontend/smartmunicipality-ai-redesign/Dockerfile), [`docker-compose.yml`](../../docker-compose.yml), [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml), [`deploy/deploy.py`](../../deploy/deploy.py) |
| Avec quoi | DVC fournit le modèle, la surveillance s'ajoute par un second fichier Compose |
| Preuve | staging en service ; retour automatique en 2 min 21, manuel en 16 s |
| Question du jury | « Est-ce en production ? » |
| Réponse | « Non. C'est un staging local. La production a été essayée dans une pile temporaire, puis supprimée. » |

## H. Prefect

| Point | Réponse |
|---|---|
| Définition | planificateur de fonctions Python, avec historique |
| Utilité | lancer contrôles et demandes sans y penser |
| Fonctionnement | quatre flows : ingestion (chaque jour, 2 h), drift (chaque jour, 5 h), pipeline (lundi, 3 h), réentraînement (le 1er, 4 h), en UTC |
| Où | `SCHEDULES` ([`src/flows/serve.py`, l. 16–21](../../src/flows/serve.py#L16-L21)) et le dossier `src/flows/` |
| Avec quoi | DVC, les journaux de l'API, Pushgateway |
| Preuve | [`docs/images/prefect_runs.png`](../../docs/images/prefect_runs.png) et [`tests/test_flows.py`](../../tests/test_flows.py) |
| Question du jury | « Tourne-t-il en permanence ? » |
| Réponse | « Non, il faut garder deux terminaux ouverts. Sur un vrai serveur, ce serait un service. » |

## I. CI, CD et CT

| Sigle | Définition | État réel |
|---|---|---|
| **CI** | tester à chaque push | **active** : [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml), 7 jobs verts |
| **CD** | construire et déployer seul | **écrite, jamais exécutée** : [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml), verrou `CD_ENABLED` |
| **CT** | réentraîner quand c'est utile | **partielle** : demande automatique, entraînement soumis à un accord, jamais exécuté |

Question du jury : « Pourquoi la CD est-elle désactivée ? » — « Les machines de GitHub n'accèdent pas à notre stockage de
modèles privé. Il faut un runner à nous et des réglages de compte. En attendant, le même script est lancé à la main. »

## J. Surveillance

| Point | Réponse |
|---|---|
| Définition | Prometheus collecte des nombres et évalue les alertes ; Grafana les dessine ; Pushgateway reçoit le résultat du drift |
| Utilité | voir une panne ou un changement de données |
| Fonctionnement | l'API expose ses compteurs sur un port interne ; lecture toutes les 15 secondes |
| Où | `Monitoring` ([`backend/app/monitoring.py`, l. 100–274](../../backend/app/monitoring.py#L100-L274)), [`monitoring/prometheus/prometheus.yml`](../../monitoring/prometheus/prometheus.yml), [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml), [`src/monitoring/drift.py`](../../src/monitoring/drift.py) |
| Avec quoi | Prefect pour le drift, Docker Compose pour le lancement |
| Preuve | 2 cibles `up` et 8 règles saines, relevées pendant l'audit |
| Question du jury | « Un drift veut-il dire que le modèle est mauvais ? » |
| Réponse | « Non, il dit que les photos ont changé. Pour mesurer la qualité, il faut étiqueter de nouvelles photos. » |

**Le test de drift en clair** : le test de Kolmogorov-Smirnov compare deux courbes de répartition. Une mesure dérive si
l'écart est à la fois significatif et d'au moins 0,2. Une mesure donne un avertissement ; la moitié du groupe, un drift.

## K. Tests et qualité

| Suite | Résultat en CI | Ignorés, et pourquoi | En local |
|---|---|---|---|
| ML et flows (`tests/`) | 123 réussis | 4 : PyJWT absent, checkpoint absent, 2 vrais entraînements exclus | **125 réussis, 2 ignorés** (rejoué pendant l'audit, 11 min 30) |
| API (`backend/tests/`) | 243 réussis | 10 : vrai modèle et vraies données absents | 254 réussis |
| Frontend | 144 réussis | 5 : vraies photos absentes et tests contre une API réelle | 145 réussis, 4 ignorés |
| Docker | 14 contrôles sur 14 | modèle factice | 14 sur 14 avec le vrai modèle |
| Alertes | `promtool`, 8 règles | — | — |

**Simulé** : Docker et HTTP dans [`tests/test_deploy.py`](../../tests/test_deploy.py), jetons signés dans [`backend/tests/test_auth.py`](../../backend/tests/test_auth.py), optimiseur
figé dans `FrozenOptimizer` ([`tests/conftest.py`, l. 58–66](../../tests/conftest.py#L58-L66)), moteur factice dans `FakeEngine` ([`backend/tests/test_api.py`, l. 41–89](../../backend/tests/test_api.py#L41-L89)).
**Réel** : staging, retours en arrière, prédictions de R1, une connexion Supabase, alertes déclenchées, CI GitHub.

Qualité : Black et Flake8 pour Python, ESLint et TypeScript pour le frontend, tous vérifiés par la CI.

## L. Sécurité

| Mesure | Où |
|---|---|
| Jeton signé, vérifié avec les clés publiques de Supabase | `SupabaseJWTVerifier.verify` ([`backend/app/auth.py`, l. 116–154](../../backend/app/auth.py#L116-L154)) |
| Refus de démarrer en production sans authentification | `validate_security` ([`backend/app/security.py`, l. 71–89](../../backend/app/security.py#L71-L89)) |
| Aucune identité ni photo dans les journaux | `Monitoring` ([`backend/app/monitoring.py`, l. 100–274](../../backend/app/monitoring.py#L100-L274)) |
| Métriques sur un port interne | `prometheus` ([`docker-compose.monitoring.yml`, l. 22–54](../../docker-compose.monitoring.yml#L22-L54)) |
| Conteneurs sans droits administrateur, en lecture seule | `backend` ([`docker-compose.yml`, l. 28–55](../../docker-compose.yml#L28-L55)) |
