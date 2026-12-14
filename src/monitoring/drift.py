"""Détection de drift des données et des prédictions, à partir des journaux de l'API.

Entrée : les événements ``prediction`` écrits par backend/app/monitoring.py (une ligne JSON par
prédiction, sans image, nom de fichier ni position). Ils sont comparés à une référence : les
mêmes mesures, produites par le même modèle sur la validation (reference.py).

  données      luminosité, contraste, taille et proportions des images reçues
  prédictions  par classe : surface, nombre de zones, confiance (si la classe est détectée)

Une mesure dérive si l'écart est à la fois significatif (test de Kolmogorov-Smirnov, seuil divisé
par le nombre de mesures) et assez grand (statistique D). Le groupe est en ``warning`` dès qu'une
mesure dérive, en ``drift`` si au moins la moitié de ses mesures dérivent. SEUILS INDICATIFS : le
Cahier des Charges n'en fixe aucun.

Sans vérité terrain, un drift ne prouve pas une baisse de qualité : il signale que les images ou
les réponses du modèle ne ressemblent plus à la référence. Rien n'est entraîné ici.

Usage : python -m src.monitoring.drift --log api.log --reference reference.csv --out rapport.json
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from scipy.stats import ks_2samp

WINDOW = 200  # dernières prédictions comparées
MIN_SAMPLES = 50  # en dessous, aucune conclusion
P_VALUE = 0.05  # par groupe, avant division par le nombre de mesures
MIN_EFFECT = 0.2  # D : écart maximal entre les deux distributions cumulées (0 à 1)
MIN_SHARE = 0.5  # part de mesures en drift pour conclure au drift du groupe

DATA = ("brightness", "contrast", "megapixels", "aspect_ratio")
BACKGROUND = "background"
GROUPS = ("data_drift", "prediction_drift")


def features(event):
    """Événement ``prediction`` -> mesures comparables."""
    width, height = event["image_width"], event["image_height"]
    row = {
        "timestamp": event["timestamp"],
        "model_version": event["model_version"],
        "brightness": event["brightness"],
        "contrast": event["contrast"],
        "megapixels": width * height / 1e6,
        "aspect_ratio": width / height,
    }
    for name, stats in event["classes"].items():
        if name == BACKGROUND:
            continue
        row[f"{name}_pixel_ratio"] = stats["pixel_ratio"]
        row[f"{name}_regions"] = stats["regions"]
        # classe absente : l'API écrit 0, qui n'est pas une confiance
        found = stats["pixel_ratio"] > 0
        row[f"{name}_confidence"] = stats["mean_confidence"] if found else None
    return row


def read_log(path):
    """Journal de l'API -> une ligne par prédiction ; les autres lignes sont ignorées."""
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                event = json.loads(line)
            except ValueError:  # démarrage d'Uvicorn, trace d'erreur…
                continue
            if isinstance(event, dict) and event.get("event") == "prediction":
                rows.append(features(event))
    return pd.DataFrame(rows)


def compare(reference, current, n_tests):
    """Une mesure : écart entre les deux distributions."""
    reference, current = reference.dropna(), current.dropna()
    sizes = {"n_reference": len(reference), "n_current": len(current)}
    if min(sizes.values()) < MIN_SAMPLES:
        return sizes | {"status": "insufficient_data"}
    test = ks_2samp(reference, current)
    effect, p_value = float(test.statistic), float(test.pvalue)
    drift = p_value < P_VALUE / n_tests and effect >= MIN_EFFECT
    return sizes | {
        "status": "drift" if drift else "stable",
        "ks_statistic": round(effect, 4),
        "p_value": p_value,
        "reference_median": float(reference.median()),
        "current_median": float(current.median()),
    }


def compare_group(reference, current, columns):
    measures = {c: compare(reference[c], current[c], len(columns)) for c in columns}
    tested = [m for m in measures.values() if m["status"] != "insufficient_data"]
    share = sum(m["status"] == "drift" for m in tested) / len(tested) if tested else 0
    if not tested:
        status = "insufficient_data"
    else:
        status = "drift" if share >= MIN_SHARE else "warning" if share else "stable"
    return {"status": status, "drift_share": round(share, 4), "measures": measures}


def latest(predictions, version, window=WINDOW):
    """Dernières prédictions du modèle de référence, de la plus ancienne à la plus récente.

    Un autre modèle donne d'autres prédictions sans aucun drift : il est écarté.
    """
    if not len(predictions):
        return predictions
    same = predictions[predictions["model_version"] == version]
    return same.sort_values("timestamp").tail(window)


def detect(reference, predictions, window=WINDOW):
    """Compare les ``window`` dernières prédictions à la référence -> rapport."""
    versions = reference["model_version"].unique()
    if len(versions) != 1:
        raise ValueError(f"Référence : un seul modèle attendu ({len(versions)}).")
    current = latest(predictions, versions[0], window)
    others = sum(predictions["model_version"] != versions[0]) if len(predictions) else 0
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_version": versions[0],
        "other_model_predictions": int(others),
        "predictions": len(current),
    }
    if len(current) < MIN_SAMPLES:
        empty = {"status": "insufficient_data"}
        return report | {"data_drift": empty, "prediction_drift": empty}
    outputs = [
        c for c in reference if c.endswith(("_ratio", "_regions", "_confidence"))
    ]
    outputs = [c for c in outputs if c not in DATA]
    return report | {
        "from": current["timestamp"].iloc[0],
        "to": current["timestamp"].iloc[-1],
        "data_drift": compare_group(reference, current, DATA),
        "prediction_drift": compare_group(reference, current, outputs),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True, help="journal JSON de l'API")
    ap.add_argument("--reference", required=True, help="CSV de reference.py")
    ap.add_argument("--out", required=True, help="rapport JSON")
    ap.add_argument("--window", type=int, default=WINDOW)
    args = ap.parse_args()
    report = detect(pd.read_csv(args.reference), read_log(args.log), args.window)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    out.write_text(text + "\n", encoding="utf-8")
    for group in GROUPS:
        print(f"{group} : {report[group]['status']}")


if __name__ == "__main__":
    main()
