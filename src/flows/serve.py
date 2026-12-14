"""Planification des quatre flows (processus à laisser ouvert ; Ctrl+C met en pause).

Prérequis : `prefect server start` dans un autre terminal, et PREFECT_API_URL défini.
Usage : python -m src.flows.serve
"""

import os

from src.flows.drift import drift
from src.flows.ingestion import ingestion
from src.flows.pipeline import pipeline
from src.flows.retraining import retraining
from prefect import serve  # après src.flows, qui désactive la télémétrie

# Heures UTC. L'ingestion passe avant le contrôle du pipeline, puis les demandes mensuelles.
SCHEDULES = {
    ingestion: "0 2 * * *",  # chaque jour ; un lot accepté déclenche une demande
    drift: "0 5 * * *",  # chaque jour ; un drift déclenche une demande
    pipeline: "0 3 * * 1",  # chaque lundi
    retraining: "0 4 1 * *",  # le 1er du mois : demande seulement, jamais d'entraînement
}


def deployments():
    return [
        f.to_deployment(name="planifie", cron=cron, concurrency_limit=1)
        for f, cron in SCHEDULES.items()
    ]


def main():
    if not os.environ.get("PREFECT_API_URL"):
        raise SystemExit(
            "PREFECT_API_URL absent : lancer `prefect server start`, puis définir "
            "PREFECT_API_URL=http://127.0.0.1:4200/api."
        )
    serve(*deployments(), limit=1)  # un seul flow à la fois : pas d'accès concurrents


if __name__ == "__main__":
    main()
