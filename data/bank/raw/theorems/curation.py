# Curation tables for the theorem banks, keyed by resolved Wikipedia title.
# Built in passes: EXCLUDE/SUBJECT_OVERRIDES from title scans, tiers/aliases/details
# after reading extracts. Everything not listed here is auto-tiered deep_cut.

# ---------- titles that are not usable answers ----------
# reasons: object/definition (obj), open or disproven conjecture (conj), a proof or book or
# person (notthm), algorithm/technique (algo), physics/other field (field), generic article (gen)
EXCLUDE = {
    # --- geometry ---
    "Abel–Jacobi map": "obj", "Abel–Jacobi_map": "obj",
    "Altitude (triangle)": "obj", "Angle trisection": "gen",
    "Art Gallery Theorems and Algorithms": "notthm", "Art gallery problem": "gen",
    "Alpha max plus beta min algorithm": "algo",
    "Bellman's lost-in-a-forest problem": "gen", "Belt problem": "gen",
    "Bernoulli quadrisection problem": "gen", "Borsuk's conjecture": "conj",
    "Bowyer–Watson algorithm": "algo", "Boyle's law": "field",
    "Bresenham's line algorithm": "algo", "Bride's Chair": "obj",
    "Busemann–Petty problem": "conj", "Cannonball problem": "gen",
    "Carpenter's rule problem": "gen", "Circumcircle": "obj",
    "Clairaut's theorem (gravity)": "field", "Covering problem of Rado": "gen",
    "Criss-cross algorithm": "algo", "Cutting stock problem": "gen",
    "Defect (geometry)": "obj", "Digital differential analyzer (graphics algorithm)": "algo",
    "Dirichlet's ellipsoidal problem": "gen", "Dissection problem": "gen",
    "Dodecahedral conjecture": "conj-keep",  # proved by Hales & McLaughlin; kept below
    "Dykstra's projection algorithm": "algo", "Equichordal point problem": "conj",
    "Erdős distinct distances problem": "gen", "Erdős–Ulam problem": "gen",
    "Feuerbach point": "obj", "Finsler–Hadwiger theorem": "misnomer-check",
    "Garfield's proof of the Pythagorean theorem": "notthm",
    "Gauss circle problem": "gen", "Gift wrapping algorithm": "algo",
    "Gilbert–Johnson–Keerthi distance algorithm": "algo", "Goat grazing problem": "gen",
    "Greedy algorithm": "algo", "Hadwiger conjecture (combinatorial geometry)": "conj",
    "Hansen's problem": "gen", "Harborth's conjecture": "conj", "Heesch's problem": "gen",
    "Heilbronn triangle problem": "gen", "Hilbert's eighteenth problem": "gen",
    "Hilbert's third problem": "gen", "Hirsch conjecture": "conj",
    "Inscribed angle": "obj", "Isoperimetry": "gen", "John ellipsoid": "obj",
    "Jump-and-Walk algorithm": "algo", "Kalai's 3^d conjecture": "conj",
    "Keller's conjecture": "conj", "Kemnitz's conjecture": "conj",
    "Knapsack problem": "gen", "Kobon triangle problem": "gen",
    "Korkine–Zolotarev lattice basis reduction algorithm": "algo",
    "Lam's problem": "gen", "Lambert's problem": "gen", "Lebesgue's universal covering problem": "gen",
    "Lemoine's problem": "gen", "Lenstra–Lenstra–Lovász lattice basis reduction algorithm": "algo",
    "Linear inequality": "gen", "Matroid parity problem": "gen", "McMullen problem": "gen",
    "Midpoint circle algorithm": "algo", "Minkowski addition": "obj",
    "Minkowski problem": "gen", "Minkowski problem for polytopes": "gen",
    "Moser's circle problem": "gen", "Moser's trick": "algo", "Moser's worm problem": "gen",
    "Mountain climbing problem": "gen", "Moving sofa problem": "gen",
    "Mrs. Miniver's problem": "gen", "Möller–Trumbore intersection algorithm": "algo",
    "Napkin folding problem": "gen", "Napkin ring problem": "gen", "Napoleon's problem": "gen",
    "Necklace splitting problem": "gen", "No-three-in-line problem": "gen",
    "Orbit (control theory)": "field", "Orchard-planting problem": "gen",
    "Parallel postulate": "gen", "Platonic solid": "obj",
    "Problem of Apollonius": "gen", "Proofs of trigonometric identities": "notthm",
    "Quadratic knapsack problem": "gen", "Quaternion estimator algorithm": "algo",
    "Regiomontanus' angle maximization problem": "gen", "Riemann curvature tensor": "obj",
    "Rota's basis conjecture": "conj", "Rota's conjecture": "conj", "SAMV (algorithm)": "algo",
    "Shephard's problem": "gen", "Smallest-circle problem": "gen",
    "Snellius–Pothenot problem": "gen", "Special cases of Apollonius' problem": "gen",
    "Steiner conic": "obj", "Strip packing problem": "gen", "Sylvester's four point problem": "gen",
    "Symmetric space": "obj", "Symmetric_space": "obj", "Synthetic geometry": "gen",
    "Tammes problem": "gen", "Tarski's circle-squaring problem": "gen",
    "Tarski's plank problem": "gen", "The Erdős Distance Problem": "notthm",
    "Ulam's packing conjecture": "conj", "Vertex enumeration problem": "gen",
    "Vinberg's algorithm": "algo", "Volder's algorithm": "algo", "Yau's conjecture": "conj",
    "Schoen–Yau conjecture": "conj", "Hsiang–Lawson's conjecture": "conj",
    "Conditional trigonometric identity": "gen", "Hesse's principle of transfer": "gen-check",
    "Book of Lemmas": "notthm", "Ending lamination theorem": "field-check",
    "Soddy's hexlet": "obj-check", "Big-line-big-clique conjecture": "conj",
    "Abundance conjecture": "conj", "Chern's conjecture (affine geometry)": "conj",
    "Ehrhart's volume conjecture": "conj", "Pollock's conjectures": "conj",
    "Thom conjecture": "conj-keep", "Willmore conjecture": "conj-keep", "Kepler conjecture": "conj-keep",
    "Calabi conjecture": "conj-keep", "Honeycomb theorem": "ok-check",
    # --- algebra ---
    "Acyclic model": "obj", "Acyclic models theorem": "field", "Algebraic surface": "obj",
    "Base change theorems": "gen", "Basic theorems in algebraic K-theory": "gen",
    "Blakers–Massey theorem": "field", "Bott periodicity theorem": "field",
    "Cellular approximation theorem": "field", "Coimage": "obj", "Cokernel": "obj",
    "Cubic equation": "obj", "Dehn function": "obj", "Dehn_function": "obj",
    "Abhyankar's conjecture": "conj",
    # --- combinatorics ---
    "Binomial coefficient": "obj", "Factorial": "obj", "Integer partition": "obj",
    "Double counting (proof technique)": "algo", "Alspach's conjecture": "conj",
    "Burr–Erdős conjecture": "conj", "Cameron–Erdős conjecture": "conj",
    "Dinitz conjecture": "conj-keep", "Dinitz–Garg–Goemans conjecture": "conj",
    "Heawood conjecture": "conj-keep", "Littlewood–Offord problem": "gen-check",
    # --- number theory ---
    "Alfred van der Poorten": "person", "Andrew Wiles": "person", "Brian Conrad": "person",
    "Christophe Breuil": "person", "Fred Diamond": "person", "Ken Ribet": "person",
    "Nick Katz": "person", "Richard Taylor (mathematician)": "person",
    "Fermat's Last Tango": "notthm", "Fermat's Last Theorem (book)": "notthm",
    "Fermat's Last Theorem in fiction": "notthm",
    "Proof of Bertrand's postulate": "notthm", "Proof of Fermat's Last Theorem": "notthm",
    "Proof of Fermat's Last Theorem for specific exponents": "notthm",
    "Proofs of Fermat's little theorem": "notthm", "Proofs of quadratic reciprocity": "notthm",
    "Wiles's proof of Fermat's Last Theorem": "notthm",
    "Abc conjecture": "conj", "Beal conjecture": "conj",
    "Birch and Swinnerton-Dyer conjecture": "conj", "Artin's conjecture on primitive roots": "conj",
    "Euler's sum of powers conjecture": "conj", "Fermat–Catalan conjecture": "conj",
    "Fontaine–Mazur conjecture": "conj", "Gan–Gross–Prasad conjecture": "conj",
    "Greenberg's conjectures": "conj", "Hall's conjecture": "conj",
    "Kummer–Vandiver conjecture": "conj", "Lehmer's conjecture": "conj",
    "Leopoldt's conjecture": "conj", "N conjecture": "conj", "Szpiro's conjecture": "conj",
    "Stark conjectures": "conj", "Vojta's conjecture": "conj",
    "Serre's conjecture II": "conj", "Brumer–Stark conjecture": "conj",
    "Büchi's problem": "gen", "Brocard's problem": "gen", "Change-making problem": "gen",
    "Class number problem": "gen", "Hundred Fowls Problem": "gen",
    "Znám's problem": "gen", "Hermite's problem": "gen", "Pell's equation": "obj",
    "Thue equation": "obj", "Farey sequence": "obj", "Beatty sequence": "obj",
    "Congruum": "obj", "Formal group law": "obj", "Euler's totient function": "obj",
    "Sphere packing": "obj", "Sphere_packing": "obj", "Thabit number": "obj",
    "Artin–Hasse exponential": "obj", "Lubin–Tate formal group law": "obj",
    "Erdős–Graham problem": "gen", "Schoof's algorithm": "algo",
    "Schoof–Elkies–Atkin algorithm": "algo", "Tate's algorithm": "algo",
    "Short integer solution problem": "gen", "Hilbert's ninth problem": "gen",
    "Hilbert's twelfth problem": "gen", "Alpha-beta conjecture": "conj",
    "Euclid's theorem": "ok-check", "Serre's modularity conjecture": "conj-keep",
    "Catalan's conjecture": "conj-keep", "Carmichael's theorem": "ok-check",
    # --- inequalities ---
    "Bell's theorem": "field", "CHSH inequality": "field", "Leggett inequality": "field",
    "Leggett–Garg inequality": "field", "Inequalities in information theory": "gen",
    "Inequality (mathematics)": "gen", "Concentration inequality": "gen",
    "Correlation inequality": "gen", "Interpolation inequality": "gen",
    "Trace inequality": "gen", "Symmetrization methods": "gen", "Uncertainty principle": "gen",
    "Mahler volume": "obj", "Khabibullin's conjecture on integral inequalities": "conj",
    "Dittert conjecture": "conj", "Ross's conjecture": "conj",
}

# conj-keep / ok-check / gen-check / misnomer-check entries are NOT excluded: the tag is a
# review reminder only. Only exact reasons obj/conj/notthm/algo/field/gen/person exclude.
HARD_REASONS = {"obj", "conj", "notthm", "algo", "field", "gen", "person"}


def is_excluded(title):
    r = EXCLUDE.get(title)
    return r in HARD_REASONS if r else False


# ---------- force subject classification ----------
SUBJECT_OVERRIDES = {
    # geometric inequalities belong in named-inequality AND geo (cross-listed), primary geo:
}

# ---------- extra prompts an entry should ALSO appear in ----------
CROSS = {}

# ---------- tier overrides (promotions from deep_cut) ----------
TIER = {}

# ---------- hand-written aliases ----------
ALIASES = {}

# ---------- hand-written details ----------
DETAIL = {}

# ---------- manual additions not in any harvest ----------
MANUAL_ADD = []
