# Export ONNX et parité — R1 (unet+resnet34, ce_dice)

- Checkpoint source : `H:/Mon Drive/smartmunicipality-runs/runs/r1_unet_resnet34_wce_dice_20261123-032536/best.pt` (SHA256 `55ee7570aac501e74b5f4d916e66cdb94ac733af801196d541ba54d5dd1c6957`)
- Run MLflow `69a484f53cef4da881c2afa05abd6568` · époque 15 · mIoU val (fond exclu) 0.5412 · données `efebef2d85152157d12e2283f78866b9.dir`
- ONNX : `models/onnx/R1_unet_resnet34.onnx` (opset 17, 97,745,493 octets, SHA256 `5351a54133b4b8f9cab59532c5f3fb4f0b54717f291f50cb1e0791da988e0b1d`)
- Exporté le 2026-11-24T09:18:42.278837+00:00 · commit `039eaa4` (worktree propre : False)
- Versions : torch 2.15.0+cpu, onnx 1.23.2, onnxruntime 1.32.0, smp 0.6.0
- `onnx.checker.check_model(full_check=True)` : OK ; chargement ONNX Runtime (CPU) : OK

## Entrée / sortie

- Entrée `input` float32 ['batch', 3, 512, 512] (NCHW, RGB) ; sortie `logits` ['batch', 3, 'batch', 'Convlogits_dim_3'] ; masque = argmax(axe 1)
- Prétraitement : PIL sans EXIF → resize 512×512 bilinéaire (OpenCV) → /255 → normalisation ImageNet → CHW

## Parité PyTorch / ONNX Runtime

Seuils fixés avant l'exécution : `max_abs_logit_diff` 0.001, `mean_abs_logit_diff` 0.0001, `max_rel_diff_where_abs_ge_1` 0.001, `normalized_max_error` 0.0001, `cosine_similarity_min` 0.999999, `pixel_agreement_min_per_image` 0.995, `preprocessing_max_abs_diff` 0.0001

FP32 dans les deux moteurs : seuls l'ordre des accumulations et les noyaux (oneDNN pour PyTorch, MLAS pour ONNX Runtime) diffèrent ; écarts attendus 1e-6 à 1e-4 sur des logits de l'ordre de 10. Les seuils laissent 1 à 2 ordres de grandeur de marge tout en restant très inférieurs aux écarts qui changeraient une décision (marges top1-top2 typiquement > 0,1). Accord des masques >= 99,5 % : cible du guide (§ 18.2). Seuils fixés avant l'exécution, jamais ajustés.

| Jeu | max abs | moyenne abs | max relative (\|x\|≥1) | similarité cosinus | accord pixels |
|---|---|---|---|---|---|
| synthétique `normal_seed0_0` [1, 3, 512, 512] | 2.432e-05 | 9.527e-07 | 4.916e-06 | 1.000000000 | 100.0000 % |
| synthétique `normal_seed0_1` [1, 3, 512, 512] | 2.480e-05 | 1.046e-06 | 4.368e-06 | 1.000000000 | 100.0000 % |
| synthétique `normal_seed0_2` [1, 3, 512, 512] | 2.098e-05 | 9.811e-07 | 4.294e-06 | 1.000000000 | 100.0000 % |
| synthétique `normal_seed0_3` [1, 3, 512, 512] | 2.098e-05 | 1.032e-06 | 3.644e-06 | 1.000000000 | 100.0000 % |
| synthétique `zeros` [1, 3, 512, 512] | 8.106e-06 | 1.477e-06 | 2.352e-06 | 1.000000000 | 100.0000 % |
| synthétique `normal_batch2` [2, 3, 512, 512] | 2.766e-05 | 1.074e-06 | 6.983e-06 | 1.000000000 | 100.0000 % |
| val `cnr-road-dataset/007.jpg` | 2.575e-05 | 1.204e-06 | 7.595e-06 | 1.000000000 | 100.0000 % (0 px) |
| val `cnr-road-dataset/010.jpg` | 2.354e-05 | 1.369e-06 | 1.995e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `crack500/20160222_080850.jpg` | 1.025e-05 | 8.553e-07 | 7.648e-06 | 1.000000000 | 100.0000 % (0 px) |
| val `crack500/20160222_115224.jpg` | 1.431e-05 | 8.691e-07 | 8.682e-06 | 1.000000000 | 100.0000 % (0 px) |
| val `cracks-and-potholes-in-road/919567_RS_290_290RS294095_31286.jpg` | 4.148e-05 | 1.479e-06 | 8.634e-06 | 1.000000000 | 100.0000 % (0 px) |
| val `cracks-and-potholes-in-road/919629_RS_290_290RS294095_31595.jpg` | 9.584e-05 | 1.450e-06 | 3.009e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `edmcrack600/011.png` | 4.673e-05 | 1.290e-06 | 2.462e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `edmcrack600/024.png` | 5.960e-05 | 1.430e-06 | 1.285e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `gaps384/valid_0005.jpg` | 3.004e-05 | 1.138e-06 | 1.460e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `gaps384/valid_0009.jpg` | 2.527e-05 | 1.016e-06 | 1.502e-05 | 1.000000000 | 100.0000 % (0 px) |
| val `pothole600/0000.png` | 2.193e-05 | 1.014e-06 | 9.735e-06 | 1.000000000 | 100.0000 % (0 px) |
| val `pothole600/0001.png` | 2.050e-05 | 9.563e-07 | 6.330e-06 | 1.000000000 | 100.0000 % (0 px) |

Validation (12 images, 2 premières images de chaque source du split val, ordre du manifeste (règle fixée à l'avance)) : max abs 9.584e-05, moyenne abs 1.173e-06, cosinus min 1.000000000, accord moyen 100.00000 % (min 100.00000 %), 0 pixels différents sur 3,145,728.
Prétraitement de référence (numpy/OpenCV) vs SegDataset : écart max 4.768e-07.

**Verdict** : synthétique ✅ · validation ✅ · prétraitement ✅ · aucun accès au split test.

## Benchmark CPU

Conditions : Intel64 Family 6 Model 154 Stepping 4, GenuineIntel (12 CPU logiques), Windows-11-10.0.26300-SP0 ; threads torch 10 / ORT intra 10 ; batch 1 ; 1re image de validation (data/validation/cnr-road-dataset/images/007.jpg), [1,3,512,512] float32, prétraitement identique ; modèle seul (sans lecture d'image, prétraitement ni argmax) ; 2 tours alternés de 50 mesures après 20 de chauffe.

| Moteur | moyenne (ms) | médiane | p95 | min | écart-type | FPS (1/moyenne) |
|---|---|---|---|---|---|---|
| PyTorch FP32 | 789.0 | 720.2 | 1185.6 | 560.1 | 192.4 | 1.27 |
| ONNX Runtime FP32 | 521.2 | 464.1 | 807.5 | 293.7 | 182.2 | 1.92 |

Rapport des moyennes PyTorch / ORT : 1.51. Tailles : best.pt 97,922,003 o ; ONNX 97,745,493 o ; 24,436,659 paramètres.

## Limites

- Parité vérifiée sur 6 entrées synthétiques et 12 images de validation (règle fixe), pas sur tout le jeu ; aucune métrique de segmentation recalculée.
- Axes spatiaux fixes (512×512) ; seul l'axe batch est dynamique.
- Exporteur historique (dynamo=False) : obsolète dans torch 2.15 mais fonctionnel.
- Latences mesurées sur un seul poste, modèle seul ; la latence de l'API inclura lecture, prétraitement et post-traitement.
- Pas de quantification INT8 à cette étape.

Figures : `figures/masks_pytorch_vs_onnx_val.png` (masques seuls, sans image du dataset), `figures/logit_absdiff_hist_val.png`.
