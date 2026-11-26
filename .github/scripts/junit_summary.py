"""Résume un ou plusieurs rapports JUnit (pytest, Vitest) pour GitHub Actions.

Usage : python junit_summary.py "<libellé>" rapport1.xml [rapport2.xml ...]

- écrit un tableau Markdown dans $GITHUB_STEP_SUMMARY (sinon sur la sortie standard) :
  tests, réussis, échoués, en erreur, ignorés, puis la raison de chaque groupe de tests ignorés ;
- écrit les compteurs dans $GITHUB_OUTPUT (tests, passed, failed, errors, skipped) pour le job
  de rapport final.
N'échoue pas lui-même : c'est l'étape de test qui porte le code de sortie.
"""

import collections
import os
import sys
import xml.etree.ElementTree as ET


def summarize(paths):
    counts = collections.Counter()
    reasons = collections.Counter()
    for path in paths:
        if not os.path.exists(path):
            counts["missing"] += 1
            continue
        for case in ET.parse(path).getroot().iter("testcase"):
            counts["tests"] += 1
            if case.find("failure") is not None:
                counts["failed"] += 1
            elif case.find("error") is not None:
                counts["errors"] += 1
            elif case.find("skipped") is not None:
                counts["skipped"] += 1
                node = case.find("skipped")
                msg = (node.get("message") or node.text or "").strip()
                if not msg:
                    # Vitest ne donne pas la raison : on indique au moins le fichier de test.
                    where = case.get("classname") or case.get("file") or "test"
                    msg = f"{where} (raison non fournie)"
                reasons[msg.splitlines()[0][:160]] += 1
            else:
                counts["passed"] += 1
    return counts, reasons


def main():
    label, paths = sys.argv[1], sys.argv[2:]
    counts, reasons = summarize(paths)
    lines = [
        f"### {label}",
        "",
        "| Tests | Réussis | Échoués | Erreurs | Ignorés |",
        "|---|---|---|---|---|",
        "| "
        + " | ".join(
            str(counts[k]) for k in ("tests", "passed", "failed", "errors", "skipped")
        )
        + " |",
    ]
    if counts["missing"]:
        lines.append(
            f"\n⚠️ {counts['missing']} rapport(s) JUnit introuvable(s) : résultats incomplets."
        )
    if reasons:
        lines += ["", "Tests ignorés (non validés par cette exécution) :", ""]
        lines += [f"- {n} × {msg}" for msg, n in reasons.most_common()]
    text = "\n".join(lines) + "\n"
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            for k in ("tests", "passed", "failed", "errors", "skipped"):
                f.write(f"{k}={counts[k]}\n")
            f.write(f"reports_missing={counts['missing']}\n")


if __name__ == "__main__":
    main()
