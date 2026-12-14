# 07 — Monitoring et drift

```mermaid
flowchart LR
  A["API FastAPI"] -->|"port interne 9100"| P["Prometheus<br/>8 alertes"]
  A -->|"journal JSON"| D["Flow drift (Prefect)<br/>chaque jour"]
  R[("Référence<br/>496 images de validation")] --> D
  D --> G["Pushgateway"] --> P
  P --> F["Grafana<br/>tableau de bord"]
  D -->|"drift"| Q["Demande de<br/>réentraînement"]
```

## État réel (14/12/2026)

| Élément | Validé par | Staging local | Application du port 3000 |
|---|---|---|---|
| Journaux JSON et métriques de l'API | tests de l'API | **actif** | non |
| Prometheus, 8 alertes | `promtool` | **actif** : 2 cibles lues, 8 règles saines | non |
| Grafana, tableau de bord | `check_monitoring.py` | **actif** : 27 requêtes sur 27 renvoient des données | non |
| Drift des données et des prédictions | tests, 400 découpages | **essayé**, images de validation | non |

> ⚠️ **Le staging est une pile locale, pas une production.** Son trafic vient d'images de validation envoyées par un
> compte de test. L'application du port 3000 (`smartmunicipality`) n'est **pas** surveillée : son image date du
> 26/11/2026, avant ce code. La commande ci-dessous l'activerait, en recréant le conteneur de l'API.

Pour surveiller une pile staging, mettre `MONITORING=1` dans `deploy/.env.staging` (voir
[06](06_deploiement.md#déployer-pas-à-pas)). Avec les ports utilisés ici : Grafana sur <http://127.0.0.1:3201>,
Prometheus sur <http://127.0.0.1:9290/alerts>.

## Mise en service

```bash
# .env : choisir GRAFANA_ADMIN_PASSWORD (obligatoire)
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build -d
```

| Interface | Adresse (poste local uniquement) |
|---|---|
| Grafana, tableau « SmartMunicipality-AI » | <http://127.0.0.1:3001> (compte `admin`) |
| Prometheus, page Alerts | <http://127.0.0.1:9090/alerts> |

**Avant d'activer sur l'application en cours** : noter la version de l'image (`docker compose images`), vérifier que
les ports 3001, 9090 et 9091 sont libres (modifiables dans `.env`) et choisir un moment sans utilisateur. Pour revenir
en arrière : `docker compose -f docker-compose.yml up -d --remove-orphans`, sans `-v`, qui effacerait les données.

Cette commande recrée le conteneur de l'API (courte coupure) ; les données du volume `sm_data` restent. Les
métriques ne sont jamais servies par l'API elle-même : `/metrics` y répond 404.

![Tableau de bord Grafana du staging local, 14/12/2026](images/grafana.png)

## Ce qui est surveillé

| Domaine | Mesures |
|---|---|
| Service | requêtes, erreurs par code, latence médiane et p95 |
| Modèle | chargé ou non, version, prédictions, durée par étape |
| Résultats | zones, surface et confiance par classe |
| Drift | écart entre les dernières prédictions et la référence |

Les journaux JSON ne contiennent ni image, ni nom de fichier, ni position, ni identité (voir
[`backend/README.md`](../backend/README.md)).

## Alertes

Définies dans [`alerts.yml`](../monitoring/prometheus/alerts.yml), testées par
[`alerts_test.yml`](../monitoring/prometheus/alerts_test.yml). **Les seuils sont indicatifs** : le Cahier des
Charges n'en fixe aucun.

| Alerte | Condition | Que faire |
|---|---|---|
| `ApiInjoignable` | métriques illisibles depuis 2 min | `docker compose ps`, puis journaux de `backend` |
| `ModeleNonCharge` | modèle absent depuis 2 min | vérifier `/health` (`load_error`) et l'empreinte du modèle ; sinon rollback |
| `ErreursInferenceRepetees` | 3 erreurs 500 en 10 min | journal `error` (champ `exception`) ; rollback si cela suit un déploiement |
| `TauxErreursEleve` | plus de 5 % de 5xx sur 5 min, dès 10 requêtes | idem |
| `LatenceInferenceElevee` | p95 supérieur à 2 s sur 10 min, dès 5 requêtes | charge du poste, taille des images |
| `AucunePrediction` | aucune analyse en 24 h | absence d'usage, ou parcours d'envoi cassé |
| `DriftDetecte` | la moitié des mesures d'un groupe s'écartent | voir ci-dessous |
| `DriftNonVerifie` | aucun contrôle depuis 2 jours | relancer `python -m src.flows.serve` |

Aucune notification n'est envoyée (ni e-mail, ni messagerie) : les alertes se lisent dans Prometheus et Grafana.

## Drift

`src/flows/drift.py` compare les 200 dernières prédictions du journal de l'API aux mêmes mesures prises sur les
496 images de **validation** ([`reference.csv`](../monitoring/drift/reference.csv), produit par
`src/monitoring/reference.py` avec le code et le modèle de l'API).

| Groupe | Mesures |
|---|---|
| Données | luminosité, contraste, taille, proportions |
| Prédictions, par classe | surface, nombre de zones, confiance |

Une mesure dérive si le test de Kolmogorov-Smirnov est significatif (0,05 divisé par le nombre de mesures) **et**
si l'écart D atteint 0,2. Une mesure en drift donne un **avertissement** ; la moitié du groupe, un **drift**. Il
faut au moins 50 prédictions. Les autres versions du modèle sont écartées de la comparaison.

```powershell
$env:PUSHGATEWAY_URL = "127.0.0.1:9091"
$env:API_CONTAINER = "sm-staging-backend-1"   # défaut : smartmunicipality-backend-1
python -m src.flows.drift                 # journal de ce conteneur, 50 prédictions au minimum
python -m src.flows.drift --log api.log   # journal enregistré
# exemple fourni, images de validation dont la moitié assombries : monitoring/drift/exemple_journal.jsonl
```

Rapport : `orchestration/reports/drift/latest.json`.

**Rapport visuel Evidently** (facultatif). Evidently 0.7.23 ne fonctionne pas avec pandas 3, utilisé par le projet :
il s'installe dans un environnement séparé.

```powershell
python -m venv .venv-evidently
.venv-evidently\Scripts\python -m pip install -r requirements-evidently.txt
$env:EVIDENTLY_PYTHON = ".venv-evidently\Scripts\python.exe"
python -m src.flows.drift                 # ajoute orchestration/reports/drift/latest.html
```

Il illustre le verdict, il ne le décide pas : s'il échoue, l'alerte part quand même. Ses seuils sont un peu
différents (p < 0,05 par mesure, sans seuil sur l'écart D) ; il peut donc signaler plus de mesures.

![Rapport Evidently sur les 120 prédictions de l'essai](images/evidently.png)

### Résultats mesurés (14/12/2026, modèle R1)

| Images (60 par scénario) | Données | Prédictions |
|---|---|---|
| Inchangées | stable | stable |
| Nuit (luminosité × 0,3) | **drift** | **drift** |
| Flou fort | avertissement | **drift** |
| Surexposées (× 2) | avertissement | avertissement |

Fausses alertes, sur 400 découpages aléatoires de la validation :

| Prédictions comparées | Avertissement ou plus | Drift |
|---|---|---|
| 60 | 4 % | 0,5 % |
| 100 | 3 % | 0 % |
| 200 (défaut) | 0,5 % | 0 % |

> ⚠️ **Limites**
>
> - Ces essais utilisent des images de **validation**, dégradées artificiellement. Aucune vraie photo de
>   production n'a encore été évaluée.
> - Le jeu de référence vient de bancs de mesure et de caméras embarquées : de vraies photos de téléphone
>   pourront déclencher un drift dès le départ. Ce serait un constat utile, pas une erreur.
> - Sans vérité terrain, un drift ne prouve pas une baisse de qualité. Le mIoU ne peut pas être suivi en
>   production tant que des photos reçues ne sont pas étiquetées.
> - Le journal est celui du conteneur en cours : il repart de zéro quand le conteneur est recréé.

### Que faire en cas de drift

1. Ouvrir le rapport et repérer les mesures concernées (luminosité, flou, nouvelle caméra…).
2. Regarder les inspections récentes dans l'application : les zones détectées sont-elles plausibles ?
3. Si la qualité baisse, étiqueter des images récentes et suivre [08 — Réentraînement](08_reentrainement.md).

## Performance du modèle

| Mesure (R1, ONNX FP32) | Valeur | Source |
|---|---|---|
| mIoU hors fond, validation (496 images) | 0,5412 | `reports/pipeline/metrics.json` |
| mIoU hors fond, test (504 images) | 0,5323 [0,5140 ; 0,5512] | `reports/final_test/report.md` |
| IoU fissure / nid-de-poule, test | 0,5044 / 0,5602 | idem |
| Latence médiane de `/predict`, conteneur, CPU i7-1255U | 0,47 s | essai du 14/12/2026, 60 images |
| p95 estimé dans Grafana | environ 0,9 s | idem |
| Mémoire de l'API | environ 540 Mo | idem |

## Vérifications du 14/12/2026

**Staging local**, version `03ae31f`. Requêtes envoyées par le relais du frontend, jetons signés
par un fournisseur d'identité de test :

| Contrôle | Résultat |
|---|---|
| 120 images de validation, 4 fichiers invalides | 120 réponses 200, 4 réponses 400 ; mêmes nombres dans Prometheus |
| Latence vue par le client | médiane 0,61 s, p95 1,01 s |
| Sans jeton ; Grafana sans mot de passe | 401 ; 401 |
| `/metrics` depuis l'extérieur | 404 |
| Journaux JSON | 120 prédictions ; aucun nom de fichier, jeton ni position |
| Drift sur ce journal | données et prédictions **stables** (écart maximal 0,097) |
| Drift sur le journal d'exemple, 60 images assombries | données en **drift** ; alerte `DriftDetecte` déclenchée, puis éteinte après un contrôle normal |

Le résultat « stable » était attendu : la référence vient des mêmes images de validation. Il prouve que la chaîne
fonctionne, pas que le modèle est fiable sur de vraies photos.

**Pile isolée**, essai précédent, supprimée ensuite :

- 4 services sains, 2 cibles lues, 8 règles chargées ; Grafana refuse l'accès sans mot de passe ;
- 120 prédictions réelles de R1 et 4 images invalides, comptées exactement ;
- nom de fichier envoyé, adresses IP et jetons absents des journaux ;
- trois pannes provoquées, trois alertes déclenchées : `DriftDetecte`, `ModeleNonCharge`, `ApiInjoignable` ;
- un drift détecté avec `ALLOW_TRAINING=1` n'a lancé **aucun** entraînement.

Les autres alertes sont validées par `promtool` sur des séries simulées.
