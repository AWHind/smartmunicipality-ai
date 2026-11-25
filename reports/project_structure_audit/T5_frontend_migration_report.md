# T5 — Migration du frontend vers l'API FastAPI et finalisation

Date : 2026-11-25 · Frontend : `frontend/smartmunicipality-ai-redesign/` (dépôt git imbriqué, modifications **non commitées**)

## 1. Audit initial du frontend

| Point | Constat |
|---|---|
| Framework | Next.js 16.4.3 (App Router), React 19.3, TypeScript 5.7, Tailwind 4, shadcn / base-ui, SWR, Leaflet, Recharts, sonner |
| Dépôt | **Dépôt git imbriqué** (remote `AWHind/smartmunicipality-ai-redesign`), propre au début de T5 |
| Pages | Landing `/` ; authentification `/login`, `/sign-up`, `/forgot-password`, `/reset-password`, `/auth/callback` ; `/dashboard` (accueil, `map`, `road-damage`, `waste`, `anomalies`, `history`, `analytics`, `settings`) |
| Client API | `lib/api/client.ts` vers `NEXT_PUBLIC_API_BASE_URL` ; contrat **partiel** (5 champs de `PredictResponse`) ; erreurs affichées en JSON brut |
| Upload | `detection-workspace.tsx` : sélection et glisser-déposer, JPG/PNG/WebP, 15 Mo |
| Visualisation | `detection-overlay.tsx` : boîtes et polygones en SVG ; seuil, filtres par classe, liste survolable, export JSON |
| Classes | **5 classes fictives** (Longitudinal, Transverse, Block Crack, Repaired Road, Pothole), alors que le modèle produit `crack` et `pothole` |
| Données | `lib/demo/data.ts` : 48 anomalies synthétiques, KPIs, tendances, carte, **et des détections pré-dessinées pour les échantillons Road et Waste, affichées comme résultats d'analyse** |
| Sévérité | Calculée à partir de la confiance (`severityFromConfidence`) : le modèle ne fournit pas cette information |
| Authentification | Supabase Auth (auth seule : aucune table, aucun stockage, aucun RPC), plus un contournement « mode démo » par cookie (développement et preview Vercel) |
| Outillage | npm 10 / node 22.13 fonctionnels ; **pnpm déclaré mais cassé** ; deux lockfiles ; aucun ESLint, aucun test, aucune documentation propre au frontend |
| Responsive | Grilles Tailwind mobile-first, déjà en place |

## 2. Audit de l'« ancien backend »

**Il n'existait pas de backend autonome** : ni dossier serveur, ni service Python ou Node dédié, et l'historique git imbriqué n'en contient aucun. La partie « backend » de l'application se réduisait à :

| Élément | Nature | Décision |
|---|---|---|
| `app/api/demo/session/route.ts` | Seule route serveur : pose un cookie qui contourne l'authentification | **Supprimée**, remplacée par `AUTH_MODE=local` (votre décision) |
| `lib/demo-mode.ts` | Logique du cookie démo (proxy, layout, login, logout) | **Supprimé** |
| Fausses détections des échantillons (`ROAD_SAMPLES`, `WASTE_SAMPLES`, fonction `det()`) | Fausses prédictions | **Supprimées** ; les images restent, mais sont envoyées à la vraie API |
| `lib/api/client.ts` + `types.ts` | Client vers un FastAPI hypothétique | **Réécrits** sur notre contrat réel |
| Anomalies, KPIs, carte, analytics (`lib/demo/data.ts`) | Données synthétiques déjà marquées « Demo data » ; notre API ne fournit ni persistance, ni géolocalisation, ni workflow | **Conservées**, toujours marquées démo (votre décision) |
| Supabase (`lib/supabase/*`, `app/auth/callback`) | Service externe, authentification | **Conservé, non modifié** |
| `@vercel/analytics` | Analytique, active uniquement en production | Conservé (non lié au backend) |

## 3. Architecture après migration

```
Navigateur ── Next.js (frontend, :3000) ─────────────── pages, UI, historique local
     │            └─ proxy.ts : AUTH_MODE=supabase → session Supabase | local → accès libre
     └── fetch direct (CORS) ──► FastAPI (backend T2/T4, :8000)
             GET /health · GET /model/metadata · POST /predict/visualize?response_format=json
```

- **Un seul backend** de segmentation : notre FastAPI. Aucune inférence ni logique de segmentation dans le frontend.
- **Toute la communication passe par `lib/api/client.ts`**, et l'URL est lue en un seul endroit (`getApiBaseUrl()`).
- Une seule requête par analyse : `POST /predict/visualize?response_format=json`. Elle renvoie le contenu de `/predict` plus l'image annotée par le serveur.
- Le masque est affiché tel que renvoyé : PNG de classes recolorisé avec la palette de `/model/metadata`.

## 4. Ancien backend supprimé

- `app/api/demo/session/route.ts` (et ses dossiers vides `app/api/demo/session`, `app/api/demo`, `app/api`)
- `lib/demo-mode.ts`
- Contournement démo retiré de `proxy.ts`, `app/dashboard/layout.tsx`, `components/auth/login-form.tsx`, `components/auth/logout-button.tsx`, `components/dashboard/topbar.tsx`, `app/login/page.tsx`
- Fausses annotations de `lib/demo/data.ts` (fonction `det()` et champs `result`) et faux overlay « AI-annotated » de `components/anomalies/anomaly-drawer.tsx`
- Variable `NEXT_PUBLIC_DEMO_MODE` (`.env.example`)
- Cache généré `.next-dev/` (ignoré par git, régénéré automatiquement), qui référençait la route supprimée

Vérifications avant suppression :
- aucun autre import ne référence ces fichiers (grep) ;
- aucune donnée, aucun secret ni service externe n'en dépend ;
- après suppression, `/api/demo/session` répond **404** en GET et en POST ;
- aucune occurrence de `api/demo/session`, du cookie démo ni de `demo-annotation` dans le build.

## 5. Dépendances

| | Détail |
|---|---|
| **Supprimées** | `packageManager: pnpm@12.3.4`, `pnpm-lock.yaml`, `pnpm-workspace.yaml` (npm devient l'unique gestionnaire, votre décision) |
| **Ajoutées (dev, versions exactes)** | `vitest 5.1.2`, `jsdom 27.4.0`, `@testing-library/react 16.3.3`, `@testing-library/dom 10.4.2`, `@testing-library/user-event 14.6.13`, `@testing-library/jest-dom 8.0.0`, `eslint 9.39.5`, `eslint-config-next 16.4.3` |
| **Conservées** | Toutes les dépendances d'exécution (Next, React, Supabase, SWR, Leaflet, Recharts, base-ui…), sans changement de version |
| **Écartées** | `@vitejs/plugin-react` (conflit de dépendances pair, inutile : Vite 8 transforme le JSX) ; `jsdom 31` (exige Node ≥ 22.22, alors que le poste a 22.13.1) |
| Scripts ajoutés | `lint` (`eslint .`), `typecheck` (`tsc --noEmit`), `test` (`vitest run`), `test:watch` ; `engines.node >= 20.9` |

## 6. Intégration avec FastAPI

| Route | Usage dans le frontend |
|---|---|
| `GET /health` | Pastille d'état (toutes les 30 s) : `online` / `degraded` (modèle non chargé) / `offline` / `not_configured` ; alertes sur la page Road ; carte Settings |
| `GET /model/metadata` | Classes et couleurs (`crack`, `pothole`), carte Settings (version, architecture, opset, mIoU de validation, SHA256) |
| `POST /predict/visualize?response_format=json` | Analyse Road : régions, masque, statistiques, temps, image annotée |
| `POST /predict` | Exposé par `api.predict` (utilisé par les tests) |
| `GET /model/info` | Non utilisé : identique à `/model/metadata` |

**Gestion des erreurs** : le corps `{code, message, detail}` est décodé, et chaque code donne un message clair.

| Cas | Message affiché |
|---|---|
| `INVALID_IMAGE` | Fichier illisible comme image |
| `FILE_TOO_LARGE` | Limite d'upload de l'API dépassée |
| `MODEL_NOT_LOADED` | API en ligne mais modèle non chargé |
| `TASK_NOT_SUPPORTED` | Seule la segmentation routière est servie |
| `VALIDATION_ERROR` et autres | Message de l'API, avec le code HTTP |
| Réseau ou CORS | API injoignable, avec l'URL et une indication CORS |
| Délai dépassé | Timeout de 120 s pour une prédiction, 5 s pour `/health` |
| Annulation | Ignorée silencieusement |

**CORS** : vérifié contre le backend réel, **sans le modifier**. L'origine `http://localhost:3000` est autorisée (GET, POST et préflight), une origine étrangère est refusée.

**Aucune modification de T1, T2 ni T4** n'a été nécessaire.

## 7. Fonctionnalités frontend complétées

- **Upload et prévisualisation**
  - Sélection et glisser-déposer.
  - Validation du type (JPG, PNG, WebP, ou extension connue si le navigateur ne fournit pas de type MIME), du fichier vide et de la taille (15 Mo, comme l'API, configurable).
  - Fichier illisible détecté avant l'envoi.
  - Prévisualisation avec dimensions et taille.
  - **Retirer** et **remplacer** l'image ; l'état vide est explicite.
- **Segmentation Road**
  - Appel réel avec `task=road`.
  - États **vide, prêt, chargement, succès, erreur** ; bouton « Retry ».
  - **Protection contre la double soumission** (verrou et bouton désactivé) et bouton d'annulation (AbortController).
  - Une réponse obsolète est ignorée si l'image change entre-temps.
- **Visualisation**
  - Onglet **Regions** : original avec boîtes, contours et libellés, chaque élément activable séparément.
  - Onglet **Annotated** : image annotée par le serveur.
  - Onglet **Mask** : masque de classes renvoyé par l'API, avec la palette du modèle.
  - Onglet **Compare** : original et résultat côte à côte.
  - Légende des classes ; filtre de confiance minimale ; filtres par classe ; surbrillance au survol.
- **Résultats** (uniquement des valeurs renvoyées par l'API)
  - Nombre de régions, au total et par classe.
  - Tableau par classe : pixels, part de l'image, confiance moyenne.
  - Pour chaque région : classe, confiance, bbox en pixels, part de surface, nombre de points du contour.
  - Dimensions de l'image ; inférence, total serveur, **aller-retour mesuré dans le navigateur**, détail décodage / prétraitement / post-traitement ; version du modèle.
  - Avertissement explicite : *« Regions are areas segmented by the model, not confirmed defects: field inspection is required. »*
  - La « sévérité » inventée a été **retirée** des résultats d'analyse.
- **Exports** : JSON du résultat réel ; PNG annoté.
- **Historique réel** (page History & Reports)
  - Une ligne par réponse réelle de l'API, stockée en `localStorage` (200 entrées au maximum, sans image).
  - Indicateurs : nombre d'analyses, total des régions, médiane d'inférence.
  - Export CSV et remise à zéro ; état vide explicite.
  - Les 48 anomalies factices de cette page ont été retirées.
- **Waste** : l'interface est conservée, avec une alerte claire « Waste segmentation is not available » (l'API renvoie 400 `TASK_NOT_SUPPORTED`). **Aucun appel, aucun résultat** ; un lien mène vers l'analyse Road.
- **Settings** : carte en temps réel de l'état de l'API et du modèle, mode d'authentification et sources de données. Les textes « repli démo » et le lien Vercel, devenus faux, ont été retirés.
- **Authentification** : `AUTH_MODE=local`, variable serveur lue à l'exécution, désactivée par défaut.
  - Dashboard ouvert, avec un bandeau « LOCAL MODE · NO AUTH ».
  - Pages d'authentification redirigées vers `/dashboard` ; bouton de déconnexion masqué.
  - Toute autre valeur revient à Supabase, si bien qu'une faute de frappe ne désactive jamais l'authentification.

## 8. Fonctionnalités restantes, non réalisées

- **Pages démo** : City Map, Anomalies, Analytics et les KPIs de l'accueil restent synthétiques (marqués « Demo data »). Notre API ne fournit pas de données pour les alimenter.
- **Webcam** : prévue au plan T5 initial, elle n'a pas été demandée dans les fonctionnalités de ce T5 et n'est pas faite.
- **Dockerfile frontend** : relève de T6.
- **Validation dans un vrai navigateur** : je n'avais pas d'outil de navigateur dans cette session. Les composants ont été testés sous jsdom, et les routes HTTP et l'API réelle par des appels directs. Voir §14 pour la validation manuelle.

## 9. Fichiers (dépôt imbriqué `frontend/smartmunicipality-ai-redesign/`)

- **Créés**
  - Code : `lib/auth-mode.ts`, `lib/history.ts`, `lib/image-validation.ts`, `components/detection/mask-view.tsx`, `components/detection/results-panel.tsx`, `components/dashboard/api-connection-card.tsx`.
  - Configuration : `eslint.config.mjs`, `vitest.config.mts`.
  - Tests : `tests/setup.ts`, `tests/fixtures.ts`, `tests/api-client.test.ts`, `tests/lib.test.ts`, `tests/road-workspace.test.tsx`, `tests/pages.test.tsx`, `tests/integration.test.ts`.
- **Modifiés**
  - Configuration : `.env.example`, `package.json`, `package-lock.json`, `proxy.ts`.
  - Pages : `app/dashboard/{layout.tsx, road-damage/page.tsx, waste/page.tsx, history/page.tsx, history/report-export.tsx, settings/page.tsx}`, `app/login/page.tsx` (une ligne d'import et une prop).
  - Composants : `components/auth/{login-form.tsx, logout-button.tsx}`, `components/dashboard/{topbar.tsx, api-status.tsx}`, `components/detection/{detection-workspace.tsx, detection-overlay.tsx}`, `components/anomalies/anomaly-drawer.tsx`.
  - Bibliothèques : `hooks/use-api-status.ts`, `lib/api/{client.ts, types.ts}`, `lib/demo/data.ts`, `lib/detection-classes.ts`.
- **Supprimés** : `app/api/demo/session/route.ts`, `lib/demo-mode.ts`, `pnpm-lock.yaml`, `pnpm-workspace.yaml` (et le cache `.next-dev/`).
- **Non modifiés** : `.env.local` (contient vos clés Supabase, ni lu ni affiché, seulement les noms des variables), `lib/supabase/*`, landing, design et composants `ui/`.
- **Dépôt principal** : uniquement ce rapport.

## 10. Tests et résultats

| Commande | Résultat |
|---|---|
| `npm test` (Vitest, sans API) | **45 réussis**, 4 ignorés (intégration) |
| `npm test` avec l'API réelle (`INTEGRATION_API_URL`, `INTEGRATION_IMAGES`) | **49/49 réussis** |
| `npm run typecheck` | 0 erreur |
| `npm run lint` | 0 erreur, 2 avertissements **préexistants** (`app/layout.tsx` : chargeurs de polices `_geistSans` et `_geistMono` non utilisés, non modifiés) |
| `npm run build` | réussi (15 routes) |

**Couverture des tests** :
- **Client API** : URL et normalisation, refus si non configuré, routes et multipart (`task=road`), 4 codes d'erreur avec leurs messages, erreur non JSON, API injoignable, timeout, annulation, correspondance avec le contrat (pas de `severity`).
- **Validation des images** : 8 cas.
- **Classes** : métadonnées et valeurs de repli.
- **Historique** : résumé, persistance, plafond, stockage corrompu, CSV.
- **Workspace** : état vide ; upload, analyse et affichage complet ; onglets Annotated et Compare ; filtre de classe ; **double clic = 1 seule requête** ; erreur 400 suivie d'un retry ; 503 ; réseau ; refus des fichiers GIF et de plus de 15 Mo ; remplacer et retirer l'image ; `/health` dégradé ; API non configurée.
- **Pages** : Waste (aucun `fetch`), History (vide, liste, effacement), `AUTH_MODE`.

**Intégration réelle** : container T4 `smartmunicipality-backend:t4` inchangé, PC sur secteur, 12 images du split **validation** (règle fixe : 2 premières par source, split vérifié par assertion).

| Image (validation) | Taille | Régions | crack | pothole | Inférence (ms) | Serveur (ms) | Aller-retour (ms) |
|---|---|---|---|---|---|---|---|
| cnr-road-dataset/007.jpg | 1300×1300 | 17 | 6 | 11 | 361 | 421 | 712 |
| cnr-road-dataset/010.jpg | 2560×1440 | 36 | 15 | 21 | 333 | 475 | 980 |
| crack500/20160222_080850.jpg | 1440×2560 | 8 | 8 | 0 | 339 | 409 | 1168 |
| crack500/20160222_115224.jpg | 2560×1440 | 9 | 9 | 0 | 388 | 453 | 1235 |
| cracks-and-potholes…/919567….jpg | 1024×640 | 75 | 74 | 1 | 449 | 518 | 667 |
| cracks-and-potholes…/919629….jpg | 1024×640 | 33 | 33 | 0 | 637 | 719 | 871 |
| edmcrack600/011.png | 1920×1080 | 3 | 3 | 0 | 459 | 599 | 1089 |
| edmcrack600/024.png | 1920×1080 | 2 | 2 | 0 | 422 | 505 | 784 |
| gaps384/valid_0005.jpg | 1920×1080 | 30 | 30 | 0 | 515 | 573 | 926 |
| gaps384/valid_0009.jpg | 1920×1080 | 21 | 21 | 0 | 451 | 503 | 817 |
| pothole600/0000.png | 400×400 | 1 | 0 | 1 | 435 | 474 | 520 |
| pothole600/0001.png | 400×400 | 1 | 0 | 1 | 487 | 519 | 552 |

Contrôles sur chaque réponse :
- masque et image annotée présents ;
- somme des parts de pixels = 1 ;
- boîtes dans l'image ;
- classes limitées à `crack` et `pothole` ;
- confiance comprise dans ]0, 1].

`task=waste` donne 400 `TASK_NOT_SUPPORTED` ; un fichier invalide donne 400 `INVALID_IMAGE`. L'image 007 retrouve les 17 régions de T4.

L'aller-retour est mesuré depuis Node (le test d'intégration, pas un navigateur) et inclut l'upload et la réponse. Ces chiffres sont indicatifs, sans valeur de benchmark (12 mesures, sans répétition).

**Serveur de production** (`next start`) :
- En mode `AUTH_MODE=local` :
  - toutes les pages du dashboard répondent 200 et affichent le bandeau `LOCAL MODE · NO AUTH` ;
  - `/login` et `/sign-up` redirigent (307) vers `/dashboard` ;
  - `/api/demo/session` répond 404 ;
  - la page Waste contient bien le message de non-prise en charge.
- En mode par défaut (Supabase) :
  - `/dashboard` et `/dashboard/road-damage` redirigent (307) vers `/login?next=…` ;
  - la page de login n'affiche plus le bouton démo.

## 11. Build frontend

`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run build` réussit (TypeScript, 15 routes, proxy).
- **Routes dynamiques** : `/dashboard/*` (`AUTH_MODE` lu à l'exécution), `/login`, `/auth/callback`.
- **Routes statiques** : `/`, `/sign-up`, `/forgot-password`, `/reset-password`.
- L'URL de l'API est injectée dans 2 fichiers JavaScript du build.

**Alerte de sécurité Next.js.** Le premier `next build` s'est arrêté sur un rappel de sécurité : `next 16.4.3` est concerné par une vulnérabilité connue (`npm audit` : 5 alertes modérées, `next` en dessous de 16.4.5 et `minimatch`). Ces alertes existaient avant T5. Le second build a continué normalement. **Recommandation : passer à `next` ≥ 16.4.5** lors d'une étape dédiée, puisqu'il s'agit d'une montée de version du framework, hors du périmètre de T5.

## 12. Instructions de lancement

```bash
# 1. Backend (T4), depuis la racine du dépôt
docker run --rm -p 127.0.0.1:8000:8000 --read-only --tmpfs /tmp:rw,size=64m \
  --cap-drop ALL --security-opt no-new-privileges smartmunicipality-backend:t4

# 2. Frontend
cd frontend/smartmunicipality-ai-redesign
npm ci
cp .env.example .env.local        # si aucun .env.local n'existe ; sinon y ajouter NEXT_PUBLIC_API_BASE_URL
npm run dev                       # http://localhost:3000 (développement)
# ou, en production :
npm run build && AUTH_MODE=local npm start
```

## 13. Variables d'environnement

| Variable | Lue | Défaut | Rôle |
|---|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | **au build** (inlinée) | aucun (analyse désactivée) | URL de l'API vue par le navigateur, ex. `http://localhost:8000` |
| `NEXT_PUBLIC_MAX_UPLOAD_MB` | au build | 15 | Limite d'upload côté client (à aligner sur `MAX_UPLOAD_MB` de l'API) |
| `AUTH_MODE` | serveur, à l'exécution | `supabase` | `local` = dashboard sans connexion (démo locale ou Compose) |
| `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (ou `_ANON_KEY`) | au build | — | Obligatoires si `AUTH_MODE=supabase` |
| `NEXT_PUBLIC_DEV_SUPABASE_REDIRECT_URL` | au build | — | Optionnel |
| `NEXT_PUBLIC_MAP_CENTER` | au build | Tunis | Carte démo uniquement |
| Côté backend (inchangé) : `CORS_ORIGINS` | API | `http://localhost:3000` | Doit contenir l'origine du frontend |

**Points d'attention pour Docker Compose (T6)** :
- `NEXT_PUBLIC_API_BASE_URL` doit être passé en **argument de build**, avec l'URL vue par le navigateur (`http://localhost:8000`), et non le nom du service Docker.
- `AUTH_MODE` peut être passé à l'exécution.
- `CORS_ORIGINS` doit contenir l'origine publique du frontend.

## 14. Validation manuelle (navigateur)

1. Démarrer le backend et le frontend (§12). La pastille de la barre supérieure doit afficher **« Inference API online »**.
2. **Settings** : carte Inference API « Online · model loaded », avec `smartmunicipality-roads · R1-fp32-125c50ee`, `crack, pothole`, mIoU 0.5412.
3. **Road Damage** : déposer une image de `data/validation/…` (ne jamais utiliser `data/test/`), cliquer sur **Analyze image** et vérifier :
   - le spinner, puis les régions et contours ;
   - le panneau de résultats (régions, parts, latences, version) ;
   - les onglets Annotated, Mask et Compare ;
   - le seuil et les filtres de classe ;
   - les exports PNG et JSON.
4. **Robustesse** :
   - un double clic sur Analyze ne doit produire qu'une seule requête (onglet Réseau des outils de développement) ;
   - un fichier `.gif` ou de plus de 15 Mo doit être refusé avec un toast ;
   - après arrêt du backend, une nouvelle analyse doit afficher l'alerte « Cannot reach the inference API… » et la pastille passer à « offline ».
5. **History** : l'analyse apparaît dans la liste ; tester l'export CSV puis l'effacement.
6. **Waste** : le message de non-prise en charge s'affiche, sans bouton d'analyse et sans aucune requête vers `/predict`.
7. **Mobile** (outils de développement, 375 px) : la page Road passe sur une seule colonne et reste utilisable.

## 15. Limitations

- **Pas de test dans un vrai navigateur** dans cette session : seulement jsdom et HTTP. La validation manuelle du §14 reste à faire.
- **URL de l'API figée au build** (`NEXT_PUBLIC_*`) : changer d'URL impose une reconstruction.
- **Historique local** au navigateur : non partagé, perdu si le stockage est effacé, et ne contient aucune image.
- **Pages démo** synthétiques toujours présentes, marquées comme telles.
- **Vulnérabilité `next` 16.4.3** non corrigée (§11).
- **Avertissement de `next start`** : un `package-lock.json` existe dans le dossier utilisateur Windows, hors du projet, et Next l'ignore. Ce fichier n'a pas été touché ; il serait utile de vérifier son origine.
- **Fins de ligne mixtes** : les fichiers existants sont en CRLF, mes nouveaux fichiers en LF. git les normalisera selon votre configuration.

## 16. Confirmation

- **T1, T2, T3, T4** : aucun fichier modifié pendant T5. Les dates de modification des fichiers `backend/` et de `src/models/register_onnx_mlflow.py` sont toutes antérieures à T5. Le backend a été utilisé tel quel, via l'image T4.
- **MLflow** : la base, les artefacts et les aliases ne sont pas modifiés (SHA256 de `mlflow/mlflow.db` toujours `4323f048…`, identique à la fin de T3). `production` n'est pas posé.
- **Modèles** : non modifiés.
- **H:** : aucun accès en écriture.
- **G:** : aucun accès.
- **Backups** : aucun touché.
- **Final Test** : non relancé. **Le split test n'a été ni lu ni utilisé** ; seules 12 images `data/validation/` ont servi, vérifiées par assertion.
- **Entraînement** : aucun.
- **Git** : aucun commit ni push, ni dans le dépôt principal ni dans le dépôt imbriqué. Aucun fichier déplacé ou supprimé hors du périmètre frontend et ancien backend.
- **Environnement** : le container de test et les serveurs Next.js ont été arrêtés, et les ports 3000, 3001 et 8000 sont libres.
- **T6** : non commencé.
