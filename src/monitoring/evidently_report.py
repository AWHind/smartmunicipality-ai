"""Rapport visuel de drift avec Evidently (environnement séparé : requirements-evidently.txt).

Complément de lecture : le verdict et l'alerte viennent de drift.py. Lancé par src/flows/drift.py
quand EVIDENTLY_PYTHON est défini ; n'importe aucun autre module du projet.

Usage : python src/monitoring/evidently_report.py reference.csv predictions.csv rapport.html
"""

import os
import sys

os.environ["DO_NOT_TRACK"] = "1"  # aucune télémétrie ; avant l'import d'evidently

import pandas as pd  # noqa: E402
from evidently import Report  # noqa: E402
from evidently.presets import DataDriftPreset  # noqa: E402


def main(reference_path, current_path, out):
    reference, current = pd.read_csv(reference_path), pd.read_csv(current_path)
    columns = [c for c in reference if c != "model_version"]
    preset = DataDriftPreset(columns=columns, num_method="ks")
    Report([preset]).run(current[columns], reference[columns]).save_html(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
