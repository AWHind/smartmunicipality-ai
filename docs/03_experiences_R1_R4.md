# 03 — Expériences R1 à R4 et sélection de R1

Sources : `configs/r1_unet_wce_dice.yaml`, `configs/r2_deeplabv3plus_wce_dice.yaml`,
`configs/r3_unet_wce.yaml`, `configs/r4_unet_dice.yaml`, `src/models/train.py`,
`reports/final_test/` (`selection_by_validation.json`, `val_check.json`, `report.md`,
`bootstrap_paired_differences.csv`).

## 1. Plan expérimental

Les quatre configurations ne diffèrent que par **l'architecture** et **la perte** ; tout le reste
est identique (vérifié en comparant les quatre fichiers YAML) :

> 512 × 512 px · 30 époques maximum · AdamW, lr 3·10⁻⁴, weight decay 10⁻⁴ · cosinus · lots de 8 ·
> patience 8 · augmentation · AMP · encodeur pré-entraîné ImageNet · graine 42 ·
> expérience MLflow `smartmunicipality-roads`.

| Run | Architecture | Encodeur | Perte (`train.loss`) | Poids de classe | Nom du run |
|---|---|---|---|---|---|
| **R1** | U-Net | ResNet-34 | `ce_dice` | oui | `r1_unet_resnet34_wce_dice` |
| R2 | DeepLabV3+ | ResNet-50 | `ce_dice` | oui | `r2_deeplabv3plus_resnet50_wce_dice` |
| R3 | U-Net | ResNet-34 | `ce` | oui | `r3_unet_resnet34_wce` |
| R4 | U-Net | ResNet-34 | `dice` | non | `r4_unet_resnet34_dice` |

Le plan contient **deux comparaisons** :

```mermaid
flowchart LR
  R1["R1<br/>U-Net / R34<br/>WCE + Dice"]
  R2["R2<br/>DeepLabV3+ / R50<br/>WCE + Dice"]
  R3["R3<br/>U-Net / R34<br/>WCE seule"]
  R4["R4<br/>U-Net / R34<br/>Dice seule"]
  R1 <-->|"architecture<br/>(perte identique)"| R2
  R1 <-->|"perte<br/>(architecture identique)"| R3
  R1 <-->|"perte<br/>(architecture identique)"| R4
```

- **R1 face à R2 : architecture.** Même perte ; mais l'architecture **et** l'encodeur changent
  (ResNet-34 → ResNet-50) : la comparaison porte sur deux configurations complètes, pas sur
  l'architecture seule (limite notée dans `reports/final_test/report.md`, § 6).
- **R1, R3, R4 : ablation de la perte.** Même réseau U-Net / ResNet-34 ; on retire tour à tour le
  terme Dice (R3) ou l'entropie croisée pondérée (R4).

## 2. Les trois pertes (`SegLoss` dans `src/models/train.py`)

| Perte | Calcul | Idée |
|---|---|---|
| `ce` (WCE) | entropie croisée pondérée par classe | erreur pixel par pixel ; les poids compensent le déséquilibre fond / défauts |
| `dice` | `DiceLoss("multiclass")` de segmentation-models-pytorch | recouvrement des régions ; peu sensible au nombre de pixels de fond |
| `ce_dice` | somme des deux | combine précision au pixel et recouvrement des régions |

**Poids de classe** (`class_weights`) : wₖ = 1/√(fréquenceₖ), normalisés pour une moyenne de 1,
calculés à partir des comptes de pixels du **train uniquement**. Ils ne s'appliquent qu'à
l'entropie croisée : le code refuse `class_weights: true` avec la perte `dice` seule, ce qui
explique la valeur `false` pour R4.

## 3. Critère de sélection

- **Indicateur** : mIoU de **validation** hors fond (moyenne de l'IoU `crack` et `pothole`),
  calculé à chaque époque ; `best.pt` conserve la meilleure époque (`train.py`).
- **Règle** : le meilleur mIoU de validation est retenu ; le test n'intervient pas.
- **Preuve d'antériorité** : `reports/final_test/selection_by_validation.json` est écrit avant
  l'inférence sur le test (`written_before_test_inference: true`).

## 4. Résultats sur la validation (496 images)

| Run | mIoU val hors fond (enregistré) | Recalculé lors de l'évaluation finale | Écart |
|---|---|---|---|
| **R1** | **0,5412** | 0,5412 | 0 |
| R2 | 0,5190 | 0,5190 | 1,2·10⁻⁷ |
| R4 | 0,5134 | 0,5134 | 1,8·10⁻⁷ |
| R3 | 0,4569 | 0,4569 | 2,6·10⁻⁷ |

(`reports/final_test/val_check.json`.) Le recalcul confirme que le prétraitement utilisé pour
l'évaluation finale est bien celui de l'entraînement. Meilleure époque de R1 : **15**
(`models/onnx/R1_onnx_shapefix_metadata_portable.json`).

**Lecture** :
- la combinaison WCE + Dice (R1) dépasse chacune des pertes seules (R3, R4) ;
- l'entropie croisée seule (R3) est nettement en dessous ;
- à perte égale, U-Net / ResNet-34 (R1) dépasse DeepLabV3+ / ResNet-50 (R2) sur la validation.

> ⚠️ **Non vérifié dans le dépôt** : les courbes d'apprentissage par époque, les meilleures époques
> de R2, R3 et R4, et les sorties détaillées de `evaluate.py` / `compare.py` sur la validation
> (`reports/eval/`, `reports/comparison/`), restées sur Colab / Google Drive. Les métriques par
> époque sont journalisées dans MLflow (`val_miou_fg`, par source), mais la base n'a pas été
> consultée pour cette documentation.

## 5. Résultats sur le test (évaluation unique, 504 images)

Extrait de `reports/final_test/report.md` (périmètre principal `all`) :

| Run | mIoU hors fond [IC 95 %] | Dice hors fond | IoU fissure | IoU nid-de-poule |
|---|---|---|---|---|
| R1 | 0,5323 [0,5140 ; 0,5512] | 0,6943 | 0,5044 | 0,5602 |
| R2 | 0,5396 [0,5200 ; 0,5605] | 0,6982 | 0,4682 | 0,6110 |
| R3 | 0,5060 [0,4917 ; 0,5212] | 0,6699 | 0,4467 | 0,5653 |
| R4 | 0,5106 [0,4813 ; 0,5424] | 0,6760 | 0,5152 | 0,5060 |

Différences appariées du mIoU hors fond (`bootstrap_paired_differences.csv`, périmètre `all`) :

| Comparaison | Écart (A − B) | IC 95 % | p (Holm) | Conclusion du rapport |
|---|---|---|---|---|
| R1 − R2 | −0,0073 | [−0,0216 ; +0,0078] | 0,66 | différence non établie |
| R1 − R3 | +0,0263 | [+0,0138 ; +0,0396] | < 0,001 | R1 meilleur |
| R1 − R4 | +0,0217 | [−0,0024 ; +0,0456] | 0,24 | différence non établie |
| R2 − R3 | +0,0336 | [+0,0168 ; +0,0498] | < 0,001 | R2 meilleur |
| R2 − R4 | +0,0290 | [+0,0125 ; +0,0443] | < 0,001 | R2 meilleur |
| R3 − R4 | −0,0046 | [−0,0307 ; +0,0210] | 0,69 | différence non établie |

Le classement est le même sur les périmètres `low_risk` et `no_near_dup`.

## 6. Pourquoi R1 reste le modèle retenu alors que R2 est légèrement devant sur le test

1. **Règle méthodologique** : le test sert à **estimer** la performance du modèle choisi, pas à
   choisir. Choisir R2 parce qu'il est devant sur le test réutiliserait le test pour la sélection
   et rendrait son score optimiste.
2. **L'écart n'est pas établi** : R1 − R2 = −0,0073, IC 95 % contenant 0, p de Holm = 0,66.
3. **Profils complémentaires** : R1 est meilleur sur les fissures (IoU 0,504 contre 0,468), R2 sur
   les nids-de-poule (0,611 contre 0,560).
4. **Coût** : R1 compte 24 436 659 paramètres et un checkpoint de 97,9 Mo, contre 107,1 Mo pour R2
   (`reports/dvc_audit/dvc_audit_report.md`) — un modèle plus léger pour un service sur CPU.

## Validation croisée

Elle n'a **pas** été faite. Ce qui la remplace, et ce qui manque :

| Question | Réponse |
|---|---|
| Pourquoi des splits fixes ? | ce sont ceux publiés avec Pothole Mix : les résultats restent comparables |
| Pourquoi pas un découpage aléatoire ? | des images proches, issues des mêmes scènes, se retrouveraient des deux côtés et gonfleraient les scores |
| Combien cela coûterait-il ? | 5 entraînements par configuration, soit 20 au lieu de 4, d'environ une heure de GPU chacun ou plus |
| Comment l'incertitude est-elle estimée ? | bootstrap apparié sur le test (10 000 tirages), intervalles à 95 %, correction de Holm |
| Que ne mesure-t-on pas ? | la variation due à l'entraînement lui-même (graine, découpage) : un seul entraînement par configuration |

Pour la faire un jour : découper par groupes de scènes proches (`reports/near_duplicates.csv`), jamais par image.

## 7. Limites (reprises de `reports/final_test/report.md`, § 6)

- R1 et R2 diffèrent à la fois par l'architecture et par l'encodeur.
- Environnements d'entraînement différents (Colab pour R1, R2 et le début de R3 ; Kaggle pour la
  fin de R3 et R4).
- Images redimensionnées à 512 × 512 sans conserver le format.
- Les nids-de-poule du test viennent presque tous de `pothole600` ; `cnr-road-dataset` n'a qu'une
  image (score par source non interprétable).
- Images non indépendantes (scènes proches, quasi-doublons) : IC probablement trop étroits ;
  p-valeurs descriptives.
- `low_risk` et `no_near_dup` reposent sur des heuristiques : le risque de fuite est réduit, pas
  supprimé.

## 8. Critères de réussite

Le Cahier des Charges demande de définir des métriques de succès. Celles du projet, avec leur résultat :

| Question | Critère | Fixé avant la mesure ? | Résultat |
|---|---|---|---|
| Quel modèle retenir ? | meilleur mIoU hors fond en **validation** | oui (§ 3) | R1 : 0,5412 |
| L'export ONNX est-il fidèle ? | écart maximal des logits ≤ 10⁻³, accord des pixels ≥ 99,5 % | oui ([04](04_pytorch_vers_onnx.md)) | 9,6·10⁻⁵ ; 100 % |
| Une version peut-elle être déployée ? | conteneurs sains, modèle chargé, `/predict` protégé | oui ([06](06_deploiement.md)) | staging conforme |
| Un nouveau modèle peut-il remplacer R1 ? | mIoU de validation supérieur à 0,5412, comparé aussi par source | oui ([08](08_reentrainement.md)) | aucun candidat à ce jour |

> ⚠️ Aucun **niveau minimal** de mIoU n'avait été fixé au départ. Un seuil choisi après coup ne prouverait rien : le bon
> niveau est à définir avec une commune, sur de vraies photos.
