"""Métriques de segmentation à partir de la matrice de confusion.

Convention : conf[vrai, prédit]. Classe 0 = fond.
Les métriques sont calculées sur la matrice cumulée sur TOUT le jeu évalué (pixels de
toutes les images), pas en moyenne d'images : une petite image et une grande ne pèsent
pas pareil (même convention que l'article SHREC).
mIoU « fg » = moyenne des classes d'intérêt (fond exclu).
Au niveau pixel, F1 = Dice (2TP / (2TP + FP + FN)) : une seule valeur est calculée.
"""

import torch


def confusion_batch(target, pred, num_classes):
    return torch.bincount(
        (target * num_classes + pred).flatten(), minlength=num_classes**2
    ).reshape(num_classes, num_classes)


def run_eval(model, loader, device, num_classes, groups=None):
    """Retourne (matrice de confusion globale, {groupe: matrice})."""
    model.eval()
    conf = torch.zeros(num_classes, num_classes, dtype=torch.long, device=device)
    by_group, seen = {}, 0
    with torch.no_grad():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            pred = model(x).argmax(1)
            for i in range(x.shape[0]):
                c = confusion_batch(y[i], pred[i], num_classes)
                conf += c
                if groups is not None:
                    g = groups[seen + i]
                    by_group[g] = by_group.get(g, 0) + c
            seen += x.shape[0]
    return conf.cpu(), {g: c.cpu() for g, c in by_group.items()}


def metrics_from_confusion(conf, class_names):
    """IoU, Dice/F1, précision, rappel par classe + moyennes fond exclu.

    Classe absente de la vérité terrain : IoU, Dice et rappel = NaN (exclus des moyennes).
    Précision : NaN si la classe n'est ni présente ni prédite ; 0 si elle est présente
    mais jamais prédite (convention zero_division=0 de scikit-learn).
    """
    conf = conf.double()
    tp = conf.diag()
    fp = conf.sum(0) - tp
    fn = conf.sum(1) - tp
    present = conf.sum(1) > 0  # classe présente dans la vérité terrain
    predicted = conf.sum(0) > 0
    nan = torch.tensor(float("nan"), dtype=torch.double)
    zero = torch.tensor(0.0, dtype=torch.double)
    iou = torch.where(present, tp / (tp + fp + fn).clamp(min=1), nan)
    dice = torch.where(present, 2 * tp / (2 * tp + fp + fn).clamp(min=1), nan)
    recall = torch.where(present, tp / (tp + fn).clamp(min=1), nan)
    precision = torch.where(
        predicted, tp / (tp + fp).clamp(min=1), torch.where(present, zero, nan)
    )

    def per_class(t):
        return {n: float(v) for n, v in zip(class_names, t)}

    return {
        "pixel_acc": float(tp.sum() / conf.sum().clamp(min=1)),
        "miou_fg": float(torch.nanmean(iou[1:])),
        "miou_all": float(torch.nanmean(iou)),
        "dice_fg": float(torch.nanmean(dice[1:])),
        "precision_fg": float(torch.nanmean(precision[1:])),
        "recall_fg": float(torch.nanmean(recall[1:])),
        "iou": per_class(iou),
        "dice": per_class(dice),
        "precision": per_class(precision),
        "recall": per_class(recall),
        "n_pixels": int(conf.sum()),
        "confusion": conf.long().tolist(),
    }


def flat_metrics(m, prefix):
    """Aplatit le résultat de metrics_from_confusion pour MLflow (sans NaN)."""
    out = {}
    for k, v in m.items():
        if isinstance(v, dict):
            out.update({f"{prefix}{k}_{c}": x for c, x in v.items()})
        elif isinstance(v, float):
            out[f"{prefix}{k}"] = v
    return {k: v for k, v in out.items() if v == v}  # v != v <=> NaN
