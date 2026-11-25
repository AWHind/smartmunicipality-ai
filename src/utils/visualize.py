"""Visualisations : superposition de masques, grilles, courbes, matrice de confusion."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

MEAN = np.array([0.485, 0.456, 0.406])
STD = np.array([0.229, 0.224, 0.225])


def palette_from_cfg(ds_cfg):
    return np.array(
        [ds_cfg["viz_colors"][c] for c in ds_cfg["classes"]], dtype=np.uint8
    )


def overlay(image, mask, palette, alpha=0.5):
    out = image.astype(np.float32).copy()
    fg = mask > 0
    out[fg] = (1 - alpha) * out[fg] + alpha * palette[mask[fg]]
    return out.astype(np.uint8)


def denormalize(t):
    arr = t.permute(1, 2, 0).cpu().numpy()
    return ((arr * STD + MEAN).clip(0, 1) * 255).astype(np.uint8)


def spread_indices(n_items, n):
    return [int(i) for i in np.linspace(0, n_items - 1, min(n, n_items)).astype(int)]


def predict_mask(model, x, device):
    with torch.no_grad():
        return model(x[None].to(device)).argmax(1)[0].cpu().numpy().astype(np.uint8)


def save_comparison_grid(models, dataset, device, palette, path, indices, titles=None):
    """Une ligne par image : image, vérité terrain, puis une colonne par modèle.

    models : dict {nom: modèle}. indices : images du dataset à afficher (fixées à
    l'avance, identiques pour tous les modèles).
    """
    for m in models.values():
        m.eval()
    cols = 2 + len(models)
    fig, axes = plt.subplots(
        len(indices), cols, figsize=(3 * cols, 3 * len(indices)), squeeze=False
    )
    for row, i in enumerate(indices):
        x, y = dataset[i]
        img = denormalize(x)
        views = [img, overlay(img, y.numpy().astype(np.uint8), palette)]
        views += [
            overlay(img, predict_mask(m, x, device), palette) for m in models.values()
        ]
        names = ["image", "vérité terrain", *models.keys()]
        for ax, im, title in zip(axes[row], views, names):
            ax.imshow(im)
            ax.set_title(title, fontsize=9)
            ax.axis("off")
        if titles:
            axes[row][0].set_title(titles[row], fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def save_prediction_grid(model, dataset, device, palette, path, n=8):
    indices = spread_indices(len(dataset), n)
    save_comparison_grid({"prédiction": model}, dataset, device, palette, path, indices)


def save_curves(history, path):
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.5))
    epochs = [h["epoch"] for h in history]
    ax[0].plot(epochs, [h["train_loss"] for h in history], marker="o")
    ax[0].set_title("Perte d'entraînement")
    ax[1].plot(epochs, [h["val_miou_fg"] for h in history], marker="o")
    ax[1].set_title("mIoU validation (fond exclu)")
    for a in ax:
        a.set_xlabel("époque")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def save_confusion(conf, class_names, path):
    conf = torch.as_tensor(conf)
    norm = conf.double() / conf.double().sum(1, keepdim=True).clamp(min=1)
    fig, ax = plt.subplots(figsize=(4.5, 4))
    ax.imshow(norm.numpy(), vmin=0, vmax=1, cmap="Blues")
    ax.set_xticks(range(len(class_names)), class_names, rotation=45)
    ax.set_yticks(range(len(class_names)), class_names)
    ax.set_xlabel("prédit")
    ax.set_ylabel("vrai")
    for i in range(len(class_names)):
        for j in range(len(class_names)):
            ax.text(j, i, f"{norm[i, j]:.2f}", ha="center", va="center")
    ax.set_title("Confusion normalisée par ligne (rappel)", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def save_bar_comparison(table, metric_keys, path, title):
    """table : {nom_modèle: {clé_métrique: valeur}} -> barres groupées."""
    names = list(table)
    x = np.arange(len(metric_keys))
    width = 0.8 / max(len(names), 1)
    fig, ax = plt.subplots(figsize=(1.6 * len(metric_keys) + 2, 3.8))
    for k, name in enumerate(names):
        vals = [table[name].get(m, np.nan) for m in metric_keys]
        ax.bar(x + k * width, vals, width, label=name)
    ax.set_xticks(
        x + width * (len(names) - 1) / 2, metric_keys, rotation=30, ha="right"
    )
    ax.set_ylim(0, 1)
    ax.set_title(title)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)
