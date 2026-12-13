# Documentation technique — SmartMunicipality-AI

Cette documentation décrit le pipeline de Machine Learning **tel qu'il est implémenté** dans ce
dépôt : chaque affirmation renvoie au script (`src/`), à la configuration (`configs/`) ou au
rapport (`reports/`) qui la justifie. Rien n'y est recalculé : les chiffres sont recopiés des
rapports existants.

## Parcours de lecture conseillé

| Ordre | Document | Question à laquelle il répond |
|---|---|---|
| 1 | [01 — Pipeline ML de bout en bout](01_pipeline_ml_bout_en_bout.md) | Quelles sont les étapes, dans quel ordre, avec quels scripts et quelles protections ? |
| 2 | [03 — Expériences R1 à R4](03_experiences_R1_R4.md) | Qu'a-t-on comparé, comment, et pourquoi R1 a-t-il été retenu ? |
| 3 | [04 — De PyTorch à ONNX (FP32 / INT8)](04_pytorch_vers_onnx.md) | Comment le modèle retenu est-il devenu un modèle servi par l'API ? |
| 4 | [05 — DVC et MLflow](05_dvc_et_mlflow.md) | Comment les données, les modèles et les expériences sont-ils versionnés et tracés ? |

Documents de référence par dossier :

| Dossier | Document |
|---|---|
| Code du pipeline | [`src/README.md`](../src/README.md) — rôle de chaque module, commande, entrées / sorties |
| Modèles | [`models/README.md`](../models/README.md) — fichiers ONNX, checkpoints, métadonnées, empreintes |
| Rapports | [`reports/README.md`](../reports/README.md) — quel script a produit quel rapport, sur quel split |
| Application | [`README.md`](../README.md) (racine) et [`backend/README.md`](../backend/README.md) |

> Le numéro 02 (données, audit et préparation) est réservé à une étape ultérieure ; les
> données sont déjà présentées dans le document 01 (§ 2).

## Vue d'ensemble en une figure

```mermaid
flowchart LR
  D[(Pothole Mix v2<br/>DVC)] --> P[Audit, masques,<br/>contrôle des fuites]
  P --> T[Entraînement R1–R4<br/>Colab GPU + MLflow]
  T --> V[Sélection sur la<br/>VALIDATION : R1]
  V --> F[Évaluation finale<br/>Test, une seule fois]
  V --> O[Export ONNX<br/>parité, FP32 / INT8]
  O --> R[(MLflow Registry)]
  O --> A[API FastAPI<br/>ONNX Runtime]
  A --> W[Application Next.js]
```

## Conventions de cette documentation

- **Vérifié** : constaté dans le code ou dans un rapport du dépôt (le fichier est cité).
- **Non vérifié** / **absent** : signalé explicitement par un encadré « ⚠️ ». C'est le cas des
  éléments restés hors du dépôt (sorties d'évaluation de chaque run sur Colab, base MLflow
  d'origine sur Google Drive…).
- Les **données du split Test** ne sont jamais consultées pour cette documentation : seuls les
  résultats agrégés déjà écrits dans `reports/final_test/` sont cités.
