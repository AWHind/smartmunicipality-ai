# Modèle servi (R1 FP32), seul dans une image privée : GitHub Actions y lit le fichier que DVC
# garde sur un remote inaccessible depuis GitHub. Publication, une fois par modèle :
#   docs/06_deploiement.md, « Publier le modèle ».
FROM scratch
COPY models/onnx/R1_unet_resnet34_shapefix.onnx /model.onnx
