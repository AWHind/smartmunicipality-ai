"""Définition des réseaux (segmentation-models-pytorch)."""

import segmentation_models_pytorch as smp


def build_model(arch, encoder, num_classes, pretrained=True):
    weights = "imagenet" if pretrained else None
    kwargs = dict(
        encoder_name=encoder,
        encoder_weights=weights,
        in_channels=3,
        classes=num_classes,
    )
    if arch == "unet":
        return smp.Unet(**kwargs)
    if arch == "deeplabv3plus":
        return smp.DeepLabV3Plus(**kwargs)
    raise ValueError(f"Architecture inconnue : {arch}")
