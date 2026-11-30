#!/usr/bin/env python3
"""Curated olympiad proof-technique expansion."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'scripts'))
import bank
ROOT=Path(__file__).resolve().parent; REPO=ROOT.parents[3]
OUT=REPO/'data/bank/answers/proof-technique'; OUT.mkdir(parents=True,exist_ok=True)
SRC='olympiad proof-strategy literature, MOP/OTIS handouts, and standard problem-solving texts'
def row(c,d,t='deep_cut',a=''):
 return {'canonical':c,'tier':t,'detail':d,'aliases':[x for x in a.split(';') if x],'source':SRC}
# Pipe-free rows: canonical~detail~tier~semicolon-separated aliases
R=r'''
Working backwards~Start from the desired conclusion and reduce it to hypotheses or simpler claims.~schooler~backward chaining
Casework~Split the problem into exhaustive cases and solve each case separately.~schooler~case analysis;division into cases
Complementary counting~Count the complement of a difficult set and subtract from the total.~schooler~complement counting
Inclusion-exclusion~Correct overlapping counts by alternating intersections of increasing depth.~schooler~PIE;inclusion exclusion principle
Stars and bars~Encode weak compositions as arrangements of identical stars and separating bars.~rare~sticks and stones
Recursion and dynamic programming~Define a family of smaller states and solve by recurrence rather than direct enumeration.~rare~dp method;recursive counting
Finite differences~Take repeated differences to detect polynomial behavior and evaluate sequences.~rare~method of finite differences
Reflection principle~Biject invalid lattice paths to reflected paths, especially in ballot-style counting.~deep_cut~andre reflection principle
Involution method~Pair almost all objects under an involution so fixed points or unpaired objects give the result.~deep_cut~involution principle
Sign-reversing involution~Cancel positive and negative terms by an involution that reverses sign.~deep_cut~
Lindström–Gessel–Viennot method~Count nonintersecting path systems through a determinant of path counts.~krillion~lgv method;lindstrom gessel viennot
Transfer-matrix method~Count walks or configurations by powers of a finite-state transition matrix.~deep_cut~transfer matrix
Cycle decomposition~Analyze permutations through disjoint cycles and their lengths.~rare~cycle index method
Compression and shifting~Repeatedly move mass toward a canonical configuration while preserving or improving the target quantity.~deep_cut~shifting argument;compression method
Exchange argument~Improve an alleged optimal object by exchanging one part for a better one.~rare~swapping argument;interchange argument
Averaging argument~Use an average to prove that at least one object is at least or at most that average.~schooler~average argument
First-moment method~Use expected value to show existence of an object with a desired count.~rare~first moment method
Alteration method~Choose a random object and delete or alter a small part to remove defects.~deep_cut~alteration argument
Lovász local lemma~Show that many weakly dependent bad events can simultaneously be avoided.~deep_cut~local lemma;lll
Second-moment method~Use variance and covariance to show a random variable is concentrated away from zero.~deep_cut~second moment method
Coupon-collector tail argument~Control completion time by estimating uncollected types after repeated random choices.~krillion~
Rost's coupling argument~Compare two random processes on one probability space so one dominates the other.~krillion~coupling argument
Markov inequality method~Bound the probability of a large nonnegative random variable by its expectation.~rare~markov bound
Chebyshev inequality method~Use variance to show concentration around the mean.~rare~chebyshev method
Graph-theoretic reformulation~Translate a combinatorial condition into vertices, edges, degrees, paths, or cycles.~schooler~graph reformulation
Handshaking argument~Relate the sum of degrees to twice the number of edges in a graph.~schooler~handshake lemma;degree counting
Edge counting~Count edges in two or more ways to force a graph-theoretic contradiction or bound.~rare~double counting edges
Extremal graph selection~Choose a vertex, path, or subset maximizing or minimizing a relevant graph parameter.~rare~extremal vertex argument
Longest-path argument~Take a longest path or cycle and use maximality to force endpoints or chords.~deep_cut~longest path method
Minimal counterexample~Choose the smallest object violating the claim and derive a smaller violation.~schooler~minimal criminal;smallest counterexample
Descent on a parameter~Associate a nonnegative integer measure that strictly decreases until termination.~rare~parameter descent
Monovariant energy argument~Use a quadratic or potential-like quantity that changes predictably at each step.~rare~potential function method;energy method
Potential-function method~Track progress through a cleverly chosen scalar potential rather than a simple count.~rare~potential method
Significant digit / carry argument~Use carries or digit positions in a base expansion to compare quantities.~deep_cut~carry argument;base expansion argument
Binary expansion method~Represent integers in binary and exploit powers of two, digits, or carries.~rare~binary digit argument
Kummer carry counting~Count carries in addition to obtain the p-adic valuation of a binomial coefficient.~deep_cut~kummer method
Legendre valuation count~Compute the exponent of a prime in factorials by Legendre's floor-sum formula.~rare~legendre formula method
Bounding exponents~Compare prime exponents on both sides rather than estimating the numbers themselves.~rare~valuation comparison
Prime-exponent comparison~Prove divisibility or equality by checking every prime valuation separately.~schooler~prime by prime comparison
Choosing a prime divisor~Select a prime divisor with special size or congruence properties to force a contradiction.~deep_cut~primitive prime divisor method
Smallest prime divisor argument~Use the least prime divisor of a number to control congruences or size.~deep_cut~spd argument
Modular obstruction~Show no solution exists by reducing the equation in a well-chosen modulus.~schooler~mod obstruction;modular arithmetic obstruction
Congruence classes~Classify variables by residue classes and exploit restrictions modulo a small integer.~schooler~residue class argument
Parity argument~Use evenness or oddness as the first obstruction or invariant.~plankton~parity
Modulo primes method~Reduce modulo several primes, often chosen from the equation itself, to restrict solutions.~rare~mod p method
Finite field reduction~Work in a finite field so polynomial identities, orders, or character sums become available.~deep_cut~reduction mod p
Hensel lifting~Lift a simple modular root to higher powers of a prime under derivative hypotheses.~deep_cut~hensel's lemma method;p adic lifting
Chinese remainder construction~Build an integer satisfying finitely many independent congruences.~schooler~crt construction
Size and residues~Combine crude magnitude estimates with modular restrictions to leave only finitely many cases.~rare~size modulo argument
Coprime factorization~Factor into coprime pieces so each piece must itself have a restricted multiplicative form.~schooler~relatively prime factorization
GCD chasing~Repeatedly take greatest common divisors and divisibility implications until variables are rigidly constrained.~rare~gcd chase
Euclidean algorithm descent~Run the Euclidean algorithm or imitate it to reduce coefficients or exponents.~rare~euclidean descent
Factoring method~Rewrite a Diophantine equation so finite factorization cases can be enumerated.~schooler~factor method;factorization method
Difference of squares method~Factor a difference of squares and compare bounded integer factors.~schooler~difference of squares
SFFT~Simon's Favorite Factoring Trick: add a constant so an expression factors as a product of linear terms.~rare~simons favorite factoring trick;adding a constant factorization
Root flipping~For a quadratic equation in integers, replace one root by the other root of the same quadratic.~deep_cut~root flip;vieta root flipping
Zsigmondy theorem~Use primitive prime divisors of exponential expressions, with listed exceptions.~deep_cut~zsigmondy
LTE~Use lifting-the-exponent valuations for powers sums and differences.~schooler~lifting the exponent;lte method
Order minimality~Choose the multiplicative order of a base and compare it with divisibility constraints.~rare~order argument
Primitive-root reduction~Reduce multiplicative congruences to exponent congruences using a primitive root.~deep_cut~primitive root method
Cyclotomic valuation method~Evaluate prime divisors of cyclotomic polynomials to control orders modulo primes.~deep_cut~cyclotomic method
Quadratic-residue obstruction~Exploit whether a quantity must or cannot be a quadratic residue modulo a prime.~rare~qr obstruction
Euler-criterion computation~Evaluate a power modulo a prime as a Legendre symbol.~deep_cut~euler criterion method
Thue's lemma method~Represent residues by small numerator and denominator using lattice-box counting.~krillion~thue lemma
Pell equation reduction~Rewrite an exponential or quadratic Diophantine problem as a Pell-type recurrence.~deep_cut~pell method
Quadratic form descent~Use automorphs of a quadratic form to generate a smaller representation.~krillion~quadratic descent
Infinite-product evaluation~Multiply or divide successive factors so a product telescopes.~rare~telescoping product
Substitution~Introduce new variables to normalize, symmetrize, or expose a familiar equation or inequality.~schooler~change of variables
Plug and pray~Substitute strategic values into a functional equation before understanding its structure.~rare~strategic substitution
Fixing one variable~Hold one variable constant in a functional equation and vary the other.~rare~partial substitution
Symmetry comparison~Compare two equations obtained by interchanging variables or indices.~rare~p x y versus p y x
Injectivity forcing~Use a functional equation to prove that equal outputs imply equal inputs.~rare~proving injectivity
Surjectivity forcing~Show every value occurs as an output, then choose preimages that simplify the equation.~rare~proving surjectivity
Iteration~Iterate a function or recurrence repeatedly to expose periodicity, growth, or contradiction.~rare~iterating the equation
Shift substitution~Translate an argument in a recurrence or functional equation to compare neighboring identities.~deep_cut~translation substitution
Zero forcing~Find or assume a zero and substitute around it to collapse a functional equation.~deep_cut~zero-chasing
Asymptotic comparison~Compare growth rates of two sides to rule out nonlinear or non-polynomial behavior.~deep_cut~growth comparison
Polynomial degree comparison~Compare degrees and leading coefficients once an unknown function is known to be polynomial.~rare~degree comparison
Coefficient comparison~Expand identities and equate coefficients of powers, monomials, or basis elements.~schooler~comparing coefficients
Difference equation method~Take consecutive differences to turn a sequence relation into a simpler recurrence.~rare~difference method
Characteristic roots~Solve a linear recurrence through roots of its characteristic polynomial.~rare~characteristic equation method
Matrix exponentiation~Encode a recurrence as a matrix power for rapid computation or asymptotic analysis.~deep_cut~matrix power method
Induction on variables~Reduce a multivariable claim by inducting on the number of active variables.~rare~multivariable induction
Cauchy induction~Prove the n-variable case by first handling powers of two and then descending.~deep_cut~forward backward induction;cauchy induction method
Reverse induction~Prove infinitely many convenient cases and induct backward to fill gaps.~deep_cut~backward induction
Tangent-line method~Bound a convex or concave one-variable function by a tangent chosen at the equality point.~schooler~tangent line method
Isolated fudging~Choose coefficients in a local inequality term by term so equality and degree requirements hold.~deep_cut~fudging;isolated fudging method
Balancing coefficients~Select constants in a weighted inequality so the equality cases match.~rare~coefficient balancing
Cauchy reverse technique~Apply Cauchy-Schwarz to a rearranged complement when direct Engel form goes the wrong way.~deep_cut~crt inequality method;reverse cauchy
Titu's lemma~Use the Engel form of Cauchy-Schwarz to bound sums of fractions.~schooler~engel form;cauchy engel
Jensen forcing~Apply convexity after reducing an inequality to a one-variable function of a sum.~schooler~jensen method
Karamata majorization~Use majorization and convexity to compare symmetric expressions.~deep_cut~karamata method
Muirhead comparison~Compare symmetric monomial averages using majorization of exponent vectors.~rare~muirhead method
Schur comparison~Use Schur's inequality to control degree-three symmetric expressions.~schooler~schur method
pqr method~Rewrite symmetric three-variable inequalities in elementary symmetric polynomials p, q, and r.~schooler~pqr
uvw reduction~For fixed p and q, reduce a symmetric inequality to endpoint cases in u and w.~deep_cut~uvw reduction
Equal-variable method~Use symmetry and extremality to reduce an inequality to cases with several equal variables.~deep_cut~ev method
Mixing variables~Replace two variables by their average or endpoint while controlling the target expression.~schooler~mixing variables method
Stronger mixing variables~Mix variables in a way that strengthens rather than merely preserves the inequality.~deep_cut~smv method
EV theorem~Use the equal-variable theorem to reduce symmetric inequalities to boundary or equal-variable cases.~deep_cut~equal variable theorem
Derivative test~Fix all but one variable and use one-variable calculus to locate extrema.~rare~one variable calculus method
Lagrange-multiplier heuristics~Inspect interior equality cases using Lagrange multipliers, then justify them olympiad-style.~deep_cut~lagrange method
Boundary method~Check compactness and boundary behavior separately from interior critical points.~deep_cut~boundary analysis
SOS method~Write a nonnegative expression as an explicit sum of squares with suitable coefficients.~schooler~sum of squares method;sos
SOS-Schur method~Use a sum-of-squares representation whose coefficients rely on Schur-type nonnegativity.~deep_cut~sos schur
Buffalo Way~Expand a symmetric inequality by ordering variables and substituting differences such as y=x+a.~deep_cut~buffalo method;bw method
Clearing denominators~Multiply through by positive denominators to convert fractions into polynomial inequalities.~schooler~cross multiplication
Symmetric reduction~Use symmetry to impose an ordering or equality pattern without loss of generality.~schooler~wlog symmetry reduction
Homogeneous normalization~Use homogeneity to set a convenient symmetric sum or product equal to one.~rare~normalize p q r
Dehomogenization~Introduce a homogeneous constraint so tools valid under a normalization can be applied.~deep_cut~rehomogenization
Majorization transfer~Transfer mass between variables while tracking whether the objective increases or decreases.~deep_cut~mass transfer method
Ratio method~Compare ratios of consecutive terms or factors instead of their absolute sizes.~rare~ratio comparison
Log-convexity method~Use convexity of a logarithmically transformed sequence or function.~deep_cut~log convexity
Holder at equality~Choose exponents in Hölder so all terms become proportional at the desired equality case.~deep_cut~holder balancing
Chebyshev rearrangement pairing~Pair similarly or oppositely sorted sequences and apply Chebyshev's sum inequality.~rare~chebyshev pairing
Rearrangement pairing~Choose the ordering of paired factors that maximizes or minimizes a sum of products.~schooler~rearrangement method
Auxiliary construction~Introduce a point, object, or algebraic expression not present in the original statement.~schooler~construction method
Unfolding reflection~Reflect part of a geometric configuration so a broken path becomes straight or an angle becomes simple.~rare~reflection unfolding
Rotation method~Rotate a figure or vector to turn length and angle relations into congruence or collinearity.~rare~rotation argument
Homothety chase~Track centers and ratios of homotheties to prove collinearity, tangency, or concurrence.~rare~homothety method
Radical-axis chase~Use pairwise radical axes and radical centers to prove concurrence or equal powers.~schooler~radical center chase
Power comparison~Compute powers of one point with respect to related circles in two ways.~rare~power chase
Phantom-point method~Define a point by one property and prove it coincides with the required point by uniqueness.~schooler~phantom points
Spiral-similarity chase~Use the center of a spiral similarity carrying one segment to another.~schooler~spiral similarity method
Inversion method~Invert about a convenient circle to turn circles into lines and angles into simpler incidence relations.~schooler~inversive method
Moving-points method~Vary one point projectively and prove a geometric relation by checking enough special positions.~rare~moving points method
Cross-ratio chase~Track cross ratios through perspectivities and projective involutions.~deep_cut~cross ratio method
Projective reduction~Apply a projective transformation sending a conic or line to a convenient model.~deep_cut~projective method
Mass points~Assign masses so cevian ratios become balances along the sides of a triangle.~schooler~mass point method
Coordinate bash~Place the figure in coordinates and compute the desired incidence or metric relation directly.~schooler~cartesian bash;coordinates method
Complex-number bash~Represent points as complex numbers and exploit rotations, circles, and conjugates algebraically.~schooler~complex bash
Barycentric computation~Use normalized barycentric coordinates and circle or line equations to compute incidences.~rare~barycentric bash
Trigonometric Ceva~Convert cevian concurrence into a product of sine ratios.~schooler~trig ceva method
Trigonometric form of Menelaus~Convert collinearity into signed products of sine ratios.~rare~trig menelaus
Area method~Compare or decompose areas to obtain ratios, collinearity, or concurrence.~schooler~areas method
Signed-area method~Use oriented areas so collinearity and interior/exterior cases disappear algebraically.~deep_cut~oriented area method
Vector method~Translate geometric incidence into vector equations and dot-product relations.~schooler~vectors method
Dot-product orthogonality test~Prove perpendicularity by showing a dot product is zero.~rare~dot product test
Determinant collinearity test~Prove collinearity by the vanishing of an oriented-area determinant.~deep_cut~determinant test
Euler-characteristic sweep~Relate vertices, edges, and faces after adding structure to a planar subdivision.~deep_cut~planar graph euler method
Probabilistic deletion~Randomly choose objects and delete one from each bad configuration to retain a large clean subset.~deep_cut~deletion method
Random partitioning~Randomly split vertices or objects into parts and use expected cross-interactions.~deep_cut~random partition method
Alteration plus expectation~Combine random construction with deterministic repair controlled by linearity of expectation.~deep_cut~random alteration
Linear programming bound~Relax an integer combinatorial quantity to linear constraints and bound the resulting program.~krillion~lp relaxation method
Entropy counting~Bound the number of objects by entropy or subentropy inequalities.~deep_cut~entropy counting
Compression entropy~Use entropy together with compression or shifting to bound extremal set systems.~krillion~entropy compression
Polynomial degree reduction~Reduce a polynomial identity or bound by comparing degrees after strategic substitutions.~rare~degree reduction
Finite-field polynomial method~Use polynomial factorization or nonvanishing over finite fields to control combinatorial objects.~deep_cut~finite field method
Coefficient extraction~Read a desired count or identity as a coefficient of a generating function.~rare~coefficient extraction
Roots-of-unity sieve~Select terms whose indices lie in arithmetic progressions by averaging roots of unity.~rare~roots of unity sieve
Discrete Fourier method~Use characters or roots-of-unity sums to detect periodic and modular structure.~deep_cut~fourier sieve
Rank argument~Bound the size of a set of vectors or events using the rank of an associated matrix.~rare~rank method
Dimension argument~Use vector-space dimension to force a linear dependence with desired combinatorial meaning.~rare~dimension counting
Nullstellensatz coefficient argument~Show a polynomial coefficient is nonzero, forcing existence of choices avoiding finite forbidden sets.~deep_cut~cn coefficient method
Chevalley-Warning argument~Count common zeros modulo a prime and use divisibility to force another solution.~krillion~chevalley warning
Cominatorial energy increment~Increment a structured subset whenever additive energy is large, as in additive-combinatorial proofs.~krillion~energy increment
Density increment~Pass to a structured substructure with increased density and iterate until randomness or structure wins.~krillion~density increment method
Induction on measure~Prove a continuous or geometric claim by inducting on dimension, measure, or number of boundary components.~deep_cut~measure induction
Continuity deformation~Continuously deform a configuration and show a sign or invariant cannot change without passing through the desired case.~rare~continuity method
Intermediate-value sign change~Use opposite signs at two parameter values to force a zero in between.~schooler~ivt sign change
Fixed-point argument~Construct a self-map whose fixed point is exactly the desired object.~deep_cut~fixed point method
Brouwer fixed-point argument~Use Brouwer's theorem when continuity and a convex compact domain are available.~deep_cut~brouwer method
Hex-style strategy stealing~Show first-player advantage or existence by borrowing an opponent's hypothetical winning move.~deep_cut~strategy stealing
Pairing strategy~Partition a game board or object set into pairs and answer every move in the paired cell.~rare~pairing strategy
Mirror strategy~Copy or reflect an opponent's moves to maintain symmetry.~rare~mirroring strategy
Symmetry breaking~Choose a first move or perturbation that destroys an opponent's symmetry-based strategy.~deep_cut~symmetry break
Tweedledum-tweedledee~A mirror or pairing response in which every move is answered by the corresponding move.~deep_cut~copycat strategy
Strategy transfer~Transfer a winning strategy from an analyzed game to a harder game through a reduction or embedding.~deep_cut~strategy reduction
Algorithmic termination~Show a procedure cannot continue indefinitely because its state space or measure is finite/decreasing.~rare~termination argument
Invariance under operations~Prove quantities unchanged by allowed operations and compare initial and target states.~schooler~invariant method
Sem invariant~Find a quantity whose parity, residue, or sign is invariant modulo the operations.~rare~semi invariant
Monovariant termination~Show a bounded quantity strictly decreases at every operation, forcing termination.~schooler~monovariant method
Well-ordering argument~Choose a least counterexample or minimal parameter using the well-ordering of positive integers.~rare~well ordering method
Extremal ordering~Order objects by size and repeatedly compare the smallest or largest available one.~rare~extremal ordering argument
Sweep-line method~Move a line across a geometric or combinatorial arrangement and process events in order.~deep_cut~sweep line method
Rotating-calipers method~Use parallel supporting lines around a convex polygon to examine diameter-type pairs.~krillion~rotating calipers
Ham-sandwich continuity~Use continuity or topology to bisect multiple measures simultaneously.~krillion~ham sandwich method
Kneser coloring argument~Use chromatic-number lower bounds of Kneser-type graphs in combinatorial geometry.~krillion~kneser method
'''
entries=[]; seen=set()
for line in R.strip().splitlines():
 c,d,t,a=line.split('~')
 if c in seen: print('internal duplicate',c); continue
 seen.add(c); entries.append(row(c,d,t,a))
json.dump(entries,open(OUT/'culture-techniques.json','w'),ensure_ascii=False,indent=2)
print('wrote',len(entries))
