# 09 — Démonstration de 10 minutes

Tout se joue sur la pile **staging locale** : aucune production, aucun entraînement.
Support : [slides](presentation/SmartMunicipality-AI.pptx).

## Avant de commencer (la veille)

| À préparer | Commande ou contrôle |
|---|---|
| Staging en service, avec surveillance | `python deploy/deploy.py staging status`, puis <http://localhost:3200> ; sinon [06](06_deploiement.md#déployer-pas-à-pas) |
| Deux versions saines dans l'historique | nécessaire au retour arrière de l'étape 9 |
| Compte Supabase qui se connecte sur <http://localhost:3200> | validée le 14/12/2026 (inspection créée à 09:22 UTC) ; la refaire la veille |
| Mot de passe Grafana (compte `admin`) | `GRAFANA_ADMIN_PASSWORD` dans `deploy/.env.staging` ; se connecter avant, ne pas l'afficher |
| 3 ou 4 photos libres de droits | pas d'images du jeu de données (licence) |

**Terminaux** (PowerShell, environnement activé) :

```powershell
# 1. Prefect, http://127.0.0.1:4200
$env:DO_NOT_TRACK = "1"; $env:PREFECT_SERVER_ANALYTICS_ENABLED = "false"; prefect server start
# 2. Planification
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"; python -m src.flows.serve
# 3. MLflow, http://127.0.0.1:5001 (5000 est pris par le registre Docker)
python -m mlflow ui --backend-store-uri sqlite:///mlflow/mlflow.db --host 127.0.0.1 --port 5001
# 4. Commandes de la démonstration
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"; $env:PUSHGATEWAY_URL = "127.0.0.1:9291"
$env:API_CONTAINER = "sm-staging-backend-1"
$env:EVIDENTLY_PYTHON = ".venv-evidently\Scripts\python.exe"   # facultatif, voir 07
```

**Lot de démonstration** (image synthétique ; changer le nom à chaque répétition, car un lot n'est lu qu'une fois) :

```powershell
$env:LOT = "demo1"
@'
import os
from pathlib import Path
import numpy as np
from PIL import Image
lot = Path("orchestration/incoming", os.environ["LOT"])
for d in ("images", "masks"):
    (lot / "crack500" / d).mkdir(parents=True, exist_ok=True)
mask = np.zeros((64, 64, 3), np.uint8)
mask[:8], mask[20:24] = (0, 255, 0), (255, 0, 0)  # fissure, nid-de-poule
Image.fromarray(np.random.randint(0, 255, (64, 64, 3), np.uint8)).save(lot / "crack500/images/a.png")
Image.fromarray(mask).save(lot / "crack500/masks/a.png")
(lot / "READY").touch()
'@ | python -
```

> Ne jamais approuver une demande née de ce lot : ses images sont du bruit. Après la présentation, retirer
> `orchestration/incoming/<lot>`, `orchestration/processed/<lot>` et `orchestration/reports/ingestion/<lot>.json`.

**Onglets** : application (3200), Swagger (<http://127.0.0.1:8200/docs>), Prefect (4200), MLflow (5001), Grafana (3201),
Prometheus (<http://127.0.0.1:9290/alerts>), GitHub Actions.

## Déroulé

| Temps | Étape | À faire | À dire |
|---|---|---|---|
| 0:00 | **1. Architecture** | Slide « Une boucle complète » | De la donnée à la surveillance, avec une personne avant tout entraînement |
| 1:00 | **2. Ingestion** | Déposer le lot, puis `python -m src.flows.ingestion` | Paires, couleurs, dimensions et doublons contrôlés. Rien n'est écrit dans `data/` |
| 2:00 | **3. Pipeline** | `dvc status`, puis `dvc repro --dry` | Rien n'est relancé : tout est à jour, et l'entraînement est gelé |
| 3:00 | **4. MLflow** | Runs R1–R4, puis le modèle R1 et ses alias | R1 a été choisi sur la validation. Il porte `production` : c'est le modèle servi |
| 4:00 | **5. API et prédiction** | Analyser une photo dans l'application, montrer Swagger | Le même modèle, en ONNX, sur processeur. Sans jeton : 401 |
| 5:30 | **6. Prefect** | Exécution de l'étape 2 et demande `AttenteAutorisation` | Quatre flows planifiés. La demande est automatique, l'entraînement attend une personne |
| 6:15 | **7. Prometheus, Grafana** | Tableau de bord, puis page Alerts | Métriques réelles du staging, 8 alertes. Aucune image ni identité dans les journaux |
| 7:30 | **8. Drift** | `python -m src.flows.drift --log monitoring/drift/exemple_journal.jsonl`, alerte, rapport Evidently | Images assombries exprès : c'est un test, pas un drift de production |
| 8:30 | **9. CI/CD, staging** | Exécution verte sur GitHub Actions, puis `python deploy/deploy.py staging rollback` | CI réelle. CD prêt mais désactivé : ici, le même script, lancé à la main |
| 9:30 | **10. Conclusion** | Dernière slide | Ce qui est démontré, les limites, les décisions à prendre |

**Remettre en état ensuite** :

```powershell
python deploy/deploy.py staging deploy --tag <dernière version>   # après le retour arrière
python -m src.flows.drift                                         # remplace le drift de test, éteint l'alerte
```

## Résultats attendus

| Étape | Ce qui doit s'afficher | Durée mesurée |
|---|---|---|
| 2. Ingestion | `AttenteAutorisation("demande … en attente d'une autorisation explicite")` | 10 s |
| 3. Pipeline | « Data and pipelines are up to date » | 22 s |
| 4. MLflow | `@candidate`, `@production`, `@staging` sur la version 1 | — |
| 5. Prédiction | zones détectées ; sans jeton, réponse 401 | 0,5 à 1 s par image |
| 7. Prometheus | 2 cibles `UP`, 8 règles | — |
| 8. Drift | données en `drift`, puis `DriftDetecte` en rouge | 45 s |
| 9. Retour arrière | version précédente en service | environ 15 s |

> Le journal d'exemple contient 120 prédictions de R1 sur des images de **validation**, dont 60 assombries
> volontairement. Sans `--log`, le flow lit le vrai journal du staging et demande au moins 50 prédictions ; ce journal
> repart de zéro à chaque déploiement.

**Ce qui a été joué, et ce qui ne l'a pas été (14/12/2026).** Les commandes des étapes 2 à 9 ont été enchaînées dans
l'ordre, Prefect démarré : **46 s au total, aucune erreur**, alerte `DriftDetecte` déclenchée puis éteinte. Hors de cet
enchaînement : l'analyse d'une photo et le retour arrière (joués séparément), et l'oral. **À répéter une fois en équipe.**

## Si quelque chose échoue

| Problème | Solution |
|---|---|
| Pas de réseau, ou Supabase inaccessible | captures de [`docs/images/`](images/) et slides |
| L'alerte reste absente | vérifier `PUSHGATEWAY_URL`, puis attendre 30 secondes ; sinon capture [Prometheus](images/prometheus_alertes.png) |
| Prefect ne démarre pas | les flows fonctionnent aussi sans serveur, sans `PREFECT_API_URL` |
| Un conteneur n'est pas sain | `docker ps`, puis `docker logs --tail 50 sm-staging-backend-1` |
| Connexion impossible sur le staging | montrer la prédiction sur l'application habituelle, <http://localhost:3000> (non surveillée) |

## Questions probables

| Question | Réponse courte |
|---|---|
| Pourquoi R1 alors que R2 est devant au test ? | Le test ne sert pas à choisir, et l'écart n'est pas établi (p = 0,66) |
| Pourquoi pas de validation croisée ? | [Splits fixes publiés, fuites entre images proches, 20 entraînements](03_experiences_R1_R4.md#validation-croisée) |
| Pourquoi le réentraînement n'est-il pas entièrement automatique ? | Coût GPU, et un drift ne prouve pas une baisse de qualité |
| Le mIoU est-il suivi en production ? | Non : il faut des photos étiquetées. On suit le drift, les résultats par classe et la latence |
| La surveillance est-elle active en production ? | Non : elle l'est sur le staging local, avec des images de validation ([état réel](07_monitoring.md#état-réel-14122026)) |
| Le déploiement automatique est-il actif ? | Non : il faut un runner, des réglages GitHub et `cd.yml` sur `main`. Le même script a été testé en local |
| Que change l'alias `production` ? | Il désigne le modèle choisi. L'API charge son fichier ONNX et vérifie son empreinte ; elle ne lit pas MLflow |
| Un modèle défaillant peut-il être déployé ? | Il a été essayé : version refusée, la précédente est revenue seule en 2 min 21 |
