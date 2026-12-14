# 05 — Préparer la soutenance

À lire avec [07 — fichiers à ouvrir](07_guide_fichiers_soutenance.md) et [09 — démonstration](09_parcours_demo_complet.md).

## Présentation en une minute

> Notre projet aide une commune à repérer les fissures et les nids-de-poule sur des photos de chaussée. Nous avons comparé
> quatre modèles et retenu R1, un U-Net, sur la validation : 0,541 de mIoU, et 0,532 sur un test utilisé une seule fois.
> Le cœur du projet est la chaîne MLOps : données et modèles versionnés avec DVC, expériences dans MLflow, pipeline
> reproductible, API FastAPI dans Docker, quatre flows Prefect, sept jobs de CI, un staging surveillé par Prometheus et
> Grafana, et un retour arrière automatique. Le réentraînement est demandé automatiquement, mais une personne l'autorise.
> Ce n'est pas encore une production : il manque un serveur, de vraies photos étiquetées et le déploiement GitHub.

## À dire et à ne pas dire

| Ne pas dire | Dire |
|---|---|
| « C'est en production. » | « C'est en staging local. R1 porte l'alias `production` dans MLflow. » |
| « Le modèle se réentraîne tout seul. » | « La demande est automatique, l'entraînement attend un accord. » |
| « Le déploiement continu fonctionne. » | « Il est écrit et désactivé ; le même script a été essayé à la main. » |
| « La CI teste le modèle. » | « La CI teste le code avec un modèle factice ; le vrai modèle est testé en local. » |
| « 98 % de précision. » | « 0,541 de mIoU hors fond en validation, 0,532 au test. » |
| « Le drift est validé. » | « Le mécanisme est validé sur des images dégradées exprès, pas sur de vraies photos. » |
| « Nous recevons les alertes par e-mail. » | « Elles s'affichent dans Prometheus et Grafana. » |
| « R1 est le meilleur partout. » | « R1 est choisi en validation ; l'écart avec R2 au test n'est pas établi. » |

## Questions du jury

### Données et modèle

| Question | Réponse courte | Fichier |
|---|---|---|
| Pourquoi la segmentation plutôt que des cadres ? | Une fissure est fine et longue ; sa surface compte | `build_model` ([`src/models/architecture.py`, l. 6–18](../../src/models/architecture.py#L6-L18)) |
| Comment gérez-vous les classes rares ? | Poids en 1/√fréquence, calculés sur le train, plus la perte Dice | `class_weights` ([`src/models/train.py`, l. 79–88](../../src/models/train.py#L79-L88)) |
| Comment évitez-vous le surapprentissage ? | Augmentations, arrêt anticipé (patience 8), sélection sur la validation | `build_transform` ([`src/data/dataset.py`, l. 22–31](../../src/data/dataset.py#L22-L31)) |
| Y a-t-il une fuite de données ? | Risque mesuré : 99 images de validation sur 496 proches du train | `compute_flags` ([`src/data/leakage.py`, l. 99–155](../../src/data/leakage.py#L99-L155)) |
| Pourquoi 0,54 seulement ? | Fissures fines, sources très différentes, 512 × 512. Un léger décalage fait beaucoup baisser l'IoU | [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) |
| Pourquoi pas de validation croisée ? | Splits publiés, images proches, 20 entraînements | [`docs/03_experiences_R1_R4.md`, l. 123](../../docs/03_experiences_R1_R4.md#L123) |
| Quel seuil visiez-vous ? | Le critère était le meilleur mIoU de validation ; aucun niveau minimal n'était fixé, c'est une limite | [`docs/03_experiences_R1_R4.md`, partie 8](../../docs/03_experiences_R1_R4.md) |

### MLOps

| Question | Réponse courte | Fichier |
|---|---|---|
| DVC ou MLflow : pourquoi les deux ? | DVC garde les fichiers et les étapes, MLflow les expériences et le statut du modèle | [`docs/05_dvc_et_mlflow.md`, l. 281](../../docs/05_dvc_et_mlflow.md#L281) |
| Comment reproduire R1 ? | Code, données et réglages sont retrouvables ; un GPU peut donner un résultat légèrement différent | [`params.yaml`](../../params.yaml) |
| Que se passe-t-il si on remplace le modèle en cachette ? | L'empreinte diffère : l'API ne le charge pas | `SegmentationEngine.load` ([`backend/app/inference.py`, l. 220–251](../../backend/app/inference.py#L220-L251)) |
| Pourquoi Prefect ? | Léger, Python, fonctionne sous Windows | [`src/flows/serve.py`](../../src/flows/serve.py) |
| Qu'est-ce qui déclenche un réentraînement ? | Un lot accepté, un drift avec de nouvelles images, ou le 1er du mois : toujours une demande | `refusal` ([`src/flows/retraining.py`, l. 77–85](../../src/flows/retraining.py#L77-L85)) |
| Pourquoi un accord humain ? | Coût GPU, et un drift ne prouve pas une baisse de qualité | [`docs/08_reentrainement.md`](../../docs/08_reentrainement.md) |

### Service et surveillance

| Question | Réponse courte | Fichier |
|---|---|---|
| Combien d'utilisateurs en même temps ? | Non mesuré : aucun test de charge, un seul processus | [`backend/Dockerfile`, l. 59](../../backend/Dockerfile#L59) |
| Où sont les mots de passe ? | Chez Supabase ; l'API ne voit que des jetons signés | [`backend/app/auth.py`](../../backend/app/auth.py) |
| Comment fait-on un retour arrière ? | Automatique si la version n'est pas saine, sinon une commande | `rollback` ([`deploy/deploy.py`, l. 146–153](../../deploy/deploy.py#L146-L153)) |
| Et les données, au retour arrière ? | Elles restent ; la base n'est jamais migrée automatiquement | [`docs/06_deploiement.md`, l. 75](../../docs/06_deploiement.md#L75) |
| Pourquoi un port séparé pour les métriques ? | Pour ne pas les exposer au navigateur | `Monitoring.start_server` ([`backend/app/monitoring.py`, l. 189–202](../../backend/app/monitoring.py#L189-L202)) |
| Comment est choisi le seuil de drift ? | Par essais : avec 200 prédictions, aucun faux drift sur 400 découpages | [`docs/07_monitoring.md`, l. 122](../../docs/07_monitoring.md#L122) |
| Le projet est-il conforme au RGPD ? | Position retirée et journaux anonymes ; visages et plaques non floutés. Pas d'analyse juridique faite | `strip_gps` ([`backend/app/privacy.py`, l. 119–137](../../backend/app/privacy.py#L119-L137)) |

### Organisation

| Question | Réponse courte |
|---|---|
| Qui a fait quoi ? | Répondre avec la répartition réelle. Git ne montre qu'un seul auteur : l'anticiper |
| Pourquoi `main` est-il en retard ? | Le travail final est sur `finalisation/smartmunicipality-ai`, pas encore fusionné |
| Avec un mois de plus ? | Étiqueter de vraies photos, installer un serveur, activer le déploiement, fixer un objectif chiffré |

## Cinq choses à savoir expliquer sans notes

1. L'IoU, avec un dessin de deux ronds qui se croisent.
2. Le trajet d'une photo, du navigateur à la base.
3. La différence entre alias `production` et application en production.
4. Pourquoi R1 et pas R2.
5. Ce qui se passe quand un déploiement échoue.

## Répartition possible à trois

| Personne | Partie | Fichiers à maîtriser |
|---|---|---|
| 1 | données, modèle, DVC, MLflow | `dvc.yaml`, `src/models/`, `src/data/` |
| 2 | API, interface, Docker, déploiement | `backend/app/`, `docker-compose.yml`, `deploy/deploy.py` |
| 3 | Prefect, surveillance, CI | `src/flows/`, `src/monitoring/`, `.github/workflows/` |

## Liste de contrôle

**La veille**

- [ ] Compléter les noms de l'équipe sur la slide 1.
- [ ] Répéter le [parcours](09_parcours_demo_complet.md) en entier, avec un chronomètre.
- [ ] Vérifier la connexion sur <http://localhost:3200/login> avec le compte de démonstration.
- [ ] Choisir 3 ou 4 photos libres de droits, jamais celles du jeu de données.
- [ ] Faire une copie PDF des slides.

**Trente minutes avant**

- [ ] Ordinateur sur secteur, mise en veille désactivée, notifications coupées.
- [ ] `docker ps --filter name=sm-staging` : 5 conteneurs `healthy`.
- [ ] Grafana déjà connecté ; MLflow et Prefect démarrés.
- [ ] Onglets ouverts dans l'ordre, zoom du navigateur à 125 %.
- [ ] Fichiers `.env` fermés dans VS Code.
