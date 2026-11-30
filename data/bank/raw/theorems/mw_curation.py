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



EXCLUDE.update({
    "DaosSixCircumcenterTheorem": "inbank",
    "PolyhedralFormula": "inbank",
})
DETAIL.update({
    "CarnotsConicTheorem": "If a conic cuts each side line of a triangle in two points, the product of the three ratios of signed segments on the sides equals 1.",
    "MarionsTheorem": "The central hexagon cut out by the cevians trisecting the sides of a triangle has area 1/10 of the triangle.",
    "ProsthaphaeresisFormulas": "The classical product-to-sum trigonometric identities turning products of sines and cosines into sums.",
    "PrayingEyesTheorem": "Sangaku result: the two circles inscribed in the two arbelos-like regions formed by a chord in a circle are congruent.",
    "HoehnsTheorem": "A cevian-type trigonometric identity for concurrent cevians in a triangle involving ratios of sines of angles.",
})
TIER.update({
    "ProsthaphaeresisFormulas": "rare", "MarionsTheorem": "deep_cut", "PrayingEyesTheorem": "krillion",
    "BevansTheorem": "rare", "KurschaksTheorem": "rare", "GergonnesTheorem": "deep_cut",
    "SteinersPorism": "rare", "HeptagonTheorem": "krillion", "HartsTheorem": "deep_cut",
    "PursersTheorem": "krillion", "WeillsTheorem": "krillion", "TweediesTheorem": "deep_cut",
    "WittenbauersTheorem": "deep_cut", "KürscháksTheorem": "rare",
})
ALIASES.update({
    "BevansTheorem": ["Bevan theorem"],
    "SteinersPorism": ["Steiner's porism", "Steiner chain theorem"],
    "MarionsTheorem": ["Marion Walter's theorem"],
    "CarnotsConicTheorem": ["Carnot's conic theorem"],
})
SUBJECT_OVERRIDES.update({})


def is_excluded(slug, title):
    return slug in EXCLUDE
