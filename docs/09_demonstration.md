# 09 — Démonstration de 10 minutes

Scénario du Cahier des Charges : ingestion → entraînement → déploiement → prédiction → monitoring.
Support : [slides](presentation/SmartMunicipality-AI.pptx).

## Avant de commencer (la veille)

| À préparer | Commande |
|---|---|
| `.env` avec `GRAFANA_ADMIN_PASSWORD` | voir [07](07_monitoring.md#mise-en-service) |
| Application et surveillance | `docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build -d` |
| Registre, versions `v1` et `v2` publiées, `v1` en staging et en production | [06](06_deploiement.md#déployer-pas-à-pas) |
| Un compte dans l'application, 3 ou 4 photos libres de droits | pas d'images du jeu de données (licence) |

Pour que la démonstration et les piles staging / production cohabitent, garder pour `.env.production` d'autres
ports que 3000 et 8000.

**Terminaux** (PowerShell, environnement activé) :

```powershell
# 1. Prefect, http://127.0.0.1:4200
$env:DO_NOT_TRACK = "1"; $env:PREFECT_SERVER_ANALYTICS_ENABLED = "false"; prefect server start
# 2. Planification
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"; python -m src.flows.serve
# 3. MLflow, http://127.0.0.1:5000
python -m mlflow ui --backend-store-uri sqlite:///mlflow/mlflow.db --host 127.0.0.1 --port 5000
# 4. Commandes de la démonstration
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"; $env:PUSHGATEWAY_URL = "127.0.0.1:9091"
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

**Onglets** : application, Prefect, MLflow, Grafana, Prometheus (`/alerts`), GitHub Actions.

## Déroulé

| Temps | Étape | À faire | À dire |
|---|---|---|---|
| 0:00 | **Ingestion** | Déposer le lot de démonstration, puis `python -m src.flows.ingestion`. Ouvrir le flow dans Prefect | Le lot est contrôlé : paires, couleurs, dimensions, doublons. Rien n'est écrit dans `data/` |
| 2:00 | **Entraînement** | Montrer la demande `AttenteAutorisation`, les runs R1–R4 dans MLflow, puis `dvc status` et `dvc repro --dry` | La demande est automatique, l'entraînement attend une personne. R1 a été choisi sur la validation |
| 4:00 | **Déploiement** | `python deploy/deploy.py staging deploy --tag v2`, la même commande en production, puis `python deploy/deploy.py production rollback` | Staging d'abord, obligatoirement. 15 secondes par étape |
| 6:00 | **Prédiction** | Analyser une photo dans l'application, montrer Swagger (`/docs`) | Le même modèle, en ONNX, sur processeur : environ une demi-seconde |
| 8:00 | **Monitoring** | Grafana, puis `python -m src.flows.drift --log monitoring/drift/exemple_journal.jsonl`, page Alerts de Prometheus, rapport Evidently | Pas d'image ni d'identité dans les journaux. Un drift crée une demande, pas un entraînement |
| 9:30 | **Conclusion** | Dernière slide | Ce qui est démontré, les limites, les décisions à prendre |

## Résultats attendus

| Étape | Ce qui doit s'afficher | Durée mesurée |
|---|---|---|
| Ingestion | `AttenteAutorisation("demande … en attente d'une autorisation explicite")` | 10 s |
| Entraînement | « Stages à relancer : aucun », puis « Data and pipelines are up to date » | 22 s |
| Déploiement | « v2 en service », deux fois, puis « retour à v1 » | environ 15 s par commande |
| Prédiction | zones détectées ; sans jeton, réponse 401 | 0,5 à 0,8 s par image |
| Monitoring | `data_drift : drift`, puis l'alerte `DriftDetecte` en rouge | 45 s |

> Le journal d'exemple contient 120 prédictions de R1 sur des images de **validation**, dont 60 assombries
> volontairement. Le dire : c'est un test de sensibilité, pas un drift observé en production. Sans `--log`, le flow
> lit le vrai journal de l'application et demande au moins 50 prédictions.

**Répétition du 14/12/2026.** Les cinq étapes ont été enchaînées sans interruption en 3 min 43 (temps machine), dans
des piles isolées : registre local, staging, production surveillée, Prefect. Non couverts par cette répétition : la
navigation dans l'application, une connexion Supabase réelle (jetons signés par un faux fournisseur local) et la
présentation orale. **À répéter une fois en équipe, avec l'application.**

## Si quelque chose échoue

| Problème | Solution |
|---|---|
| Pas de réseau, ou Supabase inaccessible | captures de [`docs/images/`](images/) et slides |
| L'alerte reste absente | vérifier `PUSHGATEWAY_URL`, puis attendre 30 secondes ; sinon capture [Prometheus](images/prometheus_alertes.png) |
| Prefect ne démarre pas | les flows fonctionnent aussi sans serveur, sans `PREFECT_API_URL` |
| Un conteneur n'est pas sain | `docker compose ps`, puis `docker compose logs --tail 50 backend` |

## Questions probables

| Question | Réponse courte |
|---|---|
| Pourquoi R1 alors que R2 est devant au test ? | Le test ne sert pas à choisir, et l'écart n'est pas établi (p = 0,66) |
| Pourquoi pas de validation croisée ? | [Splits fixes publiés, fuites entre images proches, 20 entraînements](03_experiences_R1_R4.md#validation-croisée) |
| Pourquoi le réentraînement n'est-il pas entièrement automatique ? | Coût GPU, et un drift ne prouve pas une baisse de qualité |
| Le mIoU est-il suivi en production ? | Non : il faut des photos étiquetées. On suit le drift, les résultats par classe et la latence |
| La surveillance est-elle active en production ? | Seulement si elle a été mise en service avant la démonstration ; sinon, dire qu'elle a été validée sur une pile isolée ([état réel](07_monitoring.md#état-réel-14122026)) |
| Le déploiement automatique est-il actif ? | Le workflow est prêt mais désactivé ; le même script a été testé en local |
