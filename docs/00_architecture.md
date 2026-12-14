# 00 — Architecture du système

## Vue d'ensemble

```mermaid
flowchart TB
  subgraph DEV["Code et données"]
    GIT[("Git / GitHub<br/>code, configurations, fichiers .dvc")]
    DVC[("DVC + Google Drive<br/>images, masques, modèles")]
  end
  subgraph ML["Modèle"]
    PIPE["Pipeline DVC<br/>prepare, train, evaluate, export_onnx"]
    MLF[("MLflow<br/>expériences + Model Registry")]
  end
  subgraph ORCH["Orchestration Prefect"]
    ING["ingestion"]
    CTRL["pipeline"]
    DRIFT["drift"]
    RET["retraining<br/>demande, puis accord humain"]
  end
  subgraph CICD["GitHub Actions"]
    CI["CI à chaque push"]
    CD["CD<br/>désactivé par défaut"]
  end
  REG[("Registre Docker")]
  subgraph SERV["Staging, puis production (Docker Compose)"]
    WEB["Frontend Next.js"]
    API["API FastAPI<br/>ONNX Runtime CPU"]
    DB[("SQLite + fichiers")]
  end
  subgraph MON["Surveillance"]
    PROM["Prometheus<br/>alertes"]
    GRAF["Grafana"]
  end
  USER(["Utilisateur"]) --> WEB --> API --> DB
  WEB -.->|"connexion"| SUPA["Supabase Auth"]
  GIT --> CI --> CD --> REG --> SERV
  DVC --> PIPE --> MLF
  PIPE -->|"model.onnx"| CD
  CTRL --> PIPE
  ING -->|"lot accepté"| RET
  DRIFT -->|"drift"| RET
  RET -.->|"si approuvé"| PIPE
  API -->|"métriques"| PROM --> GRAF
  API -->|"journaux JSON"| DRIFT -->|"résultat"| PROM
```

Les flèches en pointillés dépendent d'une personne : connexion de l'utilisateur, accord pour réentraîner.

## Composants

| Composant | Outil | Rôle | Détails |
|---|---|---|---|
| Données et modèles | DVC, Google Drive | versions et empreintes | [05](05_dvc_et_mlflow.md) |
| Expériences, registre | MLflow (SQLite) | comparaison R1–R4, alias `candidate` / `staging` / `production` | [05](05_dvc_et_mlflow.md) |
| Pipeline | DVC, `params.yaml` | préparation, entraînement, évaluation, export | [01](01_pipeline_ml_bout_en_bout.md) |
| Orchestration | Prefect | 4 flows planifiés | [README](../README.md#orchestration-prefect) |
| API | FastAPI, ONNX Runtime | segmentation et inspections | [backend](../backend/README.md) |
| Interface | Next.js, Supabase | analyse, suivi, carte | [README](../README.md) |
| Intégration et déploiement | GitHub Actions, Docker Compose | tests, images, staging, production, rollback | [06](06_deploiement.md) |
| Surveillance | Prometheus, Grafana, Evidently | métriques, alertes, drift | [07](07_monitoring.md) |

## Choix techniques

| Choix | Raison |
|---|---|
| ONNX Runtime CPU dans l'API, sans PyTorch | image plus légère, aucun GPU nécessaire en production |
| FP32 plutôt qu'INT8 | modèle déjà validé et servi ; INT8 reste disponible (−0,0033 de mIoU) |
| Modèle copié dans l'image Docker | code et modèle changent et reviennent en arrière ensemble |
| Empreinte SHA-256 vérifiée au démarrage | l'API ne sert jamais un modèle inattendu |
| Alias MLflow plutôt que *stages* | les *stages* sont dépréciés depuis MLflow 2.9 |
| Prefect plutôt qu'Airflow | fonctionne sous Windows, sans infrastructure dédiée |
| Réentraînement soumis à un accord | coût GPU ; un drift ne prouve pas une baisse de qualité |
| Métriques sur un port interne | jamais accessibles depuis le navigateur |
| Test de drift écrit avec SciPy, Evidently pour le rapport visuel | Evidently 0.7.23 est incompatible avec pandas 3, utilisé par le projet |
