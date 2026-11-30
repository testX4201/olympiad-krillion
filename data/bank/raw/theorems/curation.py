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

# --- geometry pass 1 (from extract scan) ---
EXCLUDE.update({
    "Affine plank problem": "conj", "Almost flat manifold": "obj", "Angular defect": "obj",
    "Flexible polyhedron": "obj", "Homography": "obj", "Mixed volume": "obj",
    "Transversal (geometry)": "obj", "Supporting hyperplane": "obj", "Wijsman convergence": "obj",
    "List of trigonometric identities": "gen", "Congruence (geometry)": "obj",
    "Constructible polygon": "obj", "CORDIC": "algo", "Curve-shortening flow": "obj",
    "Dévissage": "algo", "Disk covering problem": "conj", "Cartan formula": "gen",
    "Sylvester's triangle problem": "gen", "Tonelli's theorem (functional analysis)": "field",
    "Shadowing lemma": "field", "Splitting theorem": "gen", "Poisson summation formula": "field",
    "Hadamard three-lines theorem": "field", "Intersection theorem": "gen",
    "Quadratrix of Hippias": "obj", "Thébault's theorem": "gen",
    "Ekeland's variational principle": "field", "Fenchel's duality theorem": "field",
    "Fenchel–Moreau theorem": "field", "Moreau's theorem": "field",
    "M. Riesz extension theorem": "field", "Dieudonné's theorem": "field",
    "Kachurovskii's theorem": "field", "Hilbert projection theorem": "field",
    "Bipolar theorem": "field", "Vitali covering lemma": "field",
    "Hesse's principle of transfer": "gen", "Descartes's theorem": "inbank",
    "Minkowski's theorem": "inbank-nt", "Erdős–Szekeres theorem": "inbank-combo",
    "Sperner's lemma": "inbank-combo",
})

# conj-keep / ok-check / gen-check / misnomer-check entries are NOT excluded: the tag is a
# review reminder only. Only hard reasons exclude.
HARD_REASONS = {"obj", "conj", "notthm", "algo", "field", "gen", "person",
                "inbank", "inbank-nt", "inbank-combo", "inbank-geo", "inbank-alg", "inbank-ineq"}


def is_excluded(title):
    r = EXCLUDE.get(title)
    return r in HARD_REASONS if r else False


# ---------- force subject classification ----------
SUBJECT_OVERRIDES = {
    # geometry-of-numbers -> nt
    "Minkowski's second theorem": "nt", "Minkowski–Hlawka theorem": "nt",
    "Blichfeldt's theorem": "nt", "Schinzel's theorem": "nt",
    # combinatorial results misfiled under geometry categories
    "Szemerédi–Trotter theorem": "combo", "Tutte homotopy theorem": "combo",
    "Whitney's planarity criterion": "combo", "Boolean Pythagorean triples problem": "combo",
    # algebraic number theory -> nt
    "Dirichlet's unit theorem": "nt", "Hasse's theorem on elliptic curves": "nt",
    "Mordell–Weil theorem": "nt", "Albert–Brauer–Hasse–Noether theorem": "nt",
    "Hasse–Arf theorem": "nt", "Herbrand–Ribet theorem": "nt", "Neukirch–Uchida theorem": "nt",
    "Grunwald–Wang theorem": "nt", "Hasse norm theorem": "nt", "Kronecker–Weber theorem": "nt",
    "Ankeny–Artin–Chowla congruence": "nt", "Brumer bound": "nt",
    "Ferrero–Washington theorem": "nt", "Honda–Tate theorem": "nt",
    "Weil conjectures": "nt", "Deuring–Heilbronn phenomenon": "nt",
}

# ---------- extra prompts an entry should ALSO appear in ----------
CROSS = {
    "Radon's theorem": ["combo"],
}

# ---------- tier overrides (promotions from deep_cut) ----------
TIER = {
    # geometry promotions (olympiad fame)
    "British flag theorem": "schooler", "Varignon's theorem": "schooler",
    "Parallelogram law": "schooler", "Cavalieri's principle": "schooler",
    "Exterior angle theorem": "schooler", "Geometric mean theorem": "schooler",
    "Midpoint theorem (triangle)": "schooler",
    "Brahmagupta theorem": "rare", "Cayley–Bacharach theorem": "rare",
    "Circle packing theorem": "rare", "Incenter–excenter lemma": "rare",
    "Gauss–Bonnet theorem": "rare", "Monsky's theorem": "rare", "Fagnano's problem": "rare",
    "Erdős–Anning theorem": "rare", "Niven's theorem": "rare", "Four vertex theorem": "rare",
    "Radon's theorem": "rare", "Steinitz's theorem": "rare", "Theorema Egregium": "rare",
    "Newton's theorem (quadrilateral)": "rare", "Commandino's theorem": "rare",
    "Five points determine a conic": "rare",
    "Euler's rotation theorem": "rare", "Jordan curve theorem": "rare",
    "Pappus's centroid theorem": "rare", "Uniformization theorem": "rare",
    "Kepler conjecture": "rare", "Happy ending problem": "rare",
    "Qvist's theorem": "krillion", "Roberts's triangle theorem": "krillion",
    "Gerbaldi's theorem": "krillion", "Lee Hwa Chung theorem": "krillion",
    "Longuerre's theorem": "krillion", "Reuschle's theorem": "krillion",
    "Murakami–Yano formula": "krillion", "Pestov–Ionin theorem": "krillion",
}

# ---------- hand-written aliases ----------
ALIASES = {
    "Circle packing theorem": ["Koebe-Andreev-Thurston theorem", "KAT theorem"],
    "Myers's theorem": ["Bonnet-Myers theorem"],
    "Theorema Egregium": ["Gauss's Theorema Egregium", "Remarkable theorem"],
    "Pappus's centroid theorem": ["Guldinus theorem", "Pappus-Guldinus theorem"],
    "Non-squeezing theorem": ["Gromov's non-squeezing theorem"],
    "Kepler conjecture": ["Hales's theorem", "Kepler-Hales theorem"],
    "Geometric mean theorem": ["Right triangle altitude theorem", "Altitude-on-hypotenuse theorem"],
    "Midpoint theorem (triangle)": ["Midline theorem", "Midsegment theorem"],
    "Petr–Douglas–Neumann theorem": ["PDN theorem"],
    "Happy ending problem": ["Erdős-Szekeres cups-caps theorem", "Cups-caps theorem"],
    "Cross's theorem": ["Vecten's theorem"],
    "Uniformization theorem": ["Koebe uniformization theorem"],
    "Fagnano's problem": ["Schwarz's triangle problem"],
    "Euler's quadrilateral theorem": ["Euler's law on quadrilaterals"],
    "Cauchy's theorem (geometry)": ["Cauchy's rigidity theorem", "Cauchy rigidity theorem"],
    "Sphere theorem": ["Quarter-pinched sphere theorem"],
    "Pythagorean trigonometric identity": ["Pythagorean identity"],
    "Harcourt's theorem": ["Harcourt's formula"],
}

# ---------- hand-written details ----------
DETAIL = {
    "Besicovitch covering theorem": "A covering theorem guaranteeing a subcover of small bounded overlap of a subset of Euclidean space by balls centered on it.",
    "Cavalieri's principle": "Two regions with equal cross-sectional lengths at every height have the same area, and the 3D analogue for volumes.",
    "British flag theorem": "For a point P and rectangle ABCD (labeled cyclically), PA^2 + PC^2 = PB^2 + PD^2.",
    "Varignon's theorem": "The midpoints of the sides of any quadrilateral form a parallelogram whose area is half the original.",
    "Brahmagupta theorem": "In an orthodiagonal cyclic quadrilateral, the perpendicular from the intersection of the diagonals to a side bisects the opposite side.",
    "Incenter–excenter lemma": "The midpoint of arc BC of a triangle's circumcircle is equidistant from B, C, the incenter I and the A-excenter.",
    "Niven's theorem": "The only rational multiples of pi in [0, pi/2] whose sine is rational are 0, pi/6 and pi/2.",
    "Monsky's theorem": "A square cannot be dissected into an odd number of triangles of equal area.",
    "Radon's theorem": "Any d+2 points in R^d can be split into two disjoint subsets whose convex hulls intersect.",
    "Gauss–Bonnet theorem": "The integral of Gaussian curvature over a compact surface equals 2pi times its Euler characteristic.",
    "Theorema Egregium": "Gauss's result that the Gaussian curvature of a surface is intrinsic: it depends only on distances measured within the surface.",
    "Kepler conjecture": "Hales's theorem: no packing of congruent spheres in 3-space is denser than face-centered cubic packing.",
    "Circle packing theorem": "Every planar graph can be realized as the tangency graph of non-overlapping circles, uniquely for triangulations.",
    "Cayley–Bacharach theorem": "If two cubics meet in nine points, then any cubic through eight of them passes through the ninth.",
    "Fagnano's problem": "The inscribed triangle of minimal perimeter in an acute triangle is the orthic triangle.",
    "Erdős–Anning theorem": "If infinitely many points in the plane are pairwise at integer distances, they all lie on a straight line.",
    "Four vertex theorem": "Every simple closed smooth plane curve has at least four vertices (local extrema of curvature).",
    "Steinitz's theorem": "A graph is the edge graph of a convex polyhedron iff it is planar and 3-connected.",
}

# --- algebra pass ---
EXCLUDE.update({
    # algorithms
    "Abramov's algorithm": "algo", "Bareiss algorithm": "algo", "Bartels–Stewart algorithm": "algo",
    "Berlekamp's algorithm": "algo", "Berlekamp–Rabin algorithm": "algo", "Berlekamp–Welch algorithm": "algo",
    "Berlekamp–Zassenhaus algorithm": "algo", "Birkhoff algorithm": "algo", "Buchberger's algorithm": "algo",
    "Cantor–Zassenhaus algorithm": "algo", "Damm algorithm": "algo", "Faddeev–LeVerrier algorithm": "algo",
    "FGLM algorithm": "algo", "Freivalds' algorithm": "algo", "Gosper's algorithm": "algo",
    "Index calculus algorithm": "algo", "Knuth–Eve algorithm": "algo", "Lindsey–Fox algorithm": "algo",
    "Matrix multiplication algorithm": "algo", "Minimum degree algorithm": "algo", "Neville's algorithm": "algo",
    "P-group generation algorithm": "algo", "Pollard's kangaroo algorithm": "algo",
    # objects / concepts / theories / problems
    "Additive identity": "obj", "Adjoint functors": "obj", "Arakelov theory": "obj",
    "Bass–Serre theory": "obj", "Bauerian extension": "obj", "Cohen–Macaulay ring": "obj",
    "Composition series": "obj", "Conjugacy problem": "gen", "Burnside problem": "gen",
    "Cubic surface": "obj", "Diffie–Hellman problem": "gen", "Discrete series representation": "obj",
    "Embedding problem": "gen", "Euler characteristic": "obj", "Finitely generated abelian group": "obj",
    "Formula": "gen", "Free Lie algebra": "obj", "Group action": "obj", "Group isomorphism problem": "gen",
    "Height": "obj", "Hidden subgroup problem": "gen", "Hurwitz space": "obj", "Identity": "gen",
    "Identity component": "obj", "Image": "obj", "Injective module": "obj", "Inverse Galois problem": "gen",
    "Isogeny": "obj", "Isomorphism problem of Coxeter groups": "gen", "Jordan algebra": "obj",
    "Kernel": "obj", "Kurosh problem": "gen", "Laws of form": "notthm",
    "Linear complementarity problem": "gen", "Matrix mortality problem": "gen",
    "Mixed linear complementarity problem": "gen", "Moufang loop": "obj", "Multiplicity theory": "obj",
    "Nested radical": "obj", "Nielsen theory": "obj", "Orthogonal Procrustes problem": "gen",
    "Polynomial identity ring": "obj", "Polynomial identity testing": "gen", "Primary decomposition": "obj",
    "Puiseux series": "obj", "Pythagorean field": "obj", "Quadratic eigenvalue problem": "gen",
    "Quartic equation": "obj", "Hilbert's fifth problem": "gen", "Hilbert's fourteenth problem": "gen",
    "Hilbert's thirteenth problem": "gen", "Hilbert's fifth": "gen",
    "Homological conjectures in commutative algebra": "gen", "Isomorphism theorems": "gen",
    "Brauer's three main theorems": "gen", "Basic theorems in algebraic K-theory": "gen",
    "Prüfer theorems": "gen-check", "Hawkins-Simon condition": "gen",
    # open conjectures (algebra-flavored)
    "Andrews–Curtis conjecture": "conj", "Arthur's conjectures": "conj", "Bass–Quillen conjecture": "conj",
    "Baum–Connes conjecture": "conj", "Brauer's k(B) conjecture": "conj", "Carlitz–Wan conjecture": "conj",
    "Crouzeix's conjecture": "conj", "Dade's conjecture": "conj", "Demazure conjecture": "conj",
    "Determinantal conjecture": "conj", "Dixmier conjecture": "conj", "Eilenberg–Ganea conjecture": "conj",
    "Farrell–Jones conjecture": "conj", "Goncharov conjecture": "conj", "Gras conjecture": "conj",
    "Gudkov's conjecture": "conj", "Halperin conjecture": "conj", "Hanna Neumann conjecture": "conj",
    "Herzog–Schönheim conjecture": "conj", "Hilbert–Smith conjecture": "conj", "Hodge conjecture": "conj",
    "Jacobian conjecture": "conj", "Jacobson's conjecture": "conj", "Kaplansky's conjectures": "conj",
    "Karoubi conjecture": "conj", "Kneser–Tits conjecture": "conj", "Köthe conjecture": "conj",
    "Lange's conjecture": "conj", "Lovász conjecture": "conj", "McKay conjecture": "conj",
    "Monomial conjecture": "conj", "N! conjecture": "conj", "Nagata's conjecture": "conj",
    "Nakayama's conjecture": "conj", "Milnor conjecture": "conj-keep",
    "Ahlfors measure conjecture": "conj",
    # algebraic topology / homotopy theory (not algebra for this game)
    "Borsuk–Ulam theorem": "inbank-combo", "Brown's representability theorem": "field",
    "Dold–Kan correspondence": "field", "Dold–Thom theorem": "field", "Eilenberg–Zilber theorem": "field",
    "Excision theorem": "field", "Freudenthal suspension theorem": "field", "Hairy ball theorem": "field",
    "Homotopy excision theorem": "field", "Hopf theorem": "field", "Hopf–Whitney theorem": "field",
    "Hurewicz theorem": "field", "Invariance of domain": "field", "Kan–Thurston theorem": "field",
    "Künneth theorem": "field", "Landweber exact functor theorem": "field", "Lefschetz fixed-point theorem": "field",
    "Poincaré duality": "field", "Hahn–Banach theorem": "field", "Kuiper's theorem": "field",
    "Hattori–Stong theorem": "field", "Ahlfors finiteness theorem": "field",
    "Mitchell's embedding theorem": "field", "Eilenberg–Watts theorem": "field",
})

# algebra promotions
TIER.update({
    "Abel–Ruffini theorem": "schooler", "Cayley–Hamilton theorem": "schooler",
    "Cramer's rule": "schooler", "De Morgan's laws": "schooler",
    "Fundamental theorem of Galois theory": "rare", "Hilbert's basis theorem": "rare",
    "Hilbert's syzygy theorem": "rare", "Hilbert's theorem 90": "rare",
    "Kronecker–Weber theorem": "rare", "Maschke's theorem": "rare", "Nakayama's lemma": "rare",
    "Noether normalization lemma": "rare", "Primitive element theorem": "rare",
    "Lüroth's theorem": "rare", "Ping-pong lemma": "rare", "Nielsen–Schreier theorem": "rare",
    "Farkas' lemma": "rare", "Frobenius reciprocity": "rare", "Polarization identity": "rare",
    "Freshman's dream": "rare", "Sophie Germain's identity": "rare",
    "Cassini and Catalan identities": "rare", "Euler's identity": "too_clever",
    "Quadratic formula": "schooler", "Binomial theorem": "schooler",
    "Dimension theorem for vector spaces": "rare", "Correspondence theorem": "rare",
    "Fitting lemma": "deep_cut", "Five lemma": "rare", "Snake lemma": "rare",
    "Krivine–Stengle Positivstellensatz": "deep_cut",
    "Feit–Thompson theorem": "rare", "Classification of finite simple groups": "rare",
    "Gromov's theorem on groups of polynomial growth": "rare",
    "Bézout's theorem": "rare", "Max Noether's theorem on curves": "deep_cut",
    "Mordell–Weil theorem": "rare", "Ax–Grothendieck theorem": "deep_cut",
    "Matsusaka's big theorem": "krillion", "Hudde's rules": "krillion",
    "Maximum-Minimums identity": "krillion",
})

ALIASES.update({
    "Abel–Ruffini theorem": ["Abel's impossibility theorem", "Abel-Ruffini"],
    "Cayley–Hamilton theorem": ["Cayley-Hamilton"],
    "Kronecker–Weber theorem": ["Kronecker-Weber"],
    "Classification of finite simple groups": ["CFSG", "Enormous theorem"],
    "Feit–Thompson theorem": ["Odd order theorem", "Feit-Thompson"],
    "Freshman's dream": ["Freshman's binomial theorem", "Child's binomial theorem"],
    "Ping-pong lemma": ["Table tennis lemma", "Klein bottle criterion"],
    "Cassini and Catalan identities": ["Cassini's identity", "Catalan's identity", "Simson's identity"],
    "Euler's identity": ["Euler identity", "e^(i*pi) + 1 = 0"],
    "Krivine–Stengle Positivstellensatz": ["Positivstellensatz", "Stengle's Positivstellensatz"],
    "Primitive element theorem": ["Theorem of the primitive element"],
    "Mordell–Weil theorem": ["Mordell-Weil"],
})

DETAIL.update({
    "Abel–Ruffini theorem": "There is no general algebraic solution by radicals to polynomial equations of degree five or higher.",
    "Cayley–Hamilton theorem": "Every square matrix satisfies its own characteristic polynomial equation.",
    "Cramer's rule": "Solves a linear system Ax=b with invertible A as ratios of determinants: x_i = det(A_i)/det(A).",
    "Kronecker–Weber theorem": "Every finite abelian extension of the rationals is contained in a cyclotomic field.",
    "Feit–Thompson theorem": "Every finite group of odd order is solvable.",
    "Freshman's dream": "In characteristic p, (x+y)^p = x^p + y^p (and the joking name for the common error).",
    "Ping-pong lemma": "Two group elements acting on disjoint ping-pong subsets of a set generate a free subgroup.",
    "Cassini and Catalan identities": "For consecutive Fibonacci numbers, F(n-1)F(n+1) - F(n)^2 = (-1)^n (Cassini) and its generalization (Catalan).",
    "Farkas' lemma": "Exactly one of these holds: b is a nonnegative combination of rows of A, or a separating hyperplane exists.",
    "Polarization identity": "An inner product is determined by its induced norm, e.g. <x,y> = (|x+y|^2 - |x-y|^2)/4 in real spaces.",
    "Hilbert's basis theorem": "If R is Noetherian, then so is the polynomial ring R[x].",
    "Nakayama's lemma": "If M is finitely generated over a ring and IM = M for an ideal I in the Jacobson radical, then M = 0.",
    "Lüroth's theorem": "Every intermediate field between K and K(t) purely transcendental over K is itself a simple transcendental extension.",
    "Maschke's theorem": "For a finite group G and field of characteristic not dividing |G|, every representation is completely reducible.",
    "Primitive element theorem": "Every finite separable field extension is simple: it can be generated by a single element.",
    "Noether normalization lemma": "Every finitely generated algebra over a field is integral over a polynomial subring.",
})

# ---------- canonical-name overrides (keep disambiguators, fix names) ----------
CANON_OVERRIDES = {
    "Midpoint theorem (conics)": "Midpoint Theorem (Conics)",
    "Midpoint theorem (triangle)": "Midpoint Theorem (Triangle)",
    "Carnot's theorem (inradius, circumradius)": "Carnot's Theorem",
    "Carnot's theorem (conics)": "Carnot's Theorem (Conics)",
    "Carnot's theorem (perpendiculars)": "Carnot's Perpendiculars Theorem",
    "Newton's theorem (quadrilateral)": "Newton's Theorem (Quadrilateral)",
    "Cauchy's theorem (geometry)": "Cauchy's Rigidity Theorem",
}

# ---------- manual additions not in any harvest ----------
MANUAL_ADD = []
