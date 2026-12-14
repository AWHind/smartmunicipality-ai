# 01 — Comprendre le projet en 10 minutes

Document de révision, écrit le 14/12/2026 sur le commit `1ad86c8`. Pour les fichiers exacts à ouvrir, voir
[07 — Guide des fichiers](07_guide_fichiers_soutenance.md).

## Le projet en trois phrases

Une commune reçoit des photos de chaussée. Un modèle repère les **fissures** et les **nids-de-poule** pixel par pixel,
et une application web affiche les zones, l'historique et la carte. Autour du modèle, une chaîne **MLOps** versionne les
données, teste le code, déploie l'application et surveille le service.

## Le trajet d'une photo

```mermaid
sequenceDiagram
  actor U as Utilisateur
  participant F as Frontend (3200)
  participant S as Supabase
  participant A as API FastAPI (8200)
  participant M as Modèle R1 (ONNX)
  participant D as Base SQLite
  U->>F: se connecte
  F->>S: e-mail et mot de passe
  S-->>F: jeton signé
  U->>F: dépose une photo
  F->>A: POST /inspections + jeton
  A->>A: vérifie le jeton et le fichier
  A->>M: image 512 × 512 normalisée
  M-->>A: une classe par pixel
  A->>A: masque remis à la taille d'origine, zones, statistiques
  A->>D: inspection enregistrée pour cet utilisateur
  A-->>F: réponse JSON
  F-->>U: zones affichées sur la photo
```

## Le trajet du modèle

```mermaid
flowchart LR
  D["Images<br/>(DVC)"] --> P["prepare<br/>gelé"] --> T["train<br/>gelé, R1 importé"] --> E["evaluate"]
  T --> X["export_onnx"] --> I["Image Docker"] --> S["Staging local"]
  T --> M["MLflow<br/>alias production"]
  S --> G["Prometheus, Grafana"]
  S --> K["Contrôle du drift"] -.->|"accord humain"| T
```

## Les chiffres à connaître par cœur

| Sujet | Valeur | Source |
|---|---|---|
| Données | 4 340 paires image/masque, 6 sources, 3 classes | [`reports/data_audit.json`](../../reports/data_audit.json) |
| Pixels de défauts | moins de 2,5 % | [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb) |
| mIoU hors fond, validation (496 images) | 0,5412 | [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) |
| mIoU hors fond, test (504 images, une seule fois) | 0,5323, intervalle 0,5140 à 0,5512 | [`reports/final_test/report.md`](../../reports/final_test/report.md) |
| IoU en validation | fissure 0,459 ; nid-de-poule 0,623 | [`reports/pipeline/metrics.json`](../../reports/pipeline/metrics.json) |
| PyTorch et ONNX | aucun pixel différent sur 12 images | [`reports/pipeline/parity.json`](../../reports/pipeline/parity.json) |
| Latence vue par le client, staging | médiane 0,61 s ; p95 1,01 s | [`docs/07_monitoring.md`](../../docs/07_monitoring.md) |
| Tests de l'API, en local | 254 sur 254 | exécution du 14/12/2026 |
| CI | 7 jobs sur 7 | exécution 49250529853 |
| Staging | 5 conteneurs sains, 8 alertes | relevé pendant l'audit |

## Sept mots à ne pas confondre

| Mot | Ce qu'il veut dire ici |
|---|---|
| Implémenté | le code existe |
| Configuré | le réglage existe, rien n'a encore tourné |
| Exécuté | lancé au moins une fois |
| Testé | un test ou un contrôle enregistré l'a vérifié |
| Validé en staging | vérifié sur la pile locale `sm-staging` |
| Validé en production | **rien dans ce projet** : aucune production n'est en service |
| Alias `production` | une étiquette MLflow sur R1, pas un déploiement |

## Vocabulaire minimal

| Terme | Définition simple |
|---|---|
| Segmentation | donner une classe à chaque pixel |
| Masque | image où chaque pixel porte sa classe |
| IoU | zone commune divisée par zone totale ; 1 = parfait |
| mIoU hors fond | moyenne des IoU fissure et nid-de-poule |
| Checkpoint | fichier des poids appris pendant l'entraînement |
| ONNX | format de modèle lisible sans PyTorch |
| Empreinte (SHA-256) | code unique d'un fichier ; change si un seul octet change |
| Drift | les données reçues ne ressemblent plus à celles de référence |
| Rollback | revenir à la version précédente |

La suite : [02 audit](02_audit_cahier_des_charges.md), [03 technique](03_explication_technique.md),
[05 questions du jury](05_preparation_soutenance.md), [09 démonstration](09_parcours_demo_complet.md).
