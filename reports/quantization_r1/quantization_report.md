# Quantification INT8 de R1 (ONNX Runtime, statique QDQ) — expérience 1

## Méthode

- Source : `models/onnx/R1_unet_resnet34_shapefix.onnx` (FP32, SHA256 `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7`)
- Pré-traitement du graphe : onnxruntime.quantization.shape_inference.quant_pre_process (défauts) → `models/onnx/R1_unet_resnet34_fp32_qpreproc.onnx` (écart de sortie vs source : 0.0)
- Quantification statique QDQ : activations QUInt8, poids QInt8, per_channel=True, reduce_range=True, calibration MinMax, opérateurs : défaut ORT (tous les opérateurs supportés), exclusions : []
- reduce_range=True : la présence de VNNI n'a pas pu être vérifiée avec les outils disponibles ; choix prudent recommandé par la documentation ORT (poids sur 7 bits).
- Tentatives : [{"attempt": 1, "extra_options": {"CalibMaxIntermediateOutputs": 1}, "result": "échec : ValueError('No data is collected.') dans MinMaxCalibrater.collect_data (ORT 1.32 vide les sorties sans calculer les plages) ; aucun modèle INT8 produit ; journal reports/quantization_r1/quantize.log"}, {"attempt": 2, "extra_options": {}, "result": "voir ce fichier"}]
- Modèle INT8 : `models/onnx/R1_unet_resnet34_int8.onnx` (SHA256 `a743fe62ae954c026d0ab3492432304baaf1d24eb14b28931f2589d839e4ad5f`), `check_model(full_check)` OK, chargement ORT OK, formes déclarées ['batch', 3, 512, 512] → ['batch', 3, 512, 512], réelles batch 1 [1, 3, 512, 512], batch 2 [2, 3, 512, 512]

## Données (validation uniquement)

- Séparation : par source : permutation numpy default_rng(seed) ; n_cal = max(1, round(fraction × n_source)), au moins 1 image d'évaluation par source ; ensembles disjoints ; graine 20261125, fraction 0.13
- Calibration : 65 images · Évaluation : 431 images (listes : `calibration_images.csv`, `evaluation_images.csv`)
- Par source (validation / calibration / évaluation) : cnr-road-dataset 2/1/1 ; crack500 50/6/44 ; cracks-and-potholes-in-road 200/26/174 ; edmcrack600 60/8/52 ; gaps384 4/1/3 ; pothole600 180/23/157
- Prétraitement : SegDataset('val') : PIL RGB sans EXIF -> resize 512×512 bilinéaire -> /255 -> normalisation ImageNet -> NCHW float32 ; masque au plus proche voisin

## Opérateurs

- Graphe QDQ : {'QuantizeLinear': 74, 'DequantizeLinear': 168, 'Conv': 47, 'Shape': 10, 'Gather': 10, 'Unsqueeze': 10, 'MaxPool': 1, 'Concat': 14, 'Add': 16, 'Slice': 5, 'Resize': 5}
- Graphe exécuté par ORT (fusions) : {'QuantizeLinear': 1, 'Transpose': 11, 'QLinearConv': 47, 'NhwcMaxPool': 1, 'QLinearAdd': 16, 'DequantizeLinear': 11, 'Shape': 10, 'Slice': 5, 'Gather': 15, 'Unsqueeze': 10, 'Concat': 10, 'Resize': 5, 'QLinearConcat': 4}

## Résultats FP32 vs INT8 (mêmes images, mêmes options ORT)

| Mesure | ONNX FP32 | ONNX INT8 | Δ (INT8 − FP32) |
|---|---|---|---|
| miou_fg | 0.5355 | 0.5322 | -0.0033 |
| dice_fg | 0.6946 | 0.6925 | -0.0021 |
| precision_fg | 0.6541 | 0.6644 | +0.0103 |
| recall_fg | 0.7531 | 0.7329 | -0.0202 |
| miou_all | 0.6860 | 0.6838 | -0.0022 |
| pixel_acc | 0.9872 | 0.9872 | +0.0001 |
| iou_background | 0.9870 | 0.9871 | +0.0001 |
| iou_crack | 0.4629 | 0.4697 | +0.0068 |
| iou_pothole | 0.6080 | 0.5946 | -0.0134 |
| taille (Mo) | 97.7 | 24.7 | ÷3.96 |
| mémoire de travail max (Mo, processus seul) | 345 | 167 | -177 |
| latence moyenne (ms) | 401.4 | 274.0 | -127.4 |
| latence médiane (ms) | 383.4 | 299.1 | -84.3 |
| latence p95 (ms) | 632.9 | 448.1 | -184.7 |
| écart-type (ms) | 135.2 | 134.1 | -1.1 |
| FPS (1/moyenne) | 2.5 | 3.6 | +1.2 |

Pixels dont la classe change : 152,537 / 112,984,064 (accord 99.865 %) ; images touchées 431 / 431 ; matrice FP32→INT8 [[110269223, 8589, 14332], [67518, 884151, 318], [61653, 127, 1678153]] (lignes FP32, colonnes INT8 ; background, crack, pothole).

mIoU fg par source (FP32 → INT8) : cnr-road-dataset (n=1) 0.8005 → 0.8050 ; crack500 (n=44) 0.6202 → 0.6222 ; cracks-and-potholes-in-road (n=174) 0.4423 → 0.4429 ; edmcrack600 (n=52) 0.4609 → 0.4647 ; gaps384 (n=3) 0.0877 → 0.0897 ; pothole600 (n=157) 0.6506 → 0.6324

Benchmark : 12th Gen Intel(R) Core(TM) i7-1255U, GUID du mode de gestion de l’alimentation : 381b4222-f694-41f0-9685-ff5bb260df2e  (Utilisation normale), secteur vérifié 7 fois ; ORT 1.32.0, 10 threads, ORT_SEQUENTIAL, ORT_ENABLE_ALL ; batch 1 ; modèle seul (sans lecture, prétraitement ni argmax) ; chauffe 20, 5 tours × 20 mesures, alterné, ordre inversé à chaque tour. Gain de latence FP32/INT8 : ×1.46 (moyennes), ×1.28 (médianes).

## Verdict (critères fixés avant l'exécution)

- Perte de mIoU fg ≤ 0.01 : True
- Accord des pixels ≥ 0.99 : True
- Gain de latence moyen ≥ ×1.1 : True
- **Candidat pour l'étape suivante : True**

## Limites

- L'ensemble d'évaluation fait partie de la validation, déjà utilisée pour la sélection de R1 et l'arrêt anticipé : les valeurs absolues sont optimistes ; seule la comparaison FP32 / INT8 (mêmes images) est interprétable ici. Aucune donnée de test utilisée.
- Une seule configuration évaluée (pas d'ajustement sur l'évaluation) ; calibration sur 65 images.
- Benchmark sur un seul portable, processus d'arrière-plan actifs ; modèle seul.
- Mémoire : working set maximal d'un processus Python isolé (inclut l'interpréteur et ORT), mesure indicative.
- Opérateurs restés en FP32 : voir la ligne « Graphe exécuté par ORT » (Resize, opérations de forme, Concat de forme).
