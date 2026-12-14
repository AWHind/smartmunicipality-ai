# 06 — Bilan et recommandations

## Bilan

| Statut | Nombre | Exigences |
|---|---|---|
| VALIDÉ ET TESTÉ | 34 | E1.1, E1.2, E1.3, E1.4, E2.1, E2.2, E2.3, E2.4, E2.5, E3.1, E3.2, E3.3, E3.4, E4.1, E4.2, E4.4, E5.1, E5.2, E5.3, E5.4, E6.1, E6.2, E6.4, E7.1, E8.1, E8.2, E8.3, E9.1, E9.3, E9.4, L1, L2, L3, L4 |
| IMPLÉMENTÉ MAIS NON TESTÉ | 2 | E4.3, E9.5 |
| PARTIELLEMENT IMPLÉMENTÉ | 8 | E6.3, E7.4, E7.5, E9.2, L5, L6, C1, C2 |
| CONFIGURÉ MAIS NON VALIDÉ | 2 | E7.2, E7.3 |
| NON IMPLÉMENTÉ | 0 | — |
| NON RÉALISÉ VOLONTAIREMENT | 1 | E3.5 |
| **Total** | **47** | 39 des étapes 1 à 9, 6 livrables, 2 conseils |

S'y ajoutent 8 fonctionnalités de l'application non demandées par le cahier (connexion, carte, équipes…), toutes
testées ; voir la fin de [07](07_guide_fichiers_soutenance.md).

## Preuves les plus solides

| Preuve | Pourquoi elle compte | Où |
|---|---|---|
| CI verte, 7 jobs sur 7 | exécutée par GitHub, pas par nous | exécution 49250529853 |
| Test final utilisé une seule fois, choix écrit avant | méthode rigoureuse | [`reports/final_test/selection_by_validation.json`](../../reports/final_test/selection_by_validation.json) |
| Aucun pixel différent entre PyTorch et ONNX | le modèle servi est bien celui évalué | [`reports/pipeline/parity.json`](../../reports/pipeline/parity.json) |
| Staging en service, version cassée remplacée seule | déploiement réellement exercé | [`docs/06_deploiement.md`, l. 146](../../docs/06_deploiement.md#L146) |
| Connexion Supabase réelle et analyse réussie | parcours complet d'un utilisateur | journal du staging, 09:22 UTC |
| 254 tests API réussis, après correction du CORS | aucune régression | [`preuves/tests_api.txt`](preuves/tests_api.txt) |
| 125 tests ML réussis, rejoués pendant l'audit | résultat récent, sans entraînement | [03, partie K](03_explication_technique.md#k-tests-et-qualité) |

## Ce qui a changé ou n'était pas dit

Constats de l'audit et **état au 14/12/2026 après corrections**. Détail dans [10](10_audit_pedagogique.md).

| Constat | Conséquence | Correction proposée |
|---|---|---|
| Une connexion Supabase réelle a fonctionné sur le staging | [`docs/06_deploiement.md`, l. 173](../../docs/06_deploiement.md#L173), [`docs/09_demonstration.md`, l. 12](../../docs/09_demonstration.md#L12) et [`docs/09_demonstration.md`, l. 96](../../docs/09_demonstration.md#L96) disaient l'inverse | **corrigé** |
| `PUT` absent des méthodes CORS, [`backend/app/main.py`, l. 357](../../backend/app/main.py#L357) | en développement, affecter une équipe échoue ; [`backend/README.md`, l. 56](../../backend/README.md#L56) annonce pourtant `PUT`. Sans effet avec Docker | **corrigé**, avec un test ; dans le code, pas encore dans les images Docker |
| Slide 1 : noms de l'équipe « à compléter » | visible dès la première seconde | compléter |
| Aucun objectif chiffré de départ | question probable du jury | critères réunis dans `docs/03`, partie 8 ; admettre l'absence de niveau minimal |
| Un seul auteur Git | le travail d'équipe n'est pas prouvé | préparer la répartition réelle |
| `main` en retard sur la branche finale | un visiteur de GitHub voit l'ancienne version | fusionner après relecture |
| Les audits de novembre dans `reports/` sont en partie dépassés | risque de citer une information périmée | ne pas les montrer |

## À ne pas présenter comme terminé

1. Le déploiement continu GitHub et la publication sur GHCR : jamais exécutés.
2. La production : aucune pile en service.
3. Le réentraînement : demande seulement, aucun entraînement par ce chemin.
4. Le drift sur de vraies photos : jamais évalué.
5. L'entraînement dans un conteneur : image construite, jamais utilisée.
6. La qualité du modèle en service : non mesurée, faute de photos étiquetées.
7. Les notifications d'alerte : aucune n'est envoyée.
8. La démonstration **orale** : jamais répétée (les commandes l'ont été).

## Risques le jour J

| Risque | Parade |
|---|---|
| Docker ne démarre pas | captures de `docs/images/`, slides en PDF |
| Pas d'Internet : la connexion Supabase échoue | se connecter avant ; partage de connexion du téléphone |
| Prefect éteint | le démarrer 30 minutes avant ; sinon captures |
| Grafana presque vide | faire quelques analyses avant, élargir la période à 24 h |
| Une photo sans défaut détecté | avoir testé ses photos la veille |
| Un secret à l'écran | fermer les `.env`, ne pas afficher les variables d'un conteneur |

## Recommandations

**Avant la soutenance**, sans risque technique

1. Compléter la slide 1.
2. Répéter le [parcours](09_parcours_demo_complet.md), chronomètre en main.
3. Préparer une phrase honnête sur la répartition du travail.

**Après la soutenance**, par ordre d'utilité

1. Étiqueter 100 à 200 vraies photos : elles serviraient à mesurer la qualité, régler le drift et réentraîner.
2. Fusionner dans `main`, installer un runner, puis activer la CD en staging seulement.
3. Envoyer les alertes par e-mail ou messagerie.
4. Faire un vrai réentraînement contrôlé, pour prouver la procédure entière.
5. Archiver les journaux, perdus à chaque recréation du conteneur.
6. Flouter visages et plaques avant tout usage public.

## Ce que l'audit a fait, et n'a pas fait

| Point | Détail |
|---|---|
| Fichiers | 395 suivis par Git, tous cartographiés ; 274 ouverts en entier ou par extraits, 121 connus par leur nom et leur documentation |
| Tests relancés | `tests/` seulement : 125 réussis, 2 ignorés |
| Tests relancés ensuite | API : 254 réussis sur 254 |
| Tests non relancés | frontend et Docker : résultats repris de la CI et des essais du même jour |
| Staging | lecture seule, plus deux requêtes volontairement refusées (401 et 404), visibles dans le journal |
| Non vérifié | pull requests et réglages du dépôt GitHub, accès DVC depuis un autre poste, contenu des images du jeu de données |
| Jamais fait | entraînement, déploiement, retour arrière, modification de code, de modèle, de base ou d'alias |
