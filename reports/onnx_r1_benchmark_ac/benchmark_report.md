# Benchmark CPU sur secteur — R1 (PyTorch FP32 vs ONNX Runtime FP32)

- Date : 2026-11-24T09:29:20.881704+00:00
- CPU : 12th Gen Intel(R) Core(TM) i7-1255U (12 CPU logiques) · Windows-11-10.0.26300-SP0
- Plan d'alimentation : GUID du mode de gestion de l’alimentation : 381b4222-f694-41f0-9685-ff5bb260df2e  (Utilisation normale) (non modifié)
- Secteur vérifié 7 fois (avant, avant chaque tour, à la fin) : toujours connecté ; batterie 81 % → 82 %
- Processus d'arrière-plan : non fermés (Chrome, Google Drive, VS Code actifs)
- torch 2.15.0+cpu (10 threads) · onnxruntime 1.32.0 (10 threads intra-op, ORT_SEQUENTIAL, ORT_ENABLE_ALL) · FP32 pour les deux moteurs
- Entrée : data/validation/cnr-road-dataset/images/007.jpg prétraitée (SegDataset val) -> [1,3,512,512] float32 ; modèle seul : sans lecture d'image, prétraitement ni argmax ; masques identiques sur cette entrée : True
- Protocole : chauffe 20 passes par moteur, puis 5 tours × 20 mesures par moteur, alterné ; ordre des moteurs inversé à chaque tour

| Moteur | moyenne (ms) | médiane | p95 | min | max | écart-type | FPS (moyenne) | FPS (médiane) |
|---|---|---|---|---|---|---|---|---|
| PyTorch FP32 | 440.4 | 436.7 | 527.9 | 317.5 | 746.7 | 66.7 | 2.27 | 2.29 |
| ONNX Runtime FP32 | 294.6 | 295.5 | 329.3 | 253.8 | 363.2 | 23.8 | 3.39 | 3.38 |

Rapport PyTorch / ORT : 1.50 (moyennes), 1.48 (médianes).

Moyennes par tour (ms) : tour 1 PyTorch 382 / ORT 267 ; tour 2 PyTorch 429 / ORT 280 ; tour 3 PyTorch 431 / ORT 297 ; tour 4 PyTorch 489 / ORT 307 ; tour 5 PyTorch 472 / ORT 323

Tailles : best.pt 97,922,003 o · ONNX 97,745,474 o · 24,436,659 paramètres.

Limites : un seul poste (portable), processus d'arrière-plan actifs, plan « Utilisation normale » ; modèle seul (la latence d'une API ajoutera lecture, prétraitement et post-traitement). Remplace, pour les valeurs absolues, le benchmark de reports/onnx_r1/ mesuré sur batterie.
