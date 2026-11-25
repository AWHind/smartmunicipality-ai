"""Sévérité SUGGÉRÉE, explicable, calculée à partir des seules sorties réelles du modèle.

Ce n'est PAS une prédiction du modèle (R1 ne produit aucune sévérité) ni une mesure physique :
c'est une règle transparente, non calibrée sur des données terrain, qui aide au tri. La sévérité
VALIDÉE reste celle saisie manuellement (``Inspection.severity``, ``severity_source='manual'``) ;
cette suggestion n'est jamais enregistrée automatiquement.

Grandeurs utilisées (toutes enregistrées pour chaque inspection) :
  pothole_pixel_ratio, crack_pixel_ratio   part des pixels de l'image classés pothole / crack
  pothole_regions, crack_regions           nombre de régions segmentées par classe
  largest_pothole_area_ratio               part de la grille du modèle couverte par la plus
                                           grande région pothole
  mean_region_confidence                   probabilité moyenne de la classe sur les régions

Règle ``RULE_VERSION`` (seuils fixes, documentés ci-dessous) :
  aucune région                                     -> pas de suggestion
  critical : pothole_pixel_ratio >= 5 %  ou plus grande région pothole >= 3 % de l'image
  high     : pothole_pixel_ratio >= 1 %  ou >= 3 régions pothole  ou crack_pixel_ratio >= 8 %
  medium   : au moins 1 région pothole   ou crack_pixel_ratio >= 2 %
  low      : sinon (fissures de faible étendue)
  puis, si mean_region_confidence < 0,5 : un niveau de moins (jamais sous « low »).
"""

RULE_VERSION = "r1-heuristic-1"
LEVELS = ("low", "medium", "high", "critical")

CRITICAL_POTHOLE_RATIO = 0.05
CRITICAL_POTHOLE_REGION = 0.03
HIGH_POTHOLE_RATIO = 0.01
HIGH_POTHOLE_REGIONS = 3
HIGH_CRACK_RATIO = 0.08
MEDIUM_CRACK_RATIO = 0.02
LOW_CONFIDENCE = 0.5


def _pct(v):
    return f"{v * 100:.2f}%"


def suggest_severity(factors):
    """``factors`` : dictionnaire des grandeurs ci-dessus ; retourne la suggestion expliquée."""
    f = {
        "pothole_pixel_ratio": float(factors.get("pothole_pixel_ratio") or 0.0),
        "crack_pixel_ratio": float(factors.get("crack_pixel_ratio") or 0.0),
        "pothole_regions": int(factors.get("pothole_regions") or 0),
        "crack_regions": int(factors.get("crack_regions") or 0),
        "largest_pothole_area_ratio": float(
            factors.get("largest_pothole_area_ratio") or 0.0
        ),
        "mean_region_confidence": factors.get("mean_region_confidence"),
    }
    regions = f["pothole_regions"] + f["crack_regions"]
    if regions == 0:
        return {
            "level": None,
            "rule_version": RULE_VERSION,
            "reasons": ["No crack or pothole region was segmented: nothing to rate."],
            "factors": f,
        }
    reasons = []
    pr, cr = f["pothole_pixel_ratio"], f["crack_pixel_ratio"]
    if (
        pr >= CRITICAL_POTHOLE_RATIO
        or f["largest_pothole_area_ratio"] >= CRITICAL_POTHOLE_REGION
    ):
        level = "critical"
        if pr >= CRITICAL_POTHOLE_RATIO:
            reasons.append(
                f"Potholes cover {_pct(pr)} of the image (≥ {_pct(CRITICAL_POTHOLE_RATIO)})."
            )
        if f["largest_pothole_area_ratio"] >= CRITICAL_POTHOLE_REGION:
            reasons.append(
                f"The largest pothole region covers {_pct(f['largest_pothole_area_ratio'])} "
                f"of the image (≥ {_pct(CRITICAL_POTHOLE_REGION)})."
            )
    elif (
        pr >= HIGH_POTHOLE_RATIO
        or f["pothole_regions"] >= HIGH_POTHOLE_REGIONS
        or cr >= HIGH_CRACK_RATIO
    ):
        level = "high"
        if pr >= HIGH_POTHOLE_RATIO:
            reasons.append(
                f"Potholes cover {_pct(pr)} of the image (≥ {_pct(HIGH_POTHOLE_RATIO)})."
            )
        if f["pothole_regions"] >= HIGH_POTHOLE_REGIONS:
            reasons.append(
                f"{f['pothole_regions']} pothole regions (≥ {HIGH_POTHOLE_REGIONS})."
            )
        if cr >= HIGH_CRACK_RATIO:
            reasons.append(
                f"Cracks cover {_pct(cr)} of the image (≥ {_pct(HIGH_CRACK_RATIO)})."
            )
    elif f["pothole_regions"] >= 1 or cr >= MEDIUM_CRACK_RATIO:
        level = "medium"
        if f["pothole_regions"] >= 1:
            reasons.append(f"{f['pothole_regions']} pothole region(s) segmented.")
        if cr >= MEDIUM_CRACK_RATIO:
            reasons.append(
                f"Cracks cover {_pct(cr)} of the image (≥ {_pct(MEDIUM_CRACK_RATIO)})."
            )
    else:
        level = "low"
        reasons.append(
            f"Only cracks, covering {_pct(cr)} of the image (< {_pct(MEDIUM_CRACK_RATIO)})."
        )
    conf = f["mean_region_confidence"]
    if conf is not None and conf < LOW_CONFIDENCE and level != "low":
        level = LEVELS[LEVELS.index(level) - 1]
        reasons.append(
            f"Lowered one level: mean region confidence {conf:.2f} < {LOW_CONFIDENCE}."
        )
    return {
        "level": level,
        "rule_version": RULE_VERSION,
        "reasons": reasons,
        "factors": f,
    }


def factors_from(class_stats, regions):
    """Grandeurs à partir des statistiques par classe et des régions d'une inspection."""
    ratio = {s["class_name"]: s["pixel_ratio"] for s in class_stats}
    pothole = [r for r in regions if r["class_name"] == "pothole"]
    crack = [r for r in regions if r["class_name"] == "crack"]
    conf = [r["confidence"] for r in regions]
    return {
        "pothole_pixel_ratio": ratio.get("pothole", 0.0),
        "crack_pixel_ratio": ratio.get("crack", 0.0),
        "pothole_regions": len(pothole),
        "crack_regions": len(crack),
        "largest_pothole_area_ratio": max(
            (r["area_ratio"] for r in pothole), default=0.0
        ),
        "mean_region_confidence": sum(conf) / len(conf) if conf else None,
    }
