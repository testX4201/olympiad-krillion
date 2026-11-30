#!/usr/bin/env python3
"""Curated olympiad-geometry configurations, lemmas, and tools."""
import json
from pathlib import Path
REPO=Path(__file__).resolve().parents[4]; OUT=REPO/'data/bank/answers/geo-config-lemma'; OUT.mkdir(parents=True,exist_ok=True)
SRC='classical Euclidean-geometry literature, ETC/Gibert terminology, and olympiad geometry handouts'
def row(c,d,t='deep_cut',a=''):
 return {'canonical':c,'tier':t,'detail':d,'aliases':[x for x in a.split(';') if x],'source':SRC}
R=r'''
Ceva configuration~Concurrent cevians whose side ratios multiply to one.~schooler~ceva;cevian concurrence
Menelaus configuration~A transversal cutting the three side-lines of a triangle with signed ratio product minus one.~schooler~menelaus
Trigonometric Ceva~The sine-ratio form of cevian concurrence in a triangle.~rare~trig ceva
Van Aubel theorem~A ratio identity connecting cevian segments through a concurrence point.~deep_cut~van aubel
Routh theorem~Area formula for the inner triangle determined by three nonconcurrent cevians.~deep_cut~routh
Mass-points configuration~Ratio problem solved by balancing assigned masses along triangle sides.~schooler~mass points
Desargues configuration~Two perspective triangles whose corresponding side intersections are collinear.~rare~desargues
Pappus configuration~Two triples of collinear points producing three collinear cross-intersections.~rare~pappus
Pappus chain~A chain of successively tangent circles inside an arbelos.~deep_cut~pappus circle chain
Casey's theorem~Generalized Ptolemy relation for four circles tangent to a common circle.~deep_cut~casey theorem;generalized ptolemy
Ptolemy configuration~Cyclic quadrilateral whose diagonal product equals the sum of products of opposite sides.~schooler~ptolemy
Ptolemy inequality~Inequality form of Ptolemy valid for every quadrilateral, with cyclic equality.~rare~ptolemy inequality
Miquel configuration~Circles through triples of points in a complete quadrilateral concur at the Miquel point.~schooler~miquel theorem
Pivot theorem~Miquel concurrence produced when points move on the side-lines of a fixed triangle.~rare~miquel pivot theorem;pivot theorem
Reim's theorem~Parallelism criterion in chained cyclic quadrilaterals and their intersections.~deep_cut~reim
Sondat's theorem~For orthologic perspective triangles, the perspector and orthology centers are collinear.~krillion~sondat
Monge's theorem~The three external similicenters of three circles are collinear.~rare~monge theorem;three circles theorem
D'Alembert theorem~Form of Monge's theorem using one internal and two external similicenters.~deep_cut~dalembert theorem
Gauss line~Line through the midpoints of the three diagonals of a complete quadrilateral.~deep_cut~gauss line of complete quadrilateral
Newton line~Line through midpoints of the diagonals of a tangential or complete quadrilateral.~deep_cut~newton line
Newton–Gauss line~Complete-quadrilateral line containing the diagonal midpoints.~deep_cut~newton gauss
Steiner line~Line of orthocenters of the four triangles in a complete quadrilateral.~deep_cut~steiner line
Miquel spiral center~Center of the spiral similarity determined by two segments of a complete quadrilateral.~rare~miquel spiral similarity
Butterfly theorem~Equal chords created by the midpoint of a chord in a circle.~rare~butterfly
Eyeball theorem~Tangents from the centers of two circles to the other circle cut equal chord lengths.~deep_cut~eyeball
Seven circles theorem~A ring of six tangent circles around a central circle forces a seventh concurrence or tangency relation.~deep_cut~seven circles
Six circles theorem~A cyclic chain of tangent circles in a triangle closes after six circles.~deep_cut~six circles
Five circles theorem~Circle chain theorem in which successive tangencies force a fifth cyclic relation.~deep_cut~five circles
Arbelos~Shoemaker's-knife region bounded by three mutually tangent semicircles.~rare~shoemakers knife
Bankoff triplet circle~Bankoff's circle in the arbelos congruent to Archimedes' twin circles.~krillion~bankoff circle
Schoch circles~A family of notable equal circles associated with the arbelos.~krillion~schoch circle
Woo circles~Infinite family of arbelos circles generalizing the Archimedean twins.~krillion~woo circle
Steiner chain~A ring of tangent circles between two nonconcentric circles.~deep_cut~steiner porism chain
Descartes circle configuration~Four mutually tangent circles whose curvatures satisfy Descartes' relation.~rare~descartes circles;kiss precisely
Ford circles~Tangent circles at rational points of the number line with curvatures determined by denominators.~deep_cut~ford circle
Malfatti circles~Three mutually tangent circles inscribed in the corners of a triangle.~deep_cut~malfatti configuration
Japanese theorem for cyclic quadrilaterals~Incenter-configuration identity obtained by triangulating a cyclic quadrilateral.~deep_cut~japanese theorem
Japanese theorem for cyclic polygons~Sum of inradii in a triangulated cyclic polygon is independent of triangulation.~krillion~japanese polygon theorem
Tangent-secant configuration~Power relation comparing a tangent length with a secant's external and whole lengths.~schooler~tangent secant theorem
Intersecting chords configuration~Power relation for products of segments of crossing chords.~schooler~intersecting chords
Common-tangent homothety~A common external tangent intersection is a homothety center of two circles.~rare~common tangent lemma
Insimilicenter~Internal center of similitude of two nonconcentric circles.~rare~internal similicenter
Circle of antisimilitude~Circle through intersection points of two circles that swaps them under inversion.~deep_cut~antisimilitude circle
Orthogonal circles~Circles meeting at right angles, equivalently with tangents perpendicular at intersections.~schooler~orthogonal circle
Midcircle~Circle inverting two given circles into each other when it exists.~deep_cut~mid circle
Radical circle~Circle orthogonal to three given circles in a coaxal discussion.~deep_cut~radical circle
Apollonius problem~Construct a circle tangent to three given circles or lines.~rare~apollonius configuration
Bevan point~Reflection of the circumcenter in the incenter and center of the excentral circumcircle.~deep_cut~bevan
Spieker center~Incenter of the medial triangle and center of mass of the triangle's perimeter.~deep_cut~spieker
Gergonne point~Concurrence point of cevians to the incircle contact points.~rare~gergone
Nagel point~Concurrence point of cevians to the excircle contact points.~rare~nagel
Mittenpunkt~Intersection of lines joining excircle centers to opposite side midpoints.~deep_cut~middlespoint
Schiffler point~Concurrence of Euler lines of four triangles formed by the incenter.~deep_cut~schiffler
Exeter point~Perspector associated with tangents at the vertices of the circumcircle.~deep_cut~exeter
First Fermat point~Point minimizing total distance to triangle vertices when all angles are below 120 degrees.~rare~fermat point;torricelli point
Second Fermat point~Second isogonic center, constructed using inward equilateral triangles.~deep_cut~second fermat
Isogonic centers~The two Fermat points, characterized by equal angular relations to the sides.~deep_cut~isogonic center
Isodynamic points~Inverse images of the Fermat points in the circumcircle, tied to Apollonius circles.~deep_cut~isodynamic point
Torricelli configuration~Equilateral-triangle construction used to locate the Fermat point.~deep_cut~torricelli tree
Napoleon configuration~Equilateral triangles erected externally or internally on a triangle's sides.~rare~napoleon theorem
Outer Napoleon triangle~Equilateral triangle formed by centers of outward Napoleon triangles.~deep_cut~outer napoleon
Inner Napoleon triangle~Equilateral triangle formed by centers of inward Napoleon triangles.~deep_cut~inner napoleon
Kiepert hyperbola~Rectangular circumhyperbola of isogonally conjugate points parameterized by Kiepert triangles.~deep_cut~kiepert
Jerabek hyperbola~Rectangular circumhyperbola through vertices, orthocenter, and circumcenter.~deep_cut~jerabek
Feuerbach hyperbola~Rectangular circumhyperbola associated with the incenter and Nagel-line geometry.~krillion~feuerbach hyperbola
Neuberg configuration~Locus of points whose reflections or isogonal conjugates align through the Euler line.~deep_cut~neuberg cubic configuration
Orthocubic configuration~Triangle cubic or locus built from perpendicularity conditions.~krillion~orthocubic
Droz-Farny line~Pair of perpendicular lines through the orthocenter producing collinear axis intercepts.~krillion~droz farny
Orthopole~Point associated with projecting triangle vertices onto a line; the orthopoles satisfy cyclic relations.~krillion~orthopole theorem
Orthologic triangles~Two triangles whose perpendiculars from corresponding vertices concur.~deep_cut~orthology
Carnot perpendicularity criterion~Criterion for concurrence of perpendiculars in terms of alternating squared side sums.~deep_cut~carnot perpendiculars
Pedal circle theorem~Pedal points of three side-lines are concyclic under the appropriate complete-quadrilateral conditions.~deep_cut~pedal circle
Pedal polygon method~Projecting a point onto side-lines to encode metric and angular information.~rare~pedal method
Cevian triangle~Triangle formed by the feet of three concurrent cevians.~rare~cevian triangle of point
Anticevian triangle~Triangle for which a given triangle is the cevian triangle of a point.~deep_cut~anticevian
Medial triangle~Triangle whose vertices are the side midpoints.~schooler~midpoint triangle
Excentral triangle~Triangle formed by the three excenter points.~schooler~excentral
Intouch triangle~Contact triangle formed by the incircle's touchpoints.~rare~contact triangle
Extouch triangle~Triangle formed by the three excircle touchpoints on the sides.~deep_cut~extouch
Circumcevian triangle~Triangle formed where cevians meet the circumcircle again.~deep_cut~circumcevian
Anticomplementary triangle~Triangle for which the original triangle is the medial triangle.~rare~anticomplement triangle
Tangential triangle of contact~Triangle formed by tangents to the incircle or circumcircle at contact points.~deep_cut~contact tangential triangle
Reflection triangle~Triangle formed by reflecting a point in the three side-lines.~deep_cut~reflection triangle of point
Orthic axis~Axis formed by intersections of corresponding sides of a triangle and its orthic triangle.~deep_cut~orthic axis
Lemoine axis~Tripolar line of the symmedian point with respect to the triangle.~deep_cut~lemoine axis
Tripolar line~Line of side-line intersections associated with a point by trilinear polarity.~deep_cut~tripolar
Trilinear polar~Polar line of a point with respect to a reference triangle in trilinear geometry.~deep_cut~trilinear polar
Perspectrix~Line along which corresponding sides of two perspective triangles meet.~deep_cut~perspective axis
Perspector~Point through which corresponding vertex lines of two perspective triangles concur.~rare~perspective center
Cyclocevian conjugate~Point whose cyclocevian triangle corresponds to that of another point.~krillion~cyclocevian conjugate
Cross conjugate~Triangle-center transformation defined using cross ratios or cross-products of cevian feet.~krillion~cross conjugate
Cevapoint~Composite triangle-center transformation built from two cevian constructions.~krillion~cevapoint
Antigonal conjugate~Reflection-type conjugate defined by equal angles around vertices.~krillion~antigonal conjugate
Feuerbach theorem~The nine-point circle is internally tangent to the incircle and externally tangent to the excircles.~schooler~feuerbach
Feuerbach point~Tangency point of the incircle and nine-point circle.~rare~feuerbach point
Excentral Feuerbach points~Tangency points of the excircles with the nine-point circle.~deep_cut~feuerbach excircle points
Nine-point center configuration~The nine-point center is the midpoint of orthocenter and circumcenter.~schooler~nine point center
Euler segment ratios~Centroid divides the Euler segment with a fixed ratio, and the nine-point center is another midpoint.~rare~euler line ratios
Orthocentric system~Four points each of which is the orthocenter of the other three.~rare~orthocentric quadrilateral
Orthocentric reflection system~Reflections of one point of an orthocentric system produce the associated nine-point circle.~deep_cut~orthocentric reflections
Hagge circle~Circle through reflections or related images of vertices associated with a point on the circumcircle.~krillion~hagge
Fuhrmann circle~Circle through notable centers including Nagel and orthocenter-related points.~krillion~fuhrmann
Orthocentroidal circle~Circle with diameter joining the orthocenter and centroid.~deep_cut~orthocentroidal
Brocard circle~Circle through symmedian-related Brocard points and the circumcenter.~deep_cut~brocard circle
Brocard axis~Line through circumcenter and symmedian point, perpendicular to the Brocard diameter geometry.~deep_cut~brocard axis
First Brocard point~Point whose directed angles to sides satisfy the cyclic Brocard equality.~rare~brocard point
Second Brocard point~The isogonal mate of the first Brocard point.~deep_cut~second brocard
Brocard porism~Family of triangles sharing Brocard angle, circumcircle, and symmedian structure.~krillion~brocard porism
Lemoine circle~Circle through six notable intersections associated with parallels to triangle sides.~deep_cut~first lemoine circle
Cosine circle~Second Lemoine circle whose chord lengths are proportional to cosines of the angles.~deep_cut~second lemoine circle;cosine circle
Tucker circle~Family of circles determined by six points formed from antiparallel parallels.~deep_cut~tucker circle
Taylor circle~Tucker circle obtained from projections of orthic-triangle feet onto the sides.~krillion~taylor circle
Adams circle~Circle associated with Gergonne/contact geometry in a triangle.~krillion~adams circle
Conway circle~Circle through points obtained by extending side lengths along triangle sides.~krillion~conway circle
Steiner circumellipse~Circumellipse centered at the centroid, the affine image of the circumcircle of an equilateral model.~deep_cut~steiner ellipse
Steiner inellipse~Inellipse tangent at side midpoints and centered at the centroid.~deep_cut~steiner inellipse
Director circle~Locus of points from which tangents to a central conic are perpendicular.~deep_cut~orthoptic circle
Orthoptic circle~Circle of perpendicular tangencies to an ellipse or hyperbola.~deep_cut~director circle of conic
Frégier point~Point through which chords perpendicular at a fixed point of a conic pass after involution.~krillion~fregier point
Nine-point conic~Conic through the midpoints and diagonal points associated with four points.~deep_cut~nine point conic
Eleven-point conic~Conic through centers and midpoints associated with a complete quadrilateral.~krillion~eleven point conic
Conic through five points~Five general points determine a unique conic, a basic projective tool.~rare~five point conic
Cayley-Bacharach theorem~Two cubics through eight points force the ninth common point on every cubic through them.~deep_cut~cayley bacharach
Chasles' theorem~If two cubics meet in nine points, any cubic through eight passes through the ninth.~deep_cut~chasles theorem
Carnot conic theorem~Criterion relating six side-line intersection points lying on a conic.~deep_cut~carnot conic
Desargues involution theorem~A complete quadrilateral cuts an involution on every line not through its vertices.~rare~desargues involution;dit
Projective involution~An involutive projectivity on a line or conic, often used in moving-points proofs.~deep_cut~involution
Cross ratio~Projectively invariant ratio of four collinear or concurrent objects.~schooler~crossratio
Harmonic division~Four collinear points with cross ratio minus one.~schooler~harmonic range
Complete quadrangle~Four points and all six joining lines, dual to a complete quadrilateral.~deep_cut~quadrangle
Diagonal triangle~Triangle formed by the three diagonal points of a complete quadrangle.~deep_cut~diagonal points triangle
Polar reciprocation~Duality exchanging points and lines with respect to a conic.~rare~reciprocation
La Hire's theorem~If a point lies on the polar of another, then the second lies on the polar of the first.~deep_cut~la hire
Pole-polar chase~Repeated use of La Hire and polarity to transfer incidence relations.~rare~polar chase
Degenerate conic method~Treat pairs of lines or repeated lines as conics in Cayley-Bacharach arguments.~deep_cut~degenerate conic
Isoptic cubic~Locus of points seeing a segment or circle-pair under equal angles, used as a sweeping curve.~deep_cut~isoptic method
Circular points at infinity~The two complex points through which every circle passes in projective geometry.~deep_cut~circular points
Absolute involution~Involution conjugating directions through the circular points, encoding perpendicularity projectively.~krillion~absolute
Line at infinity~Projective line whose intersections encode parallelism and directions.~rare~infinity line
Midpoint-parallel lemma~A line through a side midpoint parallel to another side bisects the third side.~schooler~midpoint lemma
Varignon theorem~Side midpoints of any quadrilateral form a parallelogram.~schooler~varignon
Euler quadrilateral theorem~Parallelogram law relating squares of sides and diagonals in a quadrilateral.~deep_cut~euler quadrilateral law
Brahmagupta configuration~In an orthodiagonal cyclic quadrilateral, the perpendicular from an intersection point bisects the opposite side.~deep_cut~brahmagupta theorem
Pitot theorem~In a tangential quadrilateral, sums of lengths of opposite sides are equal.~schooler~pitot
Urquhart theorem~Equality of two broken-line lengths in a configuration often called the most elementary theorem of Euclidean geometry.~krillion~urquhart
Fuss theorem~Relation among inradius, circumradius, and center distance in a bicentric quadrilateral.~deep_cut~fuss
Newton theorem for tangential quadrilaterals~The incenter of a tangential quadrilateral lies on its Newton line.~deep_cut~newton tangential theorem
Poncelet closure theorem~A polygonal chain inscribed in one conic and circumscribed about another closes universally if once.~deep_cut~poncelet porism
Bicentric porism~Poncelet closure specialized to triangles or quadrilaterals between incircle and circumcircle.~deep_cut~bicentric closure
Incentral triangle~Triangle whose vertices are the incenters of triangles adjacent to a complete quadrilateral.~krillion~incentral
Circumcenter reflection lemma~Reflections of the circumcenter in the sides are tied to perpendicular bisectors and nine-point geometry.~rare~circumcenter reflection
Altitude midpoint lemma~Useful equal lengths and midpoints appearing along altitudes in acute triangles.~rare~altitude midpoint
External angle-bisector lemma~External bisector divides the opposite side-line in the ratio of adjacent sides.~schooler~external bisector theorem
Internal angle-bisector configuration~Internal bisector gives side ratios and meets the circumcircle at an arc midpoint.~schooler~angle bisector configuration
Arc-midpoint incenter lemma~The midpoint of arc BC is equidistant from B, C, and the incenter.~schooler~arc midpoint lemma;fact five arc
Equal tangents lemma~Tangents drawn to a circle from one external point have equal lengths.~schooler~equal tangents
Two-tangent configuration~Equal tangent lengths plus radii to contact points create congruent right triangles.~schooler~two tangent lemma
Incircle touchpoint lengths~Side tangent lengths are s-a, s-b, and s-c in a triangle.~schooler~touchpoint length lemma
Excircle touchpoint lengths~Excircle tangency positions are expressed in semiperimeter pieces.~rare~excircle lengths
Homothety at incircle~Incircle and excircle tangency points often line up through a homothety or reflection.~deep_cut~incircle excircle homothety
A-excircle tangency lemma~Tangency and arc relations involving the A-excircle and angle bisectors.~deep_cut~a excircle lemma
Cevian perpendicularity lemma~Trigonometric or Carnot-style criterion for perpendicular cevians.~deep_cut~perpendicular cevian lemma
Ratio lemma~In triangle ABC, a cevian AD divides BC in a ratio determined by sines of angles at A.~schooler~trig ratio lemma
Generalized angle bisector theorem~Ratio form for an arbitrary cevian using adjacent side lengths and sine ratios.~rare~generalized bisector ratio
Sine rule chase~Relate lengths in several triangles through common angles and the sine rule.~schooler~sine rule method
Cosine rule bash~Use the cosine rule repeatedly to convert geometric constraints into algebra.~schooler~cosine rule method
Stewart length bash~Stewart's theorem computes a cevian length from side and segment lengths.~schooler~stewart
Median length formula~Apollonius's formula computes a median from the three side lengths.~schooler~apollonius median formula
Angle-chasing diagram reconstruction~Infer hidden cyclic or tangent structure after constructing accurate auxiliary points.~rare~diagram reconstruction
Invert the radius~Choose inversion radius to simplify two circle radii or a tangent length.~deep_cut~inversion radius choice
sqrt(bc) inversion~Inversion of radius sqrt(bc) centered at A swapping B and C in triangle problems.~schooler~sqrt bc inversion
Inversion distance formula~Formula for distances between images under inversion in terms of original distances and powers.~rare~inverse distance formula
Complex unit-circle setup~Place the circumcircle as the unit circle so conjugates of points on it become reciprocal.~schooler~unit circle complex bash
Complex foot formula~Formula for the foot of a perpendicular or chord intersections in unit-circle complex coordinates.~deep_cut~complex foot
Barycentric circle equation~Use the standard circle equation in normalized barycentric coordinates.~deep_cut~bary circle equation
Barycentric perpendicularity test~Direction vectors in barycentrics are perpendicular under the appropriate metric formula.~deep_cut~bary perpendicularity
Trilinear polarity computation~Compute tripolars and perspectors algebraically in trilinear coordinates.~deep_cut~trilinear computation
Moving-point parameterization~Parameterize a line or circle locus and verify a projective relation by polynomial degree.~rare~parametrize moving point
Tethered moving points~Use linked moving points and check fixed projective dependencies at a few positions.~deep_cut~tethered points
Projective geometry finiteness check~A projective identity follows after checking sufficiently many distinct positions.~deep_cut~projective degree argument
Analytic geometry brute force~Assign coordinates and clear denominators until the desired incidence is polynomial algebra.~schooler~analytic bash
Vector rotation operator~Encode rotations by multiplication with a vector or complex rotation factor.~rare~rotation operator
Complex spiral center formula~Formula for the center of a spiral similarity carrying one complex segment to another.~deep_cut~complex spiral similarity
Real locus interpolation~Infer a geometric identity by checking that an analytic expression vanishes on enough configurations.~deep_cut~locus interpolation
'''
entries=[]; seen=set()
for line in R.strip().splitlines():
 parts=line.split('~'); c,d,t,a=parts
 if c in seen: print('internal duplicate',c)
 seen.add(c); entries.append(row(c,d,t,a))
json.dump(entries,open(OUT/'culture-configurations.json','w'),ensure_ascii=False,indent=2)
print('wrote',len(entries))
