# Bilan final — SmartMunicipality-AI

Audit de clôture du 14/12/2026, pour l'équipe qui présente le projet. Référence : « Cahier des Charges Projet MLOps »
(Sonia Gharsalli, 6 pages). Audit en lecture seule : aucun code, modèle, donnée, branche ou conteneur n'a été modifié.

## 1. Résultat

**35 exigences sur 47 sont validées et testées (74 %), 12 ne le sont pas entièrement.** Aucune n'est validée en
production, car aucun serveur de production n'existe.

| Statut | Nombre | Exigences |
|---|---|---|
| Validé et testé | 35 | E1.1, E1.2, E1.3, E1.4, E2.1, E2.2, E2.3, E2.4, E2.5, E3.1, E3.2, E3.3, E3.4, E4.1, E4.2, E4.4, E5.1, E5.2, E5.3, E5.4, E6.1, E6.2, E6.4, E7.1, E7.2, E8.1, E8.2, E8.3, E9.1, E9.3, E9.4, L1, L2, L3, L4 |
| Implémenté mais non testé | 2 | E4.3, E9.5 |
| Partiellement réalisé | 8 | E6.3, E7.4, E7.5, E9.2, L5, L6, C1, C2 |
| Configuré mais non validé | 1 | E7.3 |
| Non réalisé | 1 | E3.5 |
| Non applicable | 0 | — |
| **Total** | **47** | 39 des étapes 1 à 9, 6 livrables, 2 conseils |

### Par domaine

| Domaine | Total | Validées | Non entièrement validées |
|---|---|---|---|
| 1. Présentation générale et architecture | 8 | 5 | L5, L6, C2 |
| 2. Versioning du code et des données (Git, DVC) | 4 | 4 | — |
| 3. Expérimentations MLflow | 6 | 5 | E3.5 |
| 4. Model Registry | 1 | 1 | — |
| 5. Orchestration des pipelines | 7 | 5 | E4.3, C1 |
| 6. Continuous Integration (CI) | 3 | 3 | — |
| 7. CD et Continuous Training (CT) | 13 | 8 | E6.3, E7.3, E7.4, E7.5, E9.5 |
| 8. Monitoring système et monitoring du modèle | 5 | 4 | E9.2 |
| **Total** | **47** | **35** | **12** |

Chaque exigence est comptée une seule fois, dans un seul domaine. Les identifiants sont ceux de
[l'audit détaillé](../audit/02_audit_cahier_des_charges.md) : E = étape, L = livrable, C = conseil du cahier. Le cahier n'est pas
numéroté ; certaines de ses lignes ont été séparées quand leurs parties n'ont pas le même état.

**Règle.** « Validé et testé » signifie qu'un test ou une exécution enregistrée le prouve. Pour un document, la preuve
est sa présence et son usage réel.

### Ce qui a changé depuis l'audit précédent

| Exigence | Avant | Maintenant | Raison |
|---|---|---|---|
| E7.2, publication des images | Configuré mais non validé | **Validé et testé** | run réussi sur GitHub, images vérifiées sur GHCR |

E7.3 désigne le **déploiement automatique**, qui n'est pas validé. GHCR relève de E7.2 et de E8.2.

## 2. Toutes les exigences

### 1. Présentation générale et architecture

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E1.1 | Choisir le problème métier et définir les métriques de succès | **Validé et testé** | Problème défini ; mIoU calculé et testé. Aucun niveau minimal n'avait été fixé au départ. | [`README.md`](../../README.md), [`src/models/metrics.py`](../../src/models/metrics.py) | `test_known_confusion` ; validation 0,5412 et test 0,5323 ([`rapport`](../../reports/final_test/report.md)) |
| E1.2 | Collecter et inventorier les données | **Validé et testé** | 4 340 paires, 6 sources, règles de contrôle testées. Des images proches existent entre les jeux : risque mesuré, pas supprimé. | [`src/data/audit.py`](../../src/data/audit.py), [`src/data/leakage.py`](../../src/data/leakage.py) | [`reports/data_audit.json`](../../reports/data_audit.json), [`reports/leakage_summary.json`](../../reports/leakage_summary.json) |
| E1.3 | Configurer l'environnement de développement | **Validé et testé** | Dépendances figées, installées sur des machines neuves par la CI. Jamais essayé sur le poste d'un autre membre. | [`requirements.lock.txt`](../../requirements.lock.txt), [`backend/requirements.txt`](../../backend/requirements.txt) | CI du 14/12, 7 jobs sur 7 |
| L1 | README : installation, usage, architecture | **Validé et testé** | Contenu complet sur la branche finale. La branche `main` affiche encore la version de novembre. | [`README.md`](../../README.md) | document présent, commandes utilisées par la CI et le staging |
| L2 | Schéma d'architecture | **Validé et testé** | Schéma présent et conforme au code. Il montre aussi la production, qui n'existe pas. | [`docs/00_architecture.md`](../../docs/00_architecture.md) | document présent |
| L5 | Démonstration live de 10 minutes, de l'ingestion au monitoring | **Partiellement réalisé** | Commandes enchaînées sans erreur. L'oral n'a pas été répété et l'étape « entraînement » est montrée sans être lancée. | [`docs/09_demonstration.md`](../../docs/09_demonstration.md) | [`repetition_demo.txt`](../audit/preuves/repetition_demo.txt), 46 s |
| L6 | Slides : architecture, choix, résultats, MLflow, orchestrateur | **Partiellement réalisé** | 14 slides avec captures MLflow et Prefect. La slide 1 contient encore « [Nom 1], [Nom 2], [Nom 3] (à compléter) » ; les slides 10 et 14 datent d'avant GHCR. | [`docs/presentation/SmartMunicipality-AI.pptx`](../../docs/presentation/SmartMunicipality-AI.pptx) | texte des 14 slides relu pendant l'audit |
| C2 | Collaborer en équipe avec Git | **Partiellement réalisé** | Trois branches, mais un seul auteur pour les 29 commits et aucune fusion. Git ne prouve pas le travail à plusieurs. | [`README.md`](../../README.md) | `git shortlog -sn --all` |

### 2. Versioning du code et des données (Git, DVC)

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E1.4 | Créer un dépôt Git à structure standard | **Validé et testé** | Arborescence `src`, `tests`, `notebooks`, `configs` en place. Le travail final n'est pas fusionné dans `main`. | [`.gitignore`](../../.gitignore), [`README.md`](../../README.md) | 395 fichiers suivis ; recherche de clés sans résultat, seuls des modèles `.env.example` sont suivis |
| E2.3 | Versionner données et artefacts avec DVC | **Validé et testé** | Les fichiers présents correspondent à ce qui est versionné. | [`data.dvc`](../../data.dvc), [`models/checkpoints.dvc`](../../models/checkpoints.dvc), [`dvc.lock`](../../dvc.lock) | pendant l'audit : 13 024 fichiers de données présents sur 13 024 ; MD5 identiques pour R1–R4 et les deux ONNX suivis |
| E2.4 | Connecter un stockage distant DVC | **Validé et testé** | Envoi et récupération réellement effectués vers Google Drive, sur le même PC. | [`.dvc/config`](../../.dvc/config), [`docs/05_dvc_et_mlflow.md`](../../docs/05_dvc_et_mlflow.md) | 4 342 fichiers récupérés à l'identique dans un clone |
| E2.5 | Versionner les premiers notebooks | **Validé et testé** | Deux notebooks suivis par Git. Les sorties du notebook Colab n'ont pas été conservées. | [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb), [`notebooks/colab_train.ipynb`](../../notebooks/colab_train.ipynb) | commits `4272758`, `8ad267c`, `03ae31f` |

### 3. Expérimentations MLflow

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E2.1 | Réaliser l'analyse exploratoire (EDA) | **Validé et testé** | Notebook exécuté, avec une vérification croisée sur les 496 masques de validation. | [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) | sorties enregistrées dans le notebook |
| E2.2 | Préparer les variables de façon reproductible | **Validé et testé** | Même préparation à l'entraînement et dans l'API, comparée par un test. | [`src/data/prepare.py`](../../src/data/prepare.py), [`src/data/dataset.py`](../../src/data/dataset.py) | `test_parity_preprocessing_and_logits_on_validation` |
| E3.1 | Implémenter les premiers modèles | **Validé et testé** | Quatre configurations entraînées en novembre 2026, une seule graine chacune. | [`src/models/train.py`](../../src/models/train.py), [`configs`](../../configs) | [`reports/final_test/summary_global.csv`](../../reports/final_test/summary_global.csv) |
| E3.2 | Suivre et comparer les expériences avec MLflow | **Validé et testé** | Vrais runs dans la base : 11 terminés, 1 interrompu (R3, relancé ensuite). Base locale, non partagée. | [`src/utils/config.py`](../../src/utils/config.py) | base lue pendant l'audit : 6 expériences, 12 runs ; [`capture`](../../docs/images/mlflow_runs.png) |
| E3.4 | Définir des métriques d'évaluation | **Validé et testé** | IoU, Dice, précision, rappel et intervalles de confiance. | [`src/models/metrics.py`](../../src/models/metrics.py), [`src/models/test.py`](../../src/models/test.py) | [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json), [`reports/final_test/selection_by_validation.json`](../../reports/final_test/selection_by_validation.json) |
| E3.5 | Réaliser une validation croisée | **Non réalisé** | Choix volontaire et écrit : environ 20 entraînements nécessaires. Le bootstrap sur le test ne la remplace pas. | [`docs/03_experiences_R1_R4.md`](../../docs/03_experiences_R1_R4.md) | aucune : la fonctionnalité n'existe pas |

### 4. Model Registry

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E3.3 | Enregistrer, mettre en staging et promouvoir les modèles | **Validé et testé** | R1 ONNX porte les alias `candidate`, `staging` et `production`. L'alias est une étiquette : il ne déploie rien. | [`src/models/promote.py`](../../src/models/promote.py), [`src/models/register_onnx_mlflow.py`](../../src/models/register_onnx_mlflow.py) | alias lus dans la base pendant l'audit ; `test_promotion_then_rollback` ; [`capture`](../../docs/images/mlflow_registry.png) |

### 5. Orchestration des pipelines

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E4.1 | Créer un pipeline DVC : préparation, entraînement, évaluation | **Validé et testé** | Évaluation et export exécutés. Préparation et entraînement sont déclarés mais gelés : R1 a été entraîné sur Colab, puis importé. | [`dvc.yaml`](../../dvc.yaml), [`dvc.lock`](../../dvc.lock) | [`clone_repro.txt`](../audit/preuves/clone_repro.txt) : résultats identiques |
| E4.2 | Paramétrer avec params.yaml | **Validé et testé** | Réglages lus par le pipeline et comparés à R1 par un test. | [`params.yaml`](../../params.yaml) | `test_params_match_r1_config` |
| E4.3 | Écrire un Dockerfile d'entraînement | **Implémenté mais non testé** | L'image se construit en CI et en local. Aucun entraînement n'y a jamais tourné. | [`docker/train/Dockerfile`](../../docker/train/Dockerfile) | construction seulement |
| E6.1 | Orchestrer : planification et suivi des pipelines | **Validé et testé** | Quatre flows Prefect planifiés et exécutés en local. Le serveur Prefect était éteint pendant cet audit : ce n'est pas un service permanent. | [`src/flows/serve.py`](../../src/flows/serve.py) | [`déploiements`](../../docs/images/prefect_deployments.png), [`exécutions`](../../docs/images/prefect_runs.png) |
| E6.2 | Définir un flow d'ingestion | **Validé et testé** | Lots valides et invalides testés ; les données d'origine ne sont jamais modifiées. | [`src/flows/ingestion.py`](../../src/flows/ingestion.py) | `tests/test_flows.py` ; exécuté le 14/12 |
| E6.4 | Gérer les dépendances et les erreurs | **Validé et testé** | Nouvelles tentatives, arrêt propre et isolement d'un lot défaillant. Aucune notification envoyée. | [`src/flows/__init__.py`](../../src/flows/__init__.py) | `test_ingestion_retries_then_isolates_a_failing_batch` |
| C1 | Relancer tout le pipeline depuis zéro en une commande | **Partiellement réalisé** | Une commande refait l'évaluation et l'export. Elle ne refait pas l'entraînement et demande l'accès au stockage privé. | [`dvc.yaml`](../../dvc.yaml) | [`clone_repro.txt`](../audit/preuves/clone_repro.txt) |

### 6. Continuous Integration (CI)

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E4.4 | Écrire des tests unitaires ML (données, features, modèle) | **Validé et testé** | Tests présents et verts ; un garde-fou interdit tout entraînement pendant les tests. | [`tests`](../../tests) | 123 réussis et 4 ignorés en CI ; 125 et 2 en local |
| E5.3 | Écrire des tests d'intégration de l'API (endpoints, payload, latence) | **Validé et testé** | Les trois aspects sont couverts. La latence du vrai modèle n'est mesurée qu'en local. | [`backend/tests`](../../backend/tests) | [`tests_api.txt`](../audit/preuves/tests_api.txt) : 254 sur 254, médiane 535 ms |
| E7.1 | CI : style, tests unitaires et d'intégration à chaque push | **Validé et testé** | Workflow exécuté sur GitHub, avec un modèle factice. Le résultat de la CI sur le commit `21f7805` n'a pas été vérifié. | [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml) | [run 49250529853](https://github.com/AWHind/smartmunicipality-ai/actions/runs/49250529853), commit `1ad86c8`, 7 jobs sur 7 |

### 7. CD et Continuous Training (CT)

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E5.1 | Développer une API de prédiction | **Validé et testé** | FastAPI en service avec le vrai modèle ; refuse les demandes sans jeton. | [`backend/app/main.py`](../../backend/app/main.py), [`backend/app/inference.py`](../../backend/app/inference.py) | pendant l'audit : `/health` correct, modèle chargé, `/predict` 401 sans jeton |
| E5.2 | Écrire un Dockerfile d'inférence optimisé | **Validé et testé** | Image sans PyTorch, exécutée sans privilèges. | [`backend/Dockerfile`](../../backend/Dockerfile) | image publiée et démarrée, 14 contrôles sur 14 |
| E5.4 | Documenter l'API (Swagger / OpenAPI) | **Validé et testé** | Documentation produite par le code et contrôlée par un test. | [`docs/openapi.json`](../../docs/openapi.json) | `test_published_contract_is_up_to_date` |
| E6.3 | Créer un flow de réentraînement périodique | **Partiellement réalisé** | Planification et demande testées. Aucun réentraînement réel n'a été exécuté. | [`src/flows/retraining.py`](../../src/flows/retraining.py) | `test_blocked_without_explicit_approval` |
| E7.2 | CD : construire et publier les images Docker | **Validé et testé** | Exécuté sur GitHub depuis `cd/ghcr-production`. Le déclenchement depuis `main` n'a jamais tourné. | [`.github/workflows/cd.yml`](https://github.com/AWHind/smartmunicipality-ai/blob/cd/ghcr-production/.github/workflows/cd.yml) (branche CD) | [run 49279103882](https://github.com/AWHind/smartmunicipality-ai/actions/runs/49279103882) ; images vérifiées sur GHCR, voir partie 3 |
| E7.3 | CD : déployer automatiquement en staging, puis en production | **Configuré mais non validé** | Jobs écrits, jamais exécutés par GitHub : aucun runner ni serveur. Le script, lui, a été essayé à la main. | [`.github/workflows/cd.yml`](https://github.com/AWHind/smartmunicipality-ai/blob/cd/ghcr-production/.github/workflows/cd.yml) (branche CD), [`deploy/deploy.py`](../../deploy/deploy.py) | `tests/test_deploy.py` ; essais locaux seulement |
| E7.4 | CT : réentraîner sur nouvelles données ou dégradation | **Partiellement réalisé** | La demande part automatiquement. L'entraînement exige un accord humain et n'a jamais été lancé par ce chemin ; la « dégradation » est remplacée par le drift. | [`src/flows/drift.py`](../../src/flows/drift.py), [`src/flows/retraining.py`](../../src/flows/retraining.py) | `test_accepted_batch_triggers_a_request_not_a_training` |
| E7.5 | Mettre en place les environnements dev, staging et production | **Partiellement réalisé** | Dev et staging existent sur le PC. Aucune production en service : elle a seulement été essayée dans des piles locales temporaires. | [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml), [`deploy/production.env.example`](../../deploy/production.env.example) | 5 conteneurs `sm-staging-*` sains ; aucun conteneur de production |
| E8.1 | Déployer sur le cloud ou une infrastructure locale | **Validé et testé** | Le cahier accepte le local. Aucun serveur distant. | [`docker-compose.yml`](../../docker-compose.yml), [`deploy/deploy.py`](../../deploy/deploy.py) | staging en service, modèle chargé |
| E8.2 | Mettre en place un registry Docker | **Validé et testé** | Registre local pour le staging et GHCR privé pour la publication. | [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml) | trois paquets lus sur GHCR pendant l'audit |
| E8.3 | Définir une stratégie de rollback | **Validé et testé** | Retours automatique et manuel réellement joués en local. Les données, elles, ne reviennent pas en arrière. | [`deploy/deploy.py`](../../deploy/deploy.py), [`docs/06_deploiement.md`](../../docs/06_deploiement.md) | 2 min 21 en automatique, 16 s à la main |
| E9.5 | Définir une procédure de réentraînement et de mise à jour | **Implémenté mais non testé** | Procédure écrite et morceaux testés. Jamais suivie en entier pour un nouveau modèle. | [`docs/08_reentrainement.md`](../../docs/08_reentrainement.md) | promotion de R1 seulement |
| L3 | Guide de déploiement pas à pas | **Validé et testé** | Suivi pour déployer `03ae31f` puis `1ad86c8` en staging. Jamais suivi par une autre personne. | [`docs/06_deploiement.md`](../../docs/06_deploiement.md) | historique des deux déploiements du 14/12 |

### 8. Monitoring système et monitoring du modèle

| ID | Exigence | Statut | Justification | Fichiers | Preuve |
|---|---|---|---|---|---|
| E9.1 | Journaliser prédictions et erreurs de façon structurée | **Validé et testé** | Journaux JSON sans donnée personnelle. Ils sont perdus quand le conteneur est recréé. | [`backend/app/monitoring.py`](../../backend/app/monitoring.py) | `test_prediction_is_logged_as_json`, `test_no_personal_data_in_logs_or_metrics` |
| E9.2 | Suivre les métriques de performance en production | **Partiellement réalisé** | Trafic, erreurs et latence suivis en staging local. Pas de production, et le mIoU en service n'est pas mesuré, faute de photos étiquetées. | [`docker-compose.monitoring.yml`](../../docker-compose.monitoring.yml), [`tableau Grafana`](../../monitoring/grafana/dashboards/smartmunicipality.json) | pendant l'audit : 2 cibles Prometheus actives, Grafana en service |
| E9.3 | Détecter le drift des données et des prédictions | **Validé et testé** | Mécanisme testé sur des images de validation, dont certaines dégradées exprès. Jamais essayé sur de vraies photos. | [`src/monitoring/drift.py`](../../src/monitoring/drift.py) | `tests/test_drift.py` ; [`rapport`](../../docs/07_monitoring.md) ; [`capture Evidently`](../../docs/images/evidently.png) |
| E9.4 | Configurer des alertes (Prometheus et Grafana) | **Validé et testé** | Huit règles chargées, trois déjà déclenchées en essai. Aucun e-mail ni message envoyé. | [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) | pendant l'audit : 8 règles évaluées sans erreur ; [`capture`](../../docs/images/prometheus_alertes.png) |
| L4 | Rapport de monitoring et de performance du modèle | **Validé et testé** | Rapport appuyé sur de vraies mesures, prises en staging avec des images de validation. | [`docs/07_monitoring.md`](../../docs/07_monitoring.md) | document présent ; [`rapport de test`](../../reports/final_test/report.md) |

### Livrables et critères du cahier, rattachés aux exigences

Ces lignes reprennent des exigences déjà comptées ; elles ne s'ajoutent pas au total.

| Élément du cahier | Exigences | État réel |
|---|---|---|
| Dépôt structuré, README, tests automatisés | E1.4, L1, E4.4, E5.3 | validé, sur une branche non fusionnée |
| GitHub Actions fonctionnelles | E7.1, E7.2 | validé pour la CI et la publication |
| DVC, pipeline `dvc.yaml` et `params.yaml` | E2.3, E4.1, E4.2 | validé, entraînement gelé |
| MLflow : suivi et registre | E3.2, E3.3 | validé |
| API de prédiction déployée | E5.1, E5.2, E8.1 | validé en staging local |
| Orchestrateur configuré | E6.1 | validé en local |
| CI/CD/CT opérationnel | E7.1 à E7.4 | CI et publication validées ; déploiement automatique et CT incomplets |
| Monitoring en production | E9.2 à E9.4 | vérifié en staging, **pas en production** |
| Critère « fonctionne correctement en production » | E7.3, E7.5, E9.2 | **non démontré** : aucune production |

## 3. Preuves de la publication (E7.2, E8.2)

[Run 49279103882](https://github.com/AWHind/smartmunicipality-ai/actions/runs/49279103882), branche `cd/ghcr-production`, commit
`21f780550f0518e33e9c5b90ce6e3ad7be14189d`.

| Paquet privé sur GHCR | Étiquettes | Empreinte |
|---|---|---|
| `smartmunicipality-backend` | SHA complet, `v1.3.0-21f7805` | `sha256:dbf378720d755cb2b6de50f5f187722b1d64dea0643e0946e3046150a1173304` |
| `smartmunicipality-frontend` | SHA complet, `v1.3.0-21f7805` | `sha256:f6c0030001e3b4b19321dee158d7d23939b2d026ce7864ddd2399abe97276a85` |
| `smartmunicipality-model` | `125c50eeb2cf` | `sha256:4cb2593baf63ff7bf38564002defb15d7f2ef05eb645a4ae57e713e73b76c688` |

| Vérifié | Comment | Résultat |
|---|---|---|
| Statut `Success` du run | relevé par l'équipe sur GitHub ; dépôt privé, page non consultable pendant l'audit | réussi |
| Images présentes, étiquettes et empreintes | lues directement sur GHCR | conformes |
| Téléchargement et démarrage sur le PC | images lancées à part, avec le vrai modèle | 14 contrôles sur 14 |
| Modèle contenu dans l'image | empreinte calculée dans le conteneur | identique à R1 |
| Accès sans compte | demande anonyme à GHCR | refusé |

Le paquet du modèle a été publié à la main depuis le PC ; les deux autres l'ont été par GitHub Actions. Relevés :
[`preuves.txt`](preuves.txt).

## 4. Ce qui n'est pas réalisé ou pas prouvé

| Sujet | État réel | Exigences |
|---|---|---|
| Serveur de production | **N'existe pas.** Les fichiers HTTPS, sauvegarde et préparation du serveur ont seulement été essayés en local | E7.3, E7.5 |
| Déploiement automatique par GitHub | Jamais exécuté, ni en staging ni en production | E7.3 |
| Surveillance de la production | **N'existe pas.** Seul le staging local est surveillé | E9.2 |
| Qualité du modèle en service | Non mesurée : aucune vraie photo étiquetée | E9.2 |
| Réentraînement | Seule la demande est automatique ; aucun entraînement par ce chemin | E6.3, E7.4, E9.5 |
| Entraînement dans Docker | Image construite, jamais utilisée pour entraîner | E4.3 |
| Validation croisée | Non réalisée, par choix | E3.5 |
| Pipeline complet « depuis zéro » | L'entraînement n'est pas relancé | C1 |
| Oral, noms de l'équipe, preuve du travail collectif | Incomplets | L5, L6, C2 |

### État du dépôt à la clôture

| Constat | Conséquence |
|---|---|
| `main` sur GitHub date du 26/11/2026 (`693cbef`) | l'enseignante y verra l'ancienne version |
| Travail final sur `finalisation/smartmunicipality-ai` (9 commits de plus que `main`), puis `cd/ghcr-production` (5 de plus) | ce sont les branches à montrer |
| 7 fichiers corrigés et les dossiers `docs/audit/` et `docs/audit_final/` ne sont pas enregistrés dans Git | ils n'existent que sur ce PC |
| La correction CORS (`PUT`) fait partie de ces fichiers | elle est absente des images publiées ; sans effet avec Docker, où le site passe par un relais |
| Un commit (`c935a06`) mentionne Claude comme co-auteur | à savoir si l'usage de l'IA est abordé |

### Documents antérieurs dépassés sur un point

Ils disent encore que la CD est désactivée ou que rien n'est sur GHCR : slides 10 et 14, `docs/06_deploiement.md`, et
dans `docs/audit/` les documents 02, 05, 06, 09 et 10. Pour ce point, le présent bilan fait foi.

## 5. Points forts et limites

| Points forts | Preuve |
|---|---|
| Choix du modèle rigoureux | R1 choisi sur la validation, choix écrit avant le test, test utilisé une seule fois |
| Même modèle partout | une empreinte unique, du pipeline DVC à l'image publiée ; aucun pixel différent entre PyTorch et ONNX sur 12 images |
| Reproductibilité vérifiée | évaluation et export recalculés à l'identique dans un clone |
| Tests nombreux | 254 tests d'API en local, 7 jobs de CI sur GitHub |
| Publication réelle | images construites par GitHub, retéléchargées et contrôlées |
| Retour arrière joué | version cassée remplacée seule en 2 min 21 |
| Protection contre les erreurs | entraînement gelé, accord humain, empreinte du modèle vérifiée au démarrage |

| Limites | Précision |
|---|---|
| Performance moyenne | mIoU hors fond de 0,541 en validation et 0,532 au test |
| Fissures difficiles | IoU de 0,459 en validation et 0,504 au test |
| Données | 99 images de validation sur 496 et 117 de test sur 504 sont proches d'une image d'entraînement |
| R1 contre R2 | R2 est légèrement devant au test (0,540), sans écart établi (p = 0,66) |
| CI | utilise un modèle factice ; le vrai modèle est testé en local et lors de la publication |
| Tout est local | staging, MLflow et Prefect tournent sur un seul PC |
| Alertes | affichées, jamais envoyées |

## 6. Comprendre le projet simplement

**L'idée.** Une commune dépose des photos de routes. Un modèle colorie les pixels abîmés : fissure ou nid-de-poule. Un
site affiche le résultat, l'historique et la carte.

```mermaid
flowchart LR
  D["Données<br/>Git + DVC"] --> T["Entraînement<br/>R1 à R4"] --> M["MLflow<br/>suivi et registre"]
  T --> O["Modèle R1<br/>en ONNX"]
  O --> L["Registre local"] --> S["Staging local<br/>API + site"]
  O --> H["GitHub Actions<br/>images sur GHCR"] -.->|"non réalisé"| P["Production"]
  S --> G["Prometheus<br/>Grafana"]
  S --> F["Drift<br/>Prefect"] -.->|"demande, accord humain"| T
```

| Outil | Rôle, en une phrase | Image pour retenir |
|---|---|---|
| Git | garde l'histoire du code | l'historique d'un document |
| DVC | garde les gros fichiers ; Git ne retient que leur empreinte | un ticket de vestiaire |
| MLflow Tracking | note les réglages et les résultats de chaque essai | un carnet de laboratoire |
| Model Registry | dit quelle version du modèle est candidate, en staging ou retenue | une étiquette sur une boîte |
| FastAPI | reçoit une photo et renvoie les défauts | le serveur d'un restaurant |
| ONNX | format du modèle, lisible sans PyTorch ni carte graphique | un PDF, lisible partout |
| Docker | emballe l'application avec tout ce qu'il lui faut | une valise prête |
| GHCR | range les images Docker chez GitHub | un entrepôt de valises |
| GitHub Actions | teste à chaque push ; construit et publie les images | un contrôleur automatique |
| Prefect | lance les tâches à heure fixe et garde leur trace | un réveil avec un journal |
| Prometheus | relève les chiffres et vérifie les règles d'alerte | un thermomètre |
| Grafana | dessine ces chiffres | un tableau de bord de voiture |

**Quatre différences à savoir expliquer**

| À ne pas confondre | Explication |
|---|---|
| Publier et déployer | publier, c'est ranger l'image dans GHCR (fait) ; déployer, c'est la faire tourner sur un serveur (fait en staging local, pas en production) |
| Alias `production` et production | l'alias est une étiquette MLflow posée sur R1 ; aucun serveur de production n'existe |
| `"environment": "production"` dans `/health` | c'est le niveau de sécurité de l'API, dans une pile de staging |
| Data drift et prediction drift | les photos reçues changent ; les réponses du modèle changent |

## 7. Questions probables de l'enseignante

| Question | Réponse courte |
|---|---|
| Votre projet est-il en production ? | Non. Il tourne en staging local et ses images sont publiées sur GHCR. Aucun serveur de production n'existe. |
| Alors, que fait votre CD ? | GitHub construit les images, vérifie l'empreinte du modèle, publie sur GHCR, puis retélécharge et contrôle. L'étape de déploiement est écrite, pas exécutée. |
| Que fait votre CI ? | À chaque push, 7 jobs : style, tests du pipeline, de l'API et du site, fichiers Compose, images Docker, rapport. |
| Pourquoi la CI n'utilise-t-elle pas le vrai modèle ? | Il est sur un stockage DVC privé. Elle utilise un modèle factice ; le vrai modèle est contrôlé lors de la publication. |
| DVC et MLflow, pourquoi les deux ? | DVC versionne les fichiers et les étapes. MLflow compare les essais et gère le statut des modèles. |
| Pourquoi R1 et pas R2, meilleur au test ? | Le choix se fait sur la validation, où R1 est premier. Choisir d'après le test fausserait l'évaluation, et l'écart n'est pas établi. |
| Pourquoi seulement 0,54 de mIoU ? | Les défauts font moins de 2,5 % des pixels et les fissures sont très fines : un léger décalage coûte cher. |
| L'exactitude est de 98 %, pourquoi ne pas la citer ? | Presque tout est du fond. Un modèle qui ne détecterait rien aurait aussi une exactitude très élevée. |
| Y a-t-il une fuite de données ? | Le risque existe et il est mesuré : 99 images de validation sur 496 sont proches du train. Sans les images proches, R1 obtient 0,537 au test. |
| Pourquoi pas de validation croisée ? | Par choix : environ 20 entraînements. C'est une limite assumée. |
| Le modèle se réentraîne-t-il seul ? | Non. De nouvelles données ou un drift créent une demande ; une personne doit l'autoriser. Aucun réentraînement réel n'a eu lieu par ce chemin. |
| Pourquoi demander un accord humain ? | L'entraînement coûte du GPU, et un drift ne prouve pas que le modèle est moins bon. |
| Comment détectez-vous le drift ? | On compare les caractéristiques des images et les prédictions à une référence, par des tests statistiques. Testé sur des images dégradées exprès. |
| Que surveillez-vous ? | Requêtes, erreurs, latence, classes prédites et drift, en staging. La qualité réelle n'est pas mesurée sans photos étiquetées. |
| Qui reçoit les alertes ? | Personne automatiquement : elles s'affichent dans Prometheus et Grafana. |
| Que se passe-t-il si une version est cassée ? | Les contrôles échouent et la version précédente revient. Joué en staging : 2 min 21. |
| Pourquoi Prefect plutôt qu'Airflow ? | Il est plus léger et fonctionne directement sous Windows. |
| Comment savez-vous que le bon modèle est servi ? | L'API compare son empreinte SHA-256 au démarrage et refuse un autre fichier. |
| Peut-on tout relancer en une commande ? | L'évaluation et l'export, oui, avec un résultat identique. Pas l'entraînement, qui est gelé. |
| Où sont les mots de passe ? | Chez Supabase. L'API ne reçoit que des jetons signés, et la recherche de clés dans le dépôt n'a rien trouvé. |
| Qui a fait quoi ? | À répondre avec la répartition réelle : Git ne montre qu'un seul auteur. |

## 8. Conclusion

SmartMunicipality-AI est une chaîne MLOps **qui fonctionne jusqu'au staging** : données versionnées, expériences suivies,
modèle enregistré, API testée, intégration continue, images publiées, retour arrière et surveillance. Ces résultats reposent
sur des exécutions réelles.

Ce n'est **pas un système en production**. Le déploiement automatique sur un serveur, la surveillance de production et le
réentraînement réel ne sont pas démontrés, et la performance du modèle reste moyenne, surtout sur les fissures.

Niveau réel d'achèvement : **35 exigences validées sur 47**, 8 partielles, 2 implémentées sans être testées, 1 configurée
sans être validée et 1 non réalisée par choix. Le travail est clôturé dans cet état.
