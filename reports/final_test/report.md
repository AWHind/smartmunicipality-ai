# Évaluation finale sur le Test set — R1, R2, R3, R4

- Date (UTC) : 2026-11-24T02:44:48.206659+00:00 · commit `039eaa4` · données `efebef2d85152157d12e2283f78866b9.dir`
- Machine : cpu · torch 2.15.0+cpu · 10 threads
- Périmètres : all = 504 (principal), low_risk = 387, no_near_dup = 353 (secondaires)
- Bootstrap apparié stratifié par source : B = 10000, graine 20261124, IC 95 %

## 1. Choix du modèle (fait sur la VALIDATION, avant le test)

Meilleur selon la validation : **R1 U-Net/R34 WCE+Dice** (mIoU val 0.5412). Le test ne modifie pas ce choix.

Contrôle du prétraitement (mIoU de validation recalculé / enregistré) :

| Modèle | recalculé | enregistré | écart |
|---|---|---|---|
| R1 U-Net/R34 WCE+Dice | 0.541203 | 0.541203 | 0.0e+00 |
| R2 DeepLabV3+/R50 WCE+Dice | 0.518992 | 0.518992 | 1.2e-07 |
| R3 U-Net/R34 WCE | 0.456919 | 0.456919 | 2.6e-07 |
| R4 U-Net/R34 Dice | 0.513421 | 0.513421 | 1.8e-07 |

## 2. Résultats — périmètre `all` (504 images)

| Modèle | mIoU fg | Dice fg (=F1) | Précision fg | Rappel fg | mIoU 3 cl. | Exactitude | IoU fissure | IoU nid |
|---|---|---|---|---|---|---|---|---|
| R1 U-Net/R34 WCE+Dice | 0.5323 | 0.6943 | 0.6450 | 0.7555 | 0.6784 | 0.9714 | 0.5044 | 0.5602 |
| R2 DeepLabV3+/R50 WCE+Dice | 0.5396 | 0.6982 | 0.6433 | 0.7877 | 0.6836 | 0.9726 | 0.4682 | 0.6110 |
| R3 U-Net/R34 WCE | 0.5060 | 0.6699 | 0.5625 | 0.8471 | 0.6588 | 0.9659 | 0.4467 | 0.5653 |
| R4 U-Net/R34 Dice | 0.5106 | 0.6760 | 0.6819 | 0.6747 | 0.6639 | 0.9713 | 0.5152 | 0.5060 |

IC bootstrap du mIoU fg :

- R1 U-Net/R34 WCE+Dice : 0.5323 [0.5140 ; 0.5512]
- R2 DeepLabV3+/R50 WCE+Dice : 0.5396 [0.5200 ; 0.5605]
- R3 U-Net/R34 WCE : 0.5060 [0.4917 ; 0.5212]
- R4 U-Net/R34 Dice : 0.5106 [0.4813 ; 0.5424]

## 2. Résultats — périmètre `low_risk` (387 images)

| Modèle | mIoU fg | Dice fg (=F1) | Précision fg | Rappel fg | mIoU 3 cl. | Exactitude | IoU fissure | IoU nid |
|---|---|---|---|---|---|---|---|---|
| R1 U-Net/R34 WCE+Dice | 0.5332 | 0.6951 | 0.6482 | 0.7524 | 0.6772 | 0.9667 | 0.5061 | 0.5602 |
| R2 DeepLabV3+/R50 WCE+Dice | 0.5403 | 0.6988 | 0.6471 | 0.7806 | 0.6828 | 0.9693 | 0.4696 | 0.6110 |
| R3 U-Net/R34 WCE | 0.5072 | 0.6711 | 0.5630 | 0.8501 | 0.6579 | 0.9610 | 0.4491 | 0.5653 |
| R4 U-Net/R34 Dice | 0.5117 | 0.6770 | 0.6873 | 0.6703 | 0.6628 | 0.9661 | 0.5174 | 0.5060 |

IC bootstrap du mIoU fg :

- R1 U-Net/R34 WCE+Dice : 0.5332 [0.5145 ; 0.5527]
- R2 DeepLabV3+/R50 WCE+Dice : 0.5403 [0.5203 ; 0.5619]
- R3 U-Net/R34 WCE : 0.5072 [0.4919 ; 0.5235]
- R4 U-Net/R34 Dice : 0.5117 [0.4818 ; 0.5435]

## 2. Résultats — périmètre `no_near_dup` (353 images)

| Modèle | mIoU fg | Dice fg (=F1) | Précision fg | Rappel fg | mIoU 3 cl. | Exactitude | IoU fissure | IoU nid |
|---|---|---|---|---|---|---|---|---|
| R1 U-Net/R34 WCE+Dice | 0.5373 | 0.6987 | 0.6495 | 0.7595 | 0.6791 | 0.9642 | 0.5137 | 0.5610 |
| R2 DeepLabV3+/R50 WCE+Dice | 0.5427 | 0.7011 | 0.6480 | 0.7859 | 0.6837 | 0.9670 | 0.4747 | 0.6108 |
| R3 U-Net/R34 WCE | 0.5090 | 0.6728 | 0.5637 | 0.8550 | 0.6581 | 0.9581 | 0.4525 | 0.5655 |
| R4 U-Net/R34 Dice | 0.5158 | 0.6805 | 0.6885 | 0.6765 | 0.6645 | 0.9635 | 0.5258 | 0.5057 |

IC bootstrap du mIoU fg :

- R1 U-Net/R34 WCE+Dice : 0.5373 [0.5182 ; 0.5572]
- R2 DeepLabV3+/R50 WCE+Dice : 0.5427 [0.5220 ; 0.5644]
- R3 U-Net/R34 WCE : 0.5090 [0.4937 ; 0.5249]
- R4 U-Net/R34 Dice : 0.5158 [0.4852 ; 0.5474]

## 3. Par source (mIoU fond exclu, périmètre all)

| Source (n) | R1 U-Net/R34 WCE+Dice | R2 DeepLabV3+/R50 WCE+Dice | R3 U-Net/R34 WCE | R4 U-Net/R34 Dice |
|---|---|---|---|---|
| cnr-road-dataset (1) | 0.5931 | 0.6461 | 0.6889 | 0.5165 |
| crack500 (200) | 0.5446 | 0.5095 | 0.4838 | 0.5541 |
| cracks-and-potholes-in-road (35) | 0.1975 | 0.2054 | 0.1770 | 0.1967 |
| edmcrack600 (60) | 0.4544 | 0.4315 | 0.4033 | 0.4557 |
| gaps384 (28) | 0.2911 | 0.3370 | 0.3561 | 0.2743 |
| pothole600 (180) | 0.5625 | 0.6126 | 0.5684 | 0.5081 |

## 4. Différences appariées (mIoU fg, périmètre all)

| A − B | différence | IC | p bootstrap | p Holm |
|---|---|---|---|---|
| R1 U-Net/R34 WCE+Dice − R2 DeepLabV3+/R50 WCE+Dice | -0.0073 | [-0.0216 ; 0.0078] | 0.3310 | 0.6620 |
| R1 U-Net/R34 WCE+Dice − R3 U-Net/R34 WCE | 0.0263 | [0.0138 ; 0.0396] | 0.0000 | 0.0000 |
| R1 U-Net/R34 WCE+Dice − R4 U-Net/R34 Dice | 0.0217 | [-0.0024 ; 0.0456] | 0.0802 | 0.2406 |
| R2 DeepLabV3+/R50 WCE+Dice − R3 U-Net/R34 WCE | 0.0336 | [0.0168 ; 0.0498] | 0.0000 | 0.0000 |
| R2 DeepLabV3+/R50 WCE+Dice − R4 U-Net/R34 Dice | 0.0290 | [0.0125 ; 0.0443] | 0.0000 | 0.0000 |
| R3 U-Net/R34 WCE − R4 U-Net/R34 Dice | -0.0046 | [-0.0307 ; 0.0210] | 0.6900 | 0.6900 |

## 5. Analyse (générée à partir des chiffres ci-dessus)

- Classement test (all, mIoU fg) : R2 DeepLabV3+/R50 WCE+Dice (0.5396) > R1 U-Net/R34 WCE+Dice (0.5323) > R4 U-Net/R34 Dice (0.5106) > R3 U-Net/R34 WCE (0.5060).
- Classement validation : R1 U-Net/R34 WCE+Dice (0.5412) > R2 DeepLabV3+/R50 WCE+Dice (0.5190) > R4 U-Net/R34 Dice (0.5134) > R3 U-Net/R34 WCE (0.4569).
- R1 U-Net/R34 WCE+Dice vs R2 DeepLabV3+/R50 WCE+Dice : écart -0.0073 ; l'IC contient 0 : différence non établie.
- R1 U-Net/R34 WCE+Dice vs R3 U-Net/R34 WCE : écart 0.0263 ; l'IC exclut 0.
- R1 U-Net/R34 WCE+Dice vs R4 U-Net/R34 Dice : écart 0.0217 ; l'IC contient 0 : différence non établie.
- R2 DeepLabV3+/R50 WCE+Dice vs R3 U-Net/R34 WCE : écart 0.0336 ; l'IC exclut 0.
- R2 DeepLabV3+/R50 WCE+Dice vs R4 U-Net/R34 Dice : écart 0.0290 ; l'IC exclut 0.
- R3 U-Net/R34 WCE vs R4 U-Net/R34 Dice : écart -0.0046 ; l'IC contient 0 : différence non établie.
- Périmètre low_risk : classement identique (R2 DeepLabV3+/R50 WCE+Dice > R1 U-Net/R34 WCE+Dice > R4 U-Net/R34 Dice > R3 U-Net/R34 WCE).
- Périmètre no_near_dup : classement identique (R2 DeepLabV3+/R50 WCE+Dice > R1 U-Net/R34 WCE+Dice > R4 U-Net/R34 Dice > R3 U-Net/R34 WCE).

## 6. Limites

- R1 et R2 diffèrent par l'architecture ET l'encodeur (ResNet-34 / ResNet-50) : la comparaison porte sur des configurations complètes.
- Environnements d'entraînement différents : R1, R2 et R3 (ép. 1-20) sur Colab ; R3 (ép. 21-30) et R4 sur Kaggle (versions de torch / cuDNN différentes).
- Métriques calculées à 512×512 (images redimensionnées sans conserver le format) : chaque image pèse le même nombre de pixels, quelle que soit sa taille d'origine.
- La classe nid-de-poule du test provient presque entièrement de pothole600 (180 images) ; cnr-road-dataset n'a qu'une image (score par source non interprétable).
- Deux paires d'images pothole600 identiques comptent double dans le test.
- Bootstrap : les images ne sont pas indépendantes (scènes proches, quasi-doublons) ; les IC sont probablement trop étroits. Les p-valeurs sont descriptives (correction de Holm par métrique).
- Les sous-ensembles low_risk / no_near_dup reposent sur des heuristiques (temps de prise de vue, dHash ≤ 4) : ils réduisent le risque de fuite sans le supprimer.
- Latence mesurée sur CPU (batch 1, modèle seul, sans prétraitement ni E/S).
