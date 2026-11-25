# Correction de l'annotation de sortie ONNX — R1

- Fichier d'origine (conservé intact) : `models/onnx/R1_unet_resnet34.onnx` (SHA256 `5351a54133b4b8f9cab59532c5f3fb4f0b54717f291f50cb1e0791da988e0b1d`)
- Fichier corrigé : `models/onnx/R1_unet_resnet34_shapefix.onnx` (SHA256 `125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7`)
- Sortie déclarée : `['batch', 3, 'batch', 'Convlogits_dim_3']` → `['batch', 3, 512, 512]`
- Entrée déclarée (inchangée) : `['batch', 3, 512, 512]`
- Inférence de formes ONNX stricte, sortie : `['batch', 3, 512, 512]`

## Vérifications

- ✅ Modèle identique octet pour octet à l'original une fois l'ancienne déclaration de sortie remise (seule l'annotation change)
- ✅ Nœuds identiques · ✅ poids (initializers) identiques
- ✅ `onnx.checker.check_model(full_check=True)`
- ✅ Formes déclarées cohérentes avec les formes réelles (batch 1 : [1, 3, 512, 512], batch 2 : [2, 3, 512, 512])
- ✅ Sorties strictement identiques (bit à bit) à celles du fichier d'origine : entrées synthétiques batch 1 et 2, 12 images de validation
- ✅ Parité PyTorch / ONNX corrigé (12 images de validation, mêmes seuils qu'à l'export) : max abs 9.584e-05, moyenne abs 1.173e-06, cosinus min 1.000000000, accord min 100.0000 %, 0 pixel(s) différent(s)
- Aucun accès au split test.

**Verdict global : ✅**
