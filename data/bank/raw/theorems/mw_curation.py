# Curation for MathWorld-wave entries, keyed by MathWorld slug.
EXCLUDE = {
    # objects, conventions, non-theorems, generic items
    "YffCenterOfCongruence": "obj", "Right-HandRule": "obj", "GeometricCongruence": "obj",
    "MensurationFormula": "gen", "TriangleCongruenceTheorems": "gen", "TriangleSimilarityTheorems": "gen",
    "AdditiveIdentity": "obj", "AlgebraicIdentity": "gen", "AlgebraicCongruence": "gen",
    "AlgebraCongruence": "gen", "Double-AngleFormulas": "gen", "Half-AngleFormulas": "gen",
    "Multiple-AngleFormulas": "gen", "Triple-AngleFormulas": "gen", "TrigonometricAdditionFormulas": "gen",
    "TrigonometricPowerFormulas": "gen", "TrigonometricSeriesFormulas": "gen", "Newton'sFormulas": "gen",
    "WallisFormula": "gen", "WallisCosineFormula": "gen",
}

CANON = {}
SUBJECT_OVERRIDES = {}
TIER = {}
ALIASES = {}
DETAIL = {}


def is_excluded(slug, title):
    return slug in EXCLUDE
