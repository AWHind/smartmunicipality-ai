# 10 — Audit pédagogique : comprendre tout le projet, en français et en tunisien

Écrit le 14/12/2026 pour les membres de l'équipe, avant la soutenance. Chaque étape a une explication en français simple
(**FR**), la même idée en tunisien (**TN**, lettres latines : 3 = ع, 7 = ح, 9 = ق, 5 = خ), puis **où** sont les fichiers et **à quoi** ils servent.

Pour les lignes exactes à montrer au jury : [07](07_guide_fichiers_soutenance.md). Pour tous les fichiers : [08](08_carte_complete_repository.md).

## 1. L'idée du projet

**FR.** Une commune reçoit des photos de routes. Un modèle d'intelligence artificielle colorie les pixels abîmés :
**fissure** (*crack*) ou **nid-de-poule** (*pothole*). Un site web montre le résultat, l'historique et la carte. Autour,
une chaîne **MLOps** garde les données, teste le code, déploie et surveille.

**TN.** El baladiya tjiha tsawer mta3 kayyasset. El modèle ychouf taswira w ylawwen el blayes el mkassrin : **cha9**
(fissure) wala **7ofra** (nid-de-poule). El site ywarri el natija, el historique w el kharita. W 7awlou famma **MLOps** :
n5abbiw el données, n'testiw el code, n7ottou el application tekhdem, w n3assou 3liha.

**À retenir.** Le modèle est un morceau. La note porte aussi sur toute la chaîne autour.

**TN.** El modèle wa7dou ma yekfich : el jury y7eb ychouf el chaîne kamla.

## 2. Le voyage d'une photo

| # | FR | TN | Fichier |
|---|---|---|---|
| 1 | L'utilisateur se connecte | El user yod5ol b compte mte3ou | [`login-form.tsx`](../../frontend/smartmunicipality-ai-redesign/components/auth/login-form.tsx) |
| 2 | Il dépose une photo | Y7ott taswira | [`detection-workspace.tsx`](../../frontend/smartmunicipality-ai-redesign/components/detection/detection-workspace.tsx) |
| 3 | Le site l'envoie à l'API avec un jeton | El site yab3athha lel API m3a jeton (kif carte d'identité) | [`client.ts`](../../frontend/smartmunicipality-ai-redesign/lib/api/client.ts) |
| 4 | L'API vérifie le jeton | El API tthabbet chkoun enti | [`auth.py`](../../backend/app/auth.py) |
| 5 | Le modèle R1 analyse l'image | R1 ya9ra taswira pixel b pixel | [`inference.py`](../../backend/app/inference.py) |
| 6 | Le résultat est enregistré | El natija tetsajjel fel base | [`inspections.py`](../../backend/app/inspections.py), [`db_models.py`](../../backend/app/db_models.py) |
| 7 | Le tableau de bord se met à jour | El dashboard yetbaddel | [`overview.tsx`](../../frontend/smartmunicipality-ai-redesign/components/dashboard/overview.tsx) |

## 3. Les neuf étapes du Cahier des Charges

### Étape 1 — Cadrage et données

**FR.** On définit le problème, la mesure de réussite (**mIoU**), puis on compte et contrôle les images : 4 340 paires
image/masque, 6 sources.

**TN.** N7addou el mochkla w kifech n9isou el naja7 (**mIoU** : 9addech el blasa elli 9alha el modèle tetlamm m3a el
blasa el s7i7a). Ba3d n7esbou el tsawer w nthabtou fihom.

| Fichier | Rôle |
|---|---|
| [`README.md`](../../README.md) | porte d'entrée du projet : but, installation, usage |
| [`src/data/audit.py`](../../src/data/audit.py) | compte les images, trouve les problèmes et les doublons |
| [`src/data/leakage.py`](../../src/data/leakage.py) | cherche les images trop proches entre entraînement et test |
| [`configs/dataset.yaml`](../../configs/dataset.yaml) | dossiers, classes et couleurs des masques |
| [`docs/03_experiences_R1_R4.md`](../../docs/03_experiences_R1_R4.md) | critères de choix et de réussite |

### Étape 2 — Exploration et versionnement

**FR.** Le notebook montre que les défauts occupent moins de 2,5 % des pixels. **DVC** garde les gros fichiers : Git ne
stocke qu'une petite empreinte, les images restent sur Google Drive.

**TN.** El défauts 9lal barcha : a9all men 2,5 % mel pixels. Git ma yhezzech el fichiers el kbar, donc **DVC** y7otthom
fel Drive w y5alli fi Git ken « l'empreinte » (kif bassma mta3 sba3).

| Fichier | Rôle |
|---|---|
| [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) | exploration des données, graphiques |
| [`data.dvc`](../../data.dvc) | empreinte du jeu de données (3,9 Go) |
| [`src/data/prepare.py`](../../src/data/prepare.py) | transforme les masques en couleurs en masques de classes |
| [`src/data/dataset.py`](../../src/data/dataset.py) | charge les images en 512 × 512 et les augmente |

### Étape 3 — Modèles et suivi

**FR.** Quatre modèles ont été entraînés, R1 à R4. **R1** (U-Net) est choisi car il est premier en validation :
**0,5412**. Au test, utilisé une seule fois : **0,5323**. **MLflow** garde les réglages et les résultats de chaque essai.

**TN.** 3malna 4 modèles. 5tarna **R1** 5ater houwa el lowel fel validation. El test esta3malnah marra wa7da bark, bech
ma n8acchouch. **MLflow** kif el carnet : kol tajroba maktouba, b réglages w natija.

| Fichier | Rôle |
|---|---|
| [`src/models/architecture.py`](../../src/models/architecture.py) | construit le réseau |
| [`src/models/train.py`](../../src/models/train.py) | entraînement et enregistrement dans MLflow |
| [`src/models/metrics.py`](../../src/models/metrics.py) | calcule le mIoU |
| [`src/models/test.py`](../../src/models/test.py) | test final, à usage unique |
| [`src/models/promote.py`](../../src/models/promote.py) | pose l'alias `production` après contrôles |
| [`reports/final_test/report.md`](../../reports/final_test/report.md) | résultats du test |

### Étape 4 — Pipeline et tests

**FR.** `dvc.yaml` décrit quatre étapes : préparer, entraîner, évaluer, exporter. Préparer et entraîner sont **gelées** :
elles ne partent jamais par accident. Une commande refait les deux autres.

**TN.** `dvc.yaml` kif recette : 4 marahel. Zouz menhom **mjammdin** bech 7add ma y3awed el entraînement bel 8alta.
B commande wa7da, el évaluation w el export yet3awdou, w tla3 nafs el natija bedhabt.

| Fichier | Rôle |
|---|---|
| [`dvc.yaml`](../../dvc.yaml) | les quatre étapes |
| [`params.yaml`](../../params.yaml) | tous les réglages de R1 |
| [`src/pipeline/evaluate_stage.py`](../../src/pipeline/evaluate_stage.py) | recalcule le mIoU de validation |
| [`src/pipeline/export_stage.py`](../../src/pipeline/export_stage.py) | transforme PyTorch en ONNX et compare les deux |
| [`docker/train/Dockerfile`](../../docker/train/Dockerfile) | machine d'entraînement prête à l'emploi |
| [`tests/`](../../tests) | tests du pipeline ; [`conftest.py`](../../tests/conftest.py) interdit tout entraînement |

### Étape 5 — API et conteneur

**FR.** L'**API** FastAPI reçoit une photo et renvoie les défauts. Elle tourne dans **Docker**, une boîte qui contient
tout le nécessaire. Le modèle y est en **ONNX** : pas besoin de PyTorch ni de carte graphique.

**TN.** El **API** kif serveur fi resto : ta3tih el commande (taswira), yjiblek el plat (natija). **Docker** kif valise
fiha kol chay : t7ellha fi ay PC w tekhdem. **ONNX** : el modèle fi format 5fif, ma yest7a99ech carte graphique.

| Fichier | Rôle |
|---|---|
| [`backend/app/main.py`](../../backend/app/main.py) | routes, erreurs, démarrage |
| [`backend/app/config.py`](../../backend/app/config.py) | modèle servi et son empreinte |
| [`backend/app/migrate.py`](../../backend/app/migrate.py) | met à jour la base, avec sauvegarde avant |
| [`backend/app/teams.py`](../../backend/app/teams.py) | équipes et affectations |
| [`backend/Dockerfile`](../../backend/Dockerfile) | recette de l'image de l'API |
| [`docs/openapi.json`](../../docs/openapi.json) | description officielle de l'API (page `/docs`) |
| [`backend/tests/`](../../backend/tests) | 254 tests de l'API |

### Étape 6 — Orchestration

**FR.** **Prefect** lance des tâches à heure fixe : contrôle de nouveaux lots, du drift, du pipeline, et demande de
réentraînement. La demande est automatique ; l'entraînement attend une personne.

**TN.** **Prefect** kif réveil : kol nhar fel wa9t, yfaya9 el tâches. Ki famma données jdod, yekteb **talab** (demande).
Ama el entraînement ma yebdech ken ki wa7ed y9oul « mwafe9 ».

| Fichier | Rôle |
|---|---|
| [`src/flows/serve.py`](../../src/flows/serve.py) | horaires des quatre flows |
| [`src/flows/ingestion.py`](../../src/flows/ingestion.py) | contrôle les nouveaux lots d'images |
| [`src/flows/drift.py`](../../src/flows/drift.py) | lance le contrôle du drift et publie le résultat |
| [`src/flows/pipeline.py`](../../src/flows/pipeline.py) | vérifie que le pipeline est à jour |
| [`src/flows/retraining.py`](../../src/flows/retraining.py) | écrit la demande, refuse sans accord |

### Étape 7 — CI/CD/CT

**FR.** **CI** : à chaque envoi, GitHub teste le code. **CD** : publier et déployer tout seul ; c'est écrit mais éteint.
**CT** : réentraîner ; ici, seule la demande est automatique.

**TN.** **CI** : kol push, GitHub ytesti wa7dou. **CD** : yab3ath el version jdida lel serveur ; maktoub ama **mtaffi**.
**CT** : el modèle yet3allem men jdid ; 3andna el talab automatique, mouch el entraînement.

| Fichier | Rôle |
|---|---|
| [`.github/workflows/ci-tests.yml`](../../.github/workflows/ci-tests.yml) | sept jobs de contrôle à chaque push |
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml) | publication et déploiement, désactivés |
| [`.github/scripts/docker_smoke.py`](../../.github/scripts/docker_smoke.py) | 14 contrôles sur les conteneurs |

### Étape 8 — Déploiement

**FR.** Le **staging** est une copie locale de l'application pour valider une version. Si la nouvelle version tombe en
panne, l'ancienne revient toute seule : c'est le **rollback**.

**TN.** **Staging** kif répétition 9bal el 7afla. Ken el version jdida fiha mochkla, el 9dima terja3 wa7adha :
**rollback**.

| Fichier | Rôle |
|---|---|
| [`docker-compose.yml`](../../docker-compose.yml) | API et site ensemble |
| [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml) | même chose, depuis le registre d'images |
| [`deploy/deploy.py`](../../deploy/deploy.py) | déploie, contrôle, revient en arrière |
| [`docs/06_deploiement.md`](../../docs/06_deploiement.md) | guide pas à pas |

### Étape 9 — Surveillance

**FR.** **Prometheus** relève les chiffres, **Grafana** les dessine, huit alertes préviennent. Le **drift** veut dire :
« les nouvelles photos ne ressemblent plus à celles de départ ».

**TN.** **Prometheus** ylemm el ar9am, **Grafana** ysawwarhom, w 8 alertes ynabbhou. **Drift** : tsawer jdod ma
ychabhouch lel 9dom (mathalan kolhom fel lil), donc el modèle ynajjem y8allat.

| Fichier | Rôle |
|---|---|
| [`backend/app/monitoring.py`](../../backend/app/monitoring.py) | journaux et métriques de l'API |
| [`src/monitoring/drift.py`](../../src/monitoring/drift.py) | compare les nouvelles photos à la référence |
| [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) | les huit alertes |
| [`monitoring/grafana/dashboards/smartmunicipality.json`](../../monitoring/grafana/dashboards/smartmunicipality.json) | le tableau de bord |
| [`docs/07_monitoring.md`](../../docs/07_monitoring.md) | rapport de surveillance et de performance |

## 4. Les 47 exigences, une par ligne

**34 validées, 13 encore incomplètes.** Aucune n'est validée en production, car aucune production n'est en service.

**TN.** 34 kemlin w mtestyin, 13 ma zelou na9sin. 9oulhom bsara7a : el jury y7eb el sara7a.

| ID | Exigence | Statut |
|---|---|---|
| [E1.1](07_guide_fichiers_soutenance.md#e1-1) | Définir le problème métier et les métriques de succès | validé et testé |
| [E1.2](07_guide_fichiers_soutenance.md#e1-2) | Collecter et inventorier les données | validé et testé |
| [E1.3](07_guide_fichiers_soutenance.md#e1-3) | Mettre en place l'environnement de développement | validé et testé |
| [E1.4](07_guide_fichiers_soutenance.md#e1-4) | Créer un dépôt Git structuré (branches, .gitignore, README, arborescence) | validé et testé |
| [E2.1](07_guide_fichiers_soutenance.md#e2-1) | Réaliser l'analyse exploratoire (EDA) | validé et testé |
| [E2.2](07_guide_fichiers_soutenance.md#e2-2) | Préparer les variables de façon reproductible (feature engineering) | validé et testé |
| [E2.3](07_guide_fichiers_soutenance.md#e2-3) | Versionner données et artefacts avec DVC | validé et testé |
| [E2.4](07_guide_fichiers_soutenance.md#e2-4) | Configurer un stockage distant DVC | validé et testé |
| [E2.5](07_guide_fichiers_soutenance.md#e2-5) | Versionner les premiers notebooks | validé et testé |
| [E3.1](07_guide_fichiers_soutenance.md#e3-1) | Développer des modèles baseline | validé et testé |
| [E3.2](07_guide_fichiers_soutenance.md#e3-2) | Suivre et comparer les expériences avec MLflow | validé et testé |
| [E3.3](07_guide_fichiers_soutenance.md#e3-3) | Utiliser le Model Registry (enregistrement, staging, promotion) | validé et testé |
| [E3.4](07_guide_fichiers_soutenance.md#e3-4) | Choisir des métriques d'évaluation adaptées | validé et testé |
| [E3.5](07_guide_fichiers_soutenance.md#e3-5) | Réaliser une validation croisée | **non réalisé, par choix** |
| [E4.1](07_guide_fichiers_soutenance.md#e4-1) | Écrire dvc.yaml : préparation → entraînement → évaluation | validé et testé |
| [E4.2](07_guide_fichiers_soutenance.md#e4-2) | Centraliser les paramètres dans params.yaml | validé et testé |
| [E4.3](07_guide_fichiers_soutenance.md#e4-3) | Écrire un Dockerfile d'entraînement | **implémenté, non testé** |
| [E4.4](07_guide_fichiers_soutenance.md#e4-4) | Écrire des tests unitaires ML (données, features, modèle) | validé et testé |
| [E5.1](07_guide_fichiers_soutenance.md#e5-1) | Développer une API de prédiction | validé et testé |
| [E5.2](07_guide_fichiers_soutenance.md#e5-2) | Écrire un Dockerfile d'inférence avec image optimisée | validé et testé |
| [E5.3](07_guide_fichiers_soutenance.md#e5-3) | Écrire des tests d'intégration de l'API (endpoints, payload, latence) | validé et testé |
| [E5.4](07_guide_fichiers_soutenance.md#e5-4) | Fournir une documentation Swagger / OpenAPI | validé et testé |
| [E6.1](07_guide_fichiers_soutenance.md#e6-1) | Utiliser un orchestrateur pour planifier et surveiller les pipelines | validé et testé |
| [E6.2](07_guide_fichiers_soutenance.md#e6-2) | Créer un flow d'ingestion | validé et testé |
| [E6.3](07_guide_fichiers_soutenance.md#e6-3) | Créer un flow de réentraînement périodique | **partiel** |
| [E6.4](07_guide_fichiers_soutenance.md#e6-4) | Gérer les dépendances et les erreurs | validé et testé |
| [E7.1](07_guide_fichiers_soutenance.md#e7-1) | Mettre en place une CI : style, tests unitaires et d'intégration à chaque push | validé et testé |
| [E7.2](07_guide_fichiers_soutenance.md#e7-2) | CD : construire et publier les images automatiquement | **configuré, non validé** |
| [E7.3](07_guide_fichiers_soutenance.md#e7-3) | CD : déployer automatiquement en staging, puis en production | **configuré, non validé** |
| [E7.4](07_guide_fichiers_soutenance.md#e7-4) | CT : réentraîner sur nouvelles données ou dégradation des métriques | **partiel** |
| [E7.5](07_guide_fichiers_soutenance.md#e7-5) | Séparer les environnements dev, staging et production | **partiel** |
| [E8.1](07_guide_fichiers_soutenance.md#e8-1) | Déployer sur le cloud ou en local | validé et testé |
| [E8.2](07_guide_fichiers_soutenance.md#e8-2) | Utiliser un registry Docker | validé et testé |
| [E8.3](07_guide_fichiers_soutenance.md#e8-3) | Mettre en place un mécanisme de rollback | validé et testé |
| [E9.1](07_guide_fichiers_soutenance.md#e9-1) | Journaliser prédictions et erreurs de façon structurée | validé et testé |
| [E9.2](07_guide_fichiers_soutenance.md#e9-2) | Suivre les métriques de performance en production | **partiel** |
| [E9.3](07_guide_fichiers_soutenance.md#e9-3) | Détecter le drift des données et des prédictions | validé et testé |
| [E9.4](07_guide_fichiers_soutenance.md#e9-4) | Configurer des alertes Prometheus et Grafana | validé et testé |
| [E9.5](07_guide_fichiers_soutenance.md#e9-5) | Définir une procédure de réentraînement et de mise à jour du modèle | **implémenté, non testé** |
| [L1](07_guide_fichiers_soutenance.md#l1) | README : installation, usage, architecture | validé et testé |
| [L2](07_guide_fichiers_soutenance.md#l2) | Schéma d'architecture | validé et testé |
| [L3](07_guide_fichiers_soutenance.md#l3) | Guide de déploiement pas à pas | validé et testé |
| [L4](07_guide_fichiers_soutenance.md#l4) | Rapport de monitoring et de performance | validé et testé |
| [L5](07_guide_fichiers_soutenance.md#l5) | Démonstration en direct de 10 minutes | **partiel** |
| [L6](07_guide_fichiers_soutenance.md#l6) | Slides : architecture, choix, résultats, MLflow, orchestrateur | **partiel** |
| [C1](07_guide_fichiers_soutenance.md#c1) | Relancer tout le pipeline depuis zéro en une commande | **partiel** |
| [C2](07_guide_fichiers_soutenance.md#c2) | Collaborer en équipe avec Git | **partiel** |

## 5. Ce qui manquait et a été corrigé le 14/12/2026

| Manque | Correction | Preuve | TN |
|---|---|---|---|
| Le dashboard du port 3100 ne chargeait pas | base remise sur un volume Docker durable | session réelle : réponses 200 | El base kenet fi dossier temporaire w dha3 |
| Sa base était en version 3, sans les équipes | migration 3 → 4 | [journal](preuves/migration_v3_v4_port3100.txt) : aucune ligne modifiée | Zedna zouz tables, ma fasa5na chay |
| L'API refusait `PUT` en développement | une méthode ajoutée, un test écrit avant | [254 tests sur 254](preuves/tests_api.txt) | El navigateur kan ma ya9belch yab3ath affectation |
| Démonstration jamais enchaînée | commandes jouées dans l'ordre | [46 s, aucune erreur](preuves/repetition_demo.txt) | El commandes yemchiw ; ba9i el klem |
| `dvc repro` jamais essayé dans un clone | évaluation et export recalculés | [fichiers identiques](preuves/clone_repro.txt) | Nafs el natija bedhabt fi nos5a jdida |
| Phrases dépassées sur Supabase, critères de réussite dispersés | `docs/03`, `05`, `06`, `09` et `backend/README.md` | relecture | Sala7na el klem el 9dim |

**Donnée perdue.** Neuf inspections de test, faites sur le port 3100 entre le 25/11 et le 01/12, n'ont pas été retrouvées.

## 6. Ce qui reste bloqué, et par quoi

| Exigences | Ce qui bloque | Qui peut débloquer |
|---|---|---|
| L6, C2 | noms de l'équipe et répartition du travail | l'équipe |
| L5 | répétition orale, 10 minutes | l'équipe |
| E4.3 | aucun entraînement n'a tourné dans l'image Docker ; un essai sur images synthétiques suffirait | accord de l'équipe |
| E6.3, E7.4, E9.5 | vrai réentraînement : accord, carte graphique, nouvelles photos étiquetées | l'équipe |
| C1 | l'entraînement est gelé exprès, pour protéger R1 | choix assumé |
| E7.2, E7.3 | fusion dans `main`, machine d'exécution (*runner*) et réglages GitHub | propriétaire du dépôt |
| E7.5, E9.2 | aucune production en service | accord de l'équipe |
| E3.5 | validation croisée : environ 20 entraînements | choix assumé |

## 7. Phrases prêtes pour le jury

| Question | Réponse en français | Pour la retenir, en tunisien |
|---|---|---|
| C'est en production ? | Non, en staging local. `production` est une étiquette MLflow sur R1. | Le, mazel staging. « production » ken étiquette. |
| Le modèle se réentraîne seul ? | La demande est automatique, l'entraînement attend un accord. | El talab wa7dou, el entraînement y7eb mwaf9a. |
| Pourquoi R1 et pas R2 ? | R1 est premier en validation. Au test, l'écart avec R2 n'est pas établi. | 5tarna bel validation, mouch bel test. |
| Pourquoi 0,54 ? | Les fissures sont très fines : un petit décalage fait beaucoup baisser le score. | El cha9 r9i9 barcha, chwaya décalage ytaya7 el score. |
| Que fait DVC, que fait MLflow ? | DVC garde les fichiers, MLflow garde les essais. | DVC lel fichiers, MLflow lel tajareb. |
| Et si une version est cassée ? | Les contrôles échouent et l'ancienne revient. Essayé : 2 min 21. | El 9dima terja3 wa7adha, jarrabneha. |
| Le drift, c'est quoi ? | Les nouvelles photos ne ressemblent plus à la référence. | Tsawer jdod ma ychabhouch lel 9dom. |

## 8. Ordre conseillé pour réviser

1. Parties 1 et 2 de ce document, jusqu'à pouvoir les raconter sans notes.
2. Ouvrir dans VS Code un fichier par étape, en commençant par `dvc.yaml`, `main.py`, `deploy.py` et `serve.py`.
3. [09 — parcours de démonstration](09_parcours_demo_complet.md), avec un chronomètre.
4. [05 — questions du jury](05_preparation_soutenance.md).

**TN.** Ebda b « taswira temchi mnin l win ». Ki tnajjem t7kiha bla wra9, el be9i yse7el.
