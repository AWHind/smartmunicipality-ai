# 08 — Réentraînement et mise à jour du modèle

**Le déclenchement est automatique ; l'entraînement ne l'est pas.** Une personne l'approuve toujours.

```mermaid
flowchart TD
  N["Nouveau lot étiqueté<br/>orchestration/incoming/ + READY"] --> I["Flow ingestion<br/>chaque jour"]
  I -->|"lot accepté"| R["Flow retraining"]
  D["Flow drift<br/>chaque jour"] -->|"drift détecté"| R
  C["Planification<br/>le 1er du mois"] --> R
  R -->|"aucune nouvelle image"| X["RienAFaire"]
  R -->|"nouvelles images"| Q["Demande écrite<br/>AttenteAutorisation"]
  Q -->|"--approve ID<br/>+ ALLOW_TRAINING=1 + GPU"| T["Entraînement isolé<br/>orchestration/candidates/"]
  T --> V["Validation, export ONNX, parité"] --> S["Alias staging<br/>+ déploiement staging"]
  S --> P["Alias production<br/>+ déploiement production"]
  P -.->|"problème"| B["Rollback"]
```

| Déclencheur | Nature |
|---|---|
| Lot accepté, drift détecté | **événement** : la demande part aussitôt, dans le même passage du flow |
| 1er du mois | **planification** : filet de sécurité |

L'ingestion et le drift sont eux-mêmes vérifiés une fois par jour : un événement est donc traité en moins de
24 heures, pas à la seconde. `python -m src.flows.ingestion` force un passage immédiat.

![Planification des quatre flows dans Prefect](images/prefect_deployments.png)

> Un drift **sans nouvelles images étiquetées** ne crée pas de demande : réentraîner sur les mêmes données
> redonnerait le même modèle. Le flow le signale, et il faut d'abord étiqueter des images récentes.

> La « dégradation des métriques » est suivie par le drift, faute de vérité terrain en production : le mIoU réel
> n'y est pas mesurable.

## Procédure

**1. Fournir de nouvelles données.** Copier images et masques dans
`orchestration/incoming/<lot>/<source>/{images,masks}`, puis créer le fichier vide `READY`. L'ingestion contrôle
les paires, les couleurs, les dimensions et les doublons avec les trois splits.

**2. Lire la demande** dans `orchestration/requests/<id>.json` : lots, configuration, empreinte des données.

**3. Approuver.** Sur une machine avec GPU, en connaissance de cause :

```powershell
$env:ALLOW_TRAINING = "1"
python -m src.flows.retraining --approve <id>
Remove-Item Env:ALLOW_TRAINING
```

Le candidat reste dans `orchestration/candidates/<id>/`, avec sa propre base MLflow. R1–R4 ne sont pas touchés.

**4. Comparer au modèle en place**, sur la **validation** uniquement (`best_val_miou_fg` de `candidate.json`
face à 0,5412), globalement et par source. Le test final, à usage unique, n'est pas réutilisé pour choisir.

**5. Exporter, vérifier, enregistrer.** `src/models/export_onnx.py` (parité PyTorch / ONNX), puis enregistrement
dans le registre MLflow avec l'alias `staging`. Mettre à jour dans `backend/app/config.py` le fichier et
l'empreinte attendus, et régénérer la référence du drift (`python -m src.monitoring.reference --out …`).

**6. Déployer** en staging, puis en production : [06 — Déploiement](06_deploiement.md).

**7. Promouvoir** dans le registre. L'outil refuse une version qui n'est pas en staging, dont la parité n'est pas
validée, ou qui diffère du fichier servi :

```powershell
python -m src.models.promote promote --version <n>           # contrôle seulement
python -m src.models.promote promote --version <n> --apply   # pose l'alias production
python -m src.models.promote rollback --apply                # rétablit la version précédente
```

## Promouvoir R1 aujourd'hui

Tout est prêt ; il ne manque que la décision. Sauvegarder d'abord la base, puis :

```powershell
Copy-Item mlflow/mlflow.db mlflow/backups/mlflow_avant_production.db
python -m src.models.promote status                          # candidate : v1, staging : v1
python -m src.models.promote promote --version 1             # « peut passer en production »
python -m src.models.promote promote --version 1 --apply     # « v1 en production (précédente : none) »
```

C'est la première promotion : `rollback` refusera, faute de version précédente. Pour l'annuler, retirer l'alias :

```powershell
python -c "from mlflow import MlflowClient; MlflowClient('sqlite:///mlflow/mlflow.db').delete_registered_model_alias('SmartMunicipality-R1-ONNX-FP32', 'production')"
```

Cet alias ne change rien à l'API, qui sert déjà ce fichier. Ces commandes ont été jouées sur une **copie** de la
base le 14/12/2026 (option `--store`).

## Ce qui est automatique, et ce qui ne l'est pas

| Étape | Automatique ? |
|---|---|
| Contrôle des nouveaux lots, calcul du drift | oui, chaque jour, si le serveur Prefect tourne |
| Demande de réentraînement | oui, si de nouvelles images étiquetées ont été acceptées |
| Étiquetage des images | **non** |
| Entraînement | **non** : identifiant de la demande, `ALLOW_TRAINING=1` et GPU |
| Comparaison, export, enregistrement, promotion | **non** |
| Déploiement | `cd.yml` après activation, avec approbation pour la production |

## État actuel

- R1 (ONNX FP32, v1) porte les alias `candidate` et `staging`. L'alias `production` n'est **pas** posé dans la
  vraie base : c'est une décision à prendre. La promotion a été testée sur une copie.
- Le parcours de réentraînement est testé avec des doublures, sans apprentissage. **Aucun réentraînement réel n'a
  été exécuté**, et les étapes 5 et 6 pour un nouveau modèle restent manuelles.
