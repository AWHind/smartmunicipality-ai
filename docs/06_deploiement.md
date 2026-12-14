# 06 — Déploiement, registre et retour arrière

```mermaid
flowchart LR
  G["push sur main"] --> CI["CI réussie"] --> B["Build<br/>API + frontend"] --> R[("Registre<br/>GHCR ou local")]
  R --> S["Staging<br/>sm-staging"] -->|"saine"| A{"Approbation<br/>humaine"} --> P["Production<br/>sm-production"]
  S -->|"non saine"| S0["Version<br/>précédente"]
  P -->|"non saine"| P0["Version<br/>précédente"]
```

## Environnements

| Environnement | Rôle | Lancement | Configuration |
|---|---|---|---|
| **dev** | développement | API et frontend en local ([README](../README.md#démarrage-local)), `APP_ENV=development` | variables du terminal, `.env.local` |
| **staging** | valider une version | `deploy/deploy.py staging`, pile `sm-staging` | `deploy/.env.staging` |
| **production** | servir les utilisateurs | `deploy/deploy.py production`, pile `sm-production` | `deploy/.env.production` |

Staging et production utilisent les mêmes images et les mêmes règles de sécurité (`APP_ENV=production` :
authentification obligatoire). Ports, volumes et réseaux sont distincts.

> La pile lancée par `docker compose up` (projet `smartmunicipality`) est indépendante de ces deux piles.
> Elle occupe les ports 3000 et 8000, proposés aussi pour la production : en changer, ou arrêter l'une des deux.

## Déployer pas à pas

**Prérequis** : Docker avec Compose 2.24 ou plus, un projet Supabase, l'accès au remote DVC des modèles.

**1. Récupérer le modèle servi**

```bash
dvc pull models/onnx/R1_unet_resnet34_shapefix.onnx.dvc
```

**2. Choisir un registre.** Soit GHCR (`ghcr.io/<propriétaire>`, après `docker login ghcr.io`), soit un registre
local :

```bash
docker run -d --name registry -p 127.0.0.1:5000:5000 -v registry_data:/var/lib/registry registry:3.1.4
```

**3. Configurer les environnements**

```bash
cp deploy/staging.env.example deploy/.env.staging          # puis compléter
cp deploy/production.env.example deploy/.env.production
```

**4. Construire et publier une version.** L'étiquette est le commit, jamais `latest` :

```bash
REGISTRY=localhost:5000; TAG=$(git rev-parse --short HEAD)
docker build -f backend/Dockerfile -t $REGISTRY/smartmunicipality-backend:$TAG .
docker build -t $REGISTRY/smartmunicipality-frontend:$TAG \
  --build-arg NEXT_PUBLIC_API_BASE_URL=/api/backend --build-arg BACKEND_INTERNAL_URL=http://backend:8000 \
  --build-arg NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co \
  --build-arg NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<clé publishable> frontend/smartmunicipality-ai-redesign
docker push $REGISTRY/smartmunicipality-backend:$TAG && docker push $REGISTRY/smartmunicipality-frontend:$TAG
```

> Écrire les deux valeurs Supabase **sans guillemets** : Compose retire ceux d'un fichier `.env`, pas `--build-arg`.
> Avec eux, le frontend ne devient pas sain (« Invalid supabaseUrl ») et la version est refusée.

**5. Déployer en staging, vérifier, puis en production**

```bash
python deploy/deploy.py staging deploy --tag $TAG
python deploy/deploy.py production deploy --tag $TAG   # refusé si $TAG n'est pas la version saine en staging
python deploy/deploy.py production status
```

Une version n'est retenue que si les conteneurs sont sains, le modèle chargé, le frontend relié à l'API,
`/predict` protégé et les métriques invisibles de l'extérieur.

## Retour arrière

| Cas | Action |
|---|---|
| La nouvelle version n'est pas saine | **automatique** : la version précédente est relancée, code de sortie 1 |
| Un problème apparaît plus tard | `python deploy/deploy.py production rollback` |
| Le modèle est en cause | idem (le modèle est dans l'image), puis `python -m src.models.promote rollback --apply` |

> Seules les images reviennent en arrière, **pas les données** : l'API ne migre jamais la base. Sauvegarder le
> volume `sm-production_sm_data` avant un changement de schéma.

> Il y a une courte coupure à chaque déploiement (recréation des conteneurs) : pas de déploiement *blue-green*.

## Automatisation (GitHub Actions)

[`cd.yml`](../.github/workflows/cd.yml) publie les images dans GHCR depuis les machines de GitHub, les retélécharge
pour les contrôler avec le vrai modèle, puis déploie depuis un runner installé sur le serveur.

| Déclencheur | Publication et contrôle | Staging | Production |
|---|---|---|---|
| CI réussie sur `main` | oui | oui | non |
| push sur `cd/**` (essai avant fusion) | oui | oui | non |
| *Run workflow* sur `main` | oui | oui | seulement si `production` est choisi |
| *Run workflow*, `rollback-production` | non | non | version saine précédente |

> La production ne part jamais d'un push : le lancement manuel est l'accord humain. Sur un dépôt privé, GitHub ne
> propose pas d'approbation obligatoire sans offre payante ; ce choix n'en dépend pas.

### 1. Publier le modèle (une fois par modèle)

GitHub n'atteint pas le remote DVC : le fichier ONNX servi est placé dans un paquet GHCR **privé**. Son empreinte est
comparée à celle de `backend/app/config.py` à chaque construction.

```bash
docker login ghcr.io -u AWHind          # jeton GitHub « classic », droit write:packages
IMAGE=ghcr.io/awhind/smartmunicipality-model:125c50eeb2cf
docker build -f deploy/model.Dockerfile -t $IMAGE \
  --label org.opencontainers.image.source=https://github.com/AWHind/smartmunicipality-ai .
docker push $IMAGE
```

### 2. Variables du dépôt

*Settings → Secrets and variables → Actions → Variables*. Aucun secret : `GITHUB_TOKEN` suffit.

| Variable | Valeur |
|---|---|
| `CD_ENABLED` | `true` pour publier |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | valeurs publiques, sans guillemets ; jamais la clé secrète |
| `DEPLOY_ENABLED` | `true` quand le runner du serveur est en ligne |
| `DEPLOY_CONFIG_DIR` | dossier des fichiers `.env.*` sur le serveur, par exemple `/srv/smartmunicipality` |

Après la première publication, vérifier dans *Packages* que les trois paquets sont **privés** : deux contiennent le modèle.

### 3. Préparer le serveur

Ubuntu 24.04, processeur x86-64, 4 Go de mémoire, 40 Go de disque ou plus. Chez l'hébergeur, ouvrir les ports 22, 80 et
443 seulement.

```bash
scp deploy/server-setup.sh deploy/*.env.example <serveur>:
ssh <serveur> sudo bash server-setup.sh       # Docker, pare-feu, SSH par clé, utilisateur « runner »
```

### 4. Configurer et brancher le serveur

Placer les deux modèles dans `/srv/smartmunicipality` sous les noms `.env.staging` et `.env.production` (propriétaire
`runner`, droits 600), puis les compléter. En production :

| Réglage | Valeur |
|---|---|
| `REGISTRY` | `ghcr.io/awhind` |
| `DOMAIN` | domaine pointant vers le serveur, ou `<adresse IP>.sslip.io` |
| `PUBLIC_FRONTEND_ORIGIN` | `https://<DOMAIN>` |
| `MONITORING`, `GRAFANA_ADMIN_PASSWORD` | `1`, mot de passe long créé sur le serveur |

Installer le runner sous l'utilisateur `runner`, étiquette `smartmunicipality` : GitHub donne les commandes dans
*Settings → Actions → Runners → New self-hosted runner*. Dans Supabase, ajouter `https://<DOMAIN>` aux URL autorisées.

### 5. Utiliser la production

| Besoin | Moyen |
|---|---|
| Application | `https://<DOMAIN>` ; certificat obtenu et renouvelé par Caddy |
| Grafana, Prometheus | `ssh -L 3001:127.0.0.1:3001 -L 9090:127.0.0.1:9090 <serveur>`, puis <http://localhost:3001> |
| Drift | [`drift.yml`](../.github/workflows/drift.yml), chaque jour sur le serveur, une fois sur `main` |
| Sauvegarde | automatique avant chaque version, dans `backups/production/` |
| Retour arrière | *Run workflow*, `rollback-production` |

Commandes de contrôle, sur le serveur :

```bash
curl -s https://<DOMAIN>/api/backend/health                     # modèle chargé, version
docker ps --filter name=sm-production                           # état des conteneurs
curl -s http://127.0.0.1:9090/api/v1/targets | grep -o '"health":"[a-z]*"'   # cibles de Prometheus
sudo ls -l /srv/smartmunicipality/backups/production            # sauvegardes
sudo cat /srv/smartmunicipality/state/production.json           # versions saines ; la dernière est en service
```

> Les sauvegardes restent sur le serveur : en copier une ailleurs régulièrement. Elles contiennent les photos des usagers.

### Ce que la production surveille

| Sujet | Mesures | Tableau Grafana |
|---|---|---|
| Serveur | processeur, mémoire, disque | *Serveur* |
| Site public | disponibilité, temps de réponse, certificat, par l'adresse HTTPS | *Serveur* |
| API | requêtes, erreurs, latence | *SmartMunicipality-AI* |
| Modèle | prédictions, erreurs, durée d'inférence | *SmartMunicipality-AI* |
| Drift | données et prédictions, à partir de 50 analyses | *SmartMunicipality-AI* |

Chaque pile a son propre Prometheus et son propre Grafana : staging et production ne se mélangent pas. Le tableau
*Serveur* affiche le nom de l'environnement. Douze alertes en production : les huit habituelles, plus site inaccessible,
certificat bientôt expiré, disque presque plein et mémoire faible ([`alerts.yml`](../monitoring/server/alerts.yml)).

### Présenter le CD et la surveillance

| Étape | À dire | À ouvrir |
|---|---|---|
| 1. Déclenchement | Un commit validé par la CI lance le CD | [`cd.yml`](../.github/workflows/cd.yml), puis l'onglet *Actions* |
| 2. Construction | GitHub récupère le modèle, vérifie son empreinte et construit deux images | job *Construire et publier les images* |
| 3. Publication | Chaque image porte le commit, une version lisible et une empreinte unique | onglet *Packages* |
| 4. Contrôle | Une machine neuve retélécharge les images et les teste avec le vrai modèle | job *Retélécharger et contrôler les images* |
| 5. Staging | Le serveur installe la version ; en cas d'échec, l'ancienne revient | [`deploy.py`](../deploy/deploy.py), fonction `deploy` |
| 6. Production | Une personne la lance ; les données sont sauvegardées avant | *Run workflow*, fonction `backup` |
| 7. HTTPS | Caddy est la seule porte d'entrée et gère le certificat | [`Caddyfile`](../deploy/Caddyfile), [`docker-compose.https.yml`](../docker-compose.https.yml) |
| 8. Surveillance | Prometheus mesure, Grafana affiche, les alertes préviennent | [`docker-compose.server.yml`](../docker-compose.server.yml), tableaux Grafana |
| 9. CT | Un drift ou un nouveau lot crée une **demande** ; une personne autorise l'entraînement | [`retraining.py`](../src/flows/retraining.py), [08](08_reentrainement.md) |

> Essai du 14/12/2026 dans une pile locale temporaire, avec un certificat local : HTTPS contrôlé, archive relue, nouvelle
> version en 15 s, retour arrière en 16 s, 5 cibles Prometheus lues, alerte `SiteInaccessible` déclenchée. **Aucun serveur n'est encore en service.**

### CI : résultats du 14/12/2026

**Sur GitHub** : [exécution 49244992894](https://github.com/AWHind/smartmunicipality-ai/actions/runs/49244992894),
commit `03ae31f`, branche `finalisation/smartmunicipality-ai` : **7 jobs réussis sur 7**.

| Job | Réussis | Ignorés, et pourquoi |
|---|---|---|
| `ml` | 123 | 4 : PyJWT absent, checkpoint absent, 2 entraînements réels toujours exclus |
| `backend` | 243 | 10 : modèle et données absents de GitHub |
| `frontend` | 144, build compris | 5 |
| `docker` | 14 contrôles sur 14, avec un modèle **factice** | — |
| `compose` | invariants, 8 règles d'alerte | — |

L'inférence réelle n'est donc **pas** testée sur GitHub. Elle l'est en local : 253 tests de l'API sur 253.

**Rejoué en local** avant le push :

| Job | Rejoué | Résultat |
|---|---|---|
| `ml` | conteneur Linux | 123 réussis, 4 ignorés ; Black et Flake8 conformes |
| `backend` | conteneur Linux | 243 réussis, 10 ignorés (modèle et données absents, comme sur GitHub) |
| `frontend` | poste Windows | ESLint et TypeScript sans erreur, 145 réussis, 4 ignorés ; `npm ci` et build non rejoués |
| `compose` | poste Windows, `promtool` en conteneur | invariants respectés, 8 alertes valides |
| `docker` | test de fumée seulement, images déjà construites et vrai modèle R1 | 14 contrôles sur 14 |

Syntaxe des deux workflows vérifiée avec `actionlint`.

## Essais locaux du 14/12/2026

### Staging en place

Pile `sm-staging`, images lues dans un registre local (`localhost:5000`), surveillance active. Aucune production.

| Action | Résultat | Durée |
|---|---|---|
| `03ae31f` en staging | 5 conteneurs sains, contrôles réussis | — |
| version volontairement cassée (modèle introuvable) | non saine : **`03ae31f` rétablie automatiquement**, code 1 | 2 min 21 |

### Staging et production, piles temporaires

Registre Docker local et piles `sm-staging` et `sm-production` réelles, supprimés ensuite. `v1` et `v2` ont le
même contenu ; les versions cassées le sont volontairement.

| Action | Résultat | Durée |
|---|---|---|
| `v1` en production sans passer par staging | refusée | 1 s |
| étiquette `latest` | refusée | 1 s |
| `v1`, puis `v2`, en staging et en production | en service, contrôles réussis | 13 à 16 s chacune |
| version sans modèle en staging | non saine : **`v2` rétablie automatiquement**, code 1 | 2 min 17 |
| la même en production | refusée, `v2` reste en service | 1 s |
| version saine en staging, non saine en production | **`v1` rétablie automatiquement**, code 1 | 37 s |
| production avec `MONITORING=1` | API, frontend, Prometheus, Pushgateway et Grafana sains | 14 s |
| `rollback` en production | `v1` en service | 14 s |
| Fichier témoin et inspection enregistrés sous `v1` | conservés après chaque retour arrière | — |

> ⚠️ **Non testé** : le workflow `cd.yml` sur GitHub (il n'est pas encore sur `main`, et `CD_ENABLED` n'est pas
> défini), une publication sur GHCR, un serveur distant, une vraie connexion Supabase (un faux fournisseur local a
> signé les jetons).
