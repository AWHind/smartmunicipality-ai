# 04 — Dictionnaire des commandes et des réglages

Les fichiers eux-mêmes sont décrits dans [08 — Carte du dépôt](08_carte_complete_repository.md). Ici : quoi taper, quoi
ne jamais taper, et où changer un réglage.

## Avant tout (PowerShell)

```powershell
cd "$HOME\Desktop\projet deep"
.\.venv\Scripts\Activate.ps1
python --version     # attendu : Python 3.13.x
```

Si `Activate.ps1` est bloqué, préfixer les commandes : `.\.venv\Scripts\python.exe …`.

## Commandes sûres : elles ne font que lire

« Vérifiée » : lancée pendant cet audit.

| Commande | Ce qu'elle montre | Vérifiée |
|---|---|---|
| `git log --oneline -10` | derniers commits | oui |
| `git status --short` | fichiers modifiés | oui |
| `dvc dag` | les quatre étapes et leurs liens (5 s) | oui |
| `dvc status` | écarts avec `dvc.lock` (8 à 22 s) ; les avertissements « frozen » sont normaux | oui |
| `dvc repro --dry` | ce qui serait relancé, sans rien lancer | oui |
| `python -m src.models.promote status` | alias de R1 | oui |
| `python deploy/deploy.py staging status` | historique des versions saines ; la dernière est en service | oui |
| `docker ps --filter name=sm-staging` | état des 5 conteneurs | équivalent |
| `docker logs --tail 20 sm-staging-backend-1` | journaux JSON, sans donnée personnelle | oui |
| `curl.exe http://127.0.0.1:8200/health` | modèle chargé, version | oui |
| `curl.exe -i -X POST http://127.0.0.1:8200/predict` | refus 401 sans jeton (ajoute une ligne d'erreur au journal) | oui |

## Commandes qui écrivent seulement un résultat temporaire

| Commande | Effet |
|---|---|
| `python -m src.monitoring.drift --log monitoring/drift/exemple_journal.jsonl --reference monitoring/drift/reference.csv --out "$env:TEMP\drift_demo.json"` | calcule un drift de démonstration en 3 s ; n'envoie rien à Grafana. Résultat vérifié : `data_drift : drift`, `prediction_drift : warning` |
| `python -m pytest -q -rs` | tests ML dans des dossiers temporaires, environ 11 min, aucun entraînement |
| `python -m src.flows.pipeline --check-only` | contrôle du pipeline ; écrit un petit rapport dans `orchestration/` |

## Démarrer une interface

| Interface | Commande | Adresse |
|---|---|---|
| MLflow | `python -m mlflow ui --backend-store-uri sqlite:///mlflow/mlflow.db --host 127.0.0.1 --port 5001` | http://127.0.0.1:5001 |
| Prefect, terminal 1 | `$env:DO_NOT_TRACK="1"; $env:PREFECT_SERVER_ANALYTICS_ENABLED="false"; prefect server start` | http://127.0.0.1:4200 |
| Prefect, terminal 2 | `$env:PREFECT_API_URL="http://127.0.0.1:4200/api"; python -m src.flows.serve` | — |

Pendant l'audit, MLflow répondait déjà sur 5001 ; Prefect était éteint. Arrêt : `Ctrl+C`.

## Commandes qui changent l'état : à ne lancer que volontairement

| Commande | Pourquoi faire attention |
|---|---|
| `python deploy/deploy.py staging deploy --tag …` | recrée les conteneurs, journal et compteurs repartent de zéro |
| `python deploy/deploy.py staging rollback` | change la version en service ; redéployer ensuite |
| `python -m src.flows.drift` avec `PUSHGATEWAY_URL` | modifie Grafana et peut déclencher une alerte |
| `python -m src.flows.ingestion` | marque les lots comme traités et peut créer une demande |
| `dvc repro` sans `--dry` | peut réécrire les résultats d'évaluation et d'export |
| `python -m src.models.promote … --apply` | déplace l'alias `production` |

## Commandes interdites en soutenance

| Commande | Conséquence |
|---|---|
| `python -m src.models.train`, `python -m src.models.run_all` | **entraînement réel**, sans demande d'accord |
| `ALLOW_TRAINING=1`, `--approve <id>` | autorise un entraînement |
| `python -m src.models.test` | test final à usage unique ; un garde-fou refuse une seconde fois |
| `dvc push`, `dvc gc` | modifie ou efface le stockage distant |
| `docker compose down -v` | **supprime la base et les images enregistrées** |
| `docker system prune` | supprime des images nécessaires au retour arrière |
| `git push --force`, `git reset --hard` | perte d'historique ou de travail |

## Où changer un réglage

| Réglage | Fichier et lignes |
|---|---|
| Époques, taille de lot, taux d'apprentissage | `train` ([`params.yaml`, l. 17–26](../../params.yaml#L17-L26)) |
| Réseau | `model` ([`params.yaml`, l. 13–16](../../params.yaml#L13-L16)) |
| Classes et couleurs des masques | [`configs/dataset.yaml`](../../configs/dataset.yaml) |
| Modèle servi et son empreinte | `VARIANTS` ([`backend/app/config.py`, l. 26–35](../../backend/app/config.py#L26-L35)) |
| Taille maximale d'un envoi | variable `MAX_UPLOAD_MB`, 15 par défaut |
| Seuils du drift | `WINDOW` ([`src/monitoring/drift.py`, l. 29](../../src/monitoring/drift.py#L29)) et lignes suivantes |
| Seuils des alertes | [`monitoring/prometheus/alerts.yml`](../../monitoring/prometheus/alerts.yml) |
| Horaires des flows | `SCHEDULES` ([`src/flows/serve.py`, l. 16–21](../../src/flows/serve.py#L16-L21)) |
| Seuils de sévérité | `CRITICAL_POTHOLE_RATIO` ([`backend/app/severity.py`, l. 27](../../backend/app/severity.py#L27)) et lignes suivantes |
| Ports du staging | [`deploy/staging.env.example`](../../deploy/staging.env.example) (modèle, sans secret) |

> Ne rien changer la veille de la soutenance : modifier `params.yaml` ferait échouer l'évaluation, volontairement.

## Variables d'environnement

Les noms et leur rôle sont dans [`backend/README.md`, l. 48](../../backend/README.md#L48) et [`.env.example`](../../.env.example). Les **valeurs**
restent dans `.env` et `deploy/.env.staging`, ignorés par Git : ne jamais ouvrir ces fichiers à l'écran.

## Ports

| Port | Service | Pile |
|---|---|---|
| 3200, 8200 | application, API | staging |
| 3201, 9290, 9291 | Grafana, Prometheus, Pushgateway | staging |
| 3000, 8000 | application habituelle, API | `smartmunicipality`, non surveillée |
| 3100, 8100 | pile de test | `smartmunicipality-test` |
| 5000 | registre Docker | `sm-registry` |
| 5001 | MLflow | à démarrer |
| 4200 | Prefect | à démarrer |
