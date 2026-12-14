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

[`cd.yml`](../.github/workflows/cd.yml) enchaîne build, publication, staging et production après une CI réussie
sur `main`. Il est **désactivé** tant que `CD_ENABLED` ne vaut pas `true`. À faire une fois dans GitHub :

| Action | Où |
|---|---|
| Installer un runner auto-hébergé, étiquette `smartmunicipality` (Docker, Python, accès au remote DVC) | Settings → Actions → Runners |
| Créer les environnements `staging` et `production`, avec approbation obligatoire pour `production` | Settings → Environments |
| Définir `CD_ENABLED`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `DVC_MODELS_REMOTE`, `DEPLOY_CONFIG_DIR` | Settings → Variables |
| Placer `.env.staging` et `.env.production` dans `DEPLOY_CONFIG_DIR` | sur le runner |

### Contrôles avant d'activer `CD_ENABLED`

- [ ] CI verte sur `main`.
- [ ] Runner en ligne ; `docker version`, `docker compose version` (2.24 ou plus) et `python --version` y répondent.
- [ ] `dvc pull` du modèle réussi à la main sur le runner.
- [ ] `production` exige un approbateur : sans ce réglage, la mise en production serait **immédiate** après staging.
- [ ] `DEPLOY_CONFIG_DIR` hors du dossier de travail du runner, avec des ports libres dans les deux fichiers `.env`.
- [ ] Les deux images GHCR sont **privées** après la première publication : elles contiennent le modèle.
- [ ] Premier essai lancé à la main (*Run workflow*), puis un `rollback` en staging.

Le lancement manuel ne vérifie pas que la CI est verte : le faire soi-même. Aucun secret n'est à créer, le jeton
`GITHUB_TOKEN` suffit et les valeurs Supabase sont publiques.

Un runner auto-hébergé est nécessaire : le modèle est sur un remote DVC privé, que les machines de GitHub
n'atteignent pas. Sur un dépôt privé gratuit, l'approbation obligatoire peut demander une offre payante ; à
défaut, lancer la production à la main avec `deploy.py`.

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
> défini), une publication sur GHCR, un serveur distant. Les essais ci-dessus utilisaient un faux fournisseur de jetons ;
> une **vraie** connexion Supabase a ensuite fonctionné sur le staging (inspection créée à 09:22 UTC).
