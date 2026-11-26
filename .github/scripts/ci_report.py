"""Rapport final du pipeline CI (job `report`).

Lit le contexte `needs` de GitHub Actions (variable NEEDS_JSON = toJSON(needs)) et :
  - écrit un tableau récapitulatif dans $GITHUB_STEP_SUMMARY ;
  - signale par des annotations les tests ignorés (non validés) ;
  - échoue si un job obligatoire n'a pas réussi, y compris s'il a été ignoré (« skipped ») :
    une étape obligatoire non exécutée ne compte jamais comme une réussite.
"""

import json
import os
import sys

REQUIRED = {
    "backend": "Backend — lint et tests de l'API",
    "frontend": "Frontend — ESLint, TypeScript, Vitest, build Next.js",
    "ml": "ML — lint et tests du pipeline (données synthétiques)",
    "docker": "Docker — vérification et build des images, test de fumée",
    "compose": "Compose — validation de la configuration",
}
ICON = {"success": "✅", "failure": "❌", "cancelled": "⛔", "skipped": "⏭️"}


def build(needs):
    rows, problems, warnings = [], [], []
    for job, label in REQUIRED.items():
        info = needs.get(job, {})
        result = info.get("result", "absent")
        out = info.get("outputs", {}) or {}
        tests = out.get("tests")
        skipped = int(out.get("skipped") or 0)
        detail = ""
        if tests is not None:
            detail = (
                f"{tests} tests · {out.get('passed', '?')} réussis"
                f" · {out.get('failed', '0')} échoués"
                f" · {out.get('errors', '0')} erreurs · {skipped} ignorés"
            )
        if job == "docker" and out.get("model"):
            detail = f"modèle : {out['model']}" + (
                f" · Next.js {out['next']}" if out.get("next") else ""
            )
        rows.append(f"| {label} | {ICON.get(result, '❔')} {result} | {detail} |")
        if result != "success":
            problems.append(
                f"{label} : {result}"
                + (" (étape obligatoire non exécutée)" if result == "skipped" else "")
            )
        if skipped:
            warnings.append(
                f"{label} : {skipped} test(s) ignoré(s), non validé(s) par ce pipeline"
            )
        if int(out.get("reports_missing") or 0):
            problems.append(f"{label} : rapport de tests introuvable")
    lines = [
        "## Rapport du pipeline CI",
        "",
        "| Job | Résultat | Détail |",
        "|---|---|---|",
        *rows,
        "",
    ]
    lines += [
        "**Limites connues (non validées par ce pipeline)**",
        "",
        "- Inférence sur le vrai modèle ONNX R1 : non exécutée. Le modèle est un artefact DVC "
        "dont les remotes sont privés ; l'image backend est construite avec un fichier factice, "
        "refusé par "
        "contrôle d'empreinte (API en mode dégradé, comportement vérifié).",
        "- Parcours authentifié (connexion Supabase réelle) : non exécuté (aucun secret en CI).",
        "- Aucune image n'est publiée et aucun déploiement n'est effectué.",
        "",
    ]
    if warnings:
        lines += ["**Tests ignorés**", "", *[f"- {w}" for w in warnings], ""]
    lines.append(
        "**Verdict : "
        + (
            "ÉCHEC** — " + " ; ".join(problems)
            if problems
            else "RÉUSSITE** — tous les jobs obligatoires ont réussi."
        )
    )
    return "\n".join(lines) + "\n", problems, warnings


def main():
    needs = json.loads(os.environ.get("NEEDS_JSON") or "{}")
    text, problems, warnings = build(needs)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    print(text)
    for w in warnings:
        print(f"::warning title=Tests ignorés::{w}")
    for p in problems:
        print(f"::error title=Job obligatoire::{p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
