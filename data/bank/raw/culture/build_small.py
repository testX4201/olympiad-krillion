#!/usr/bin/env python3
"""Selective additions for naturally small theory prompts."""
import json
from pathlib import Path
REPO=Path(__file__).resolve().parents[3]
def row(c,d,t='deep_cut',a='',src='standard mathematical literature'):
 return {'canonical':c,'tier':t,'detail':d,'aliases':[x for x in a.split(';') if x],'source':src}
sets={
'geo-transformation':[
row('Identity transformation','Transformation leaving every point fixed.','plankton','identity map'),
row('Euclidean isometry','Distance-preserving transformation of Euclidean space.','schooler','isometry;rigid motion'),
row('Direct isometry','Orientation-preserving rigid motion such as a rotation or translation.','rare','orientation preserving isometry'),
row('Opposite isometry','Orientation-reversing rigid motion such as a reflection or glide reflection.','rare','orientation reversing isometry'),
row('Dilation','Scaling from a center or about the origin, often used interchangeably with homothety in algebra.','schooler','scaling transformation;dilatation'),
row('Central projection','Projection through a fixed center from one plane or line onto another.','deep_cut','perspective projection'),
row('Parallel projection','Projection along parallel rays, preserving parallelism and ratios on parallel lines.','deep_cut','affine projection'),
row('Oblique projection','Parallel projection whose rays are not perpendicular to the image plane.','deep_cut',''),
row('Inversion in a sphere','Three-dimensional analogue of circle inversion with respect to a sphere.','deep_cut','spherical inversion;sphere inversion'),
row('Rotoreflection','Three-dimensional improper rotation composed of rotation and reflection in a perpendicular plane.','deep_cut','improper rotation;rotation reflection'),
row('Screw displacement','Three-dimensional rigid motion combining rotation about an axis with translation along it.','deep_cut','screw motion'),
],
'special-quadrilateral':[
row('Dart','Concave kite-shaped quadrilateral, sometimes called a deltoid or arrowhead.','schooler','arrowhead;concave kite'),
row('Oblong','Non-square rectangle; a rectangle with unequal adjacent sides.','rare','non square rectangle'),
row('Crossed rectangle','Self-intersecting quadrilateral formed by crossing the opposite sides of a rectangle ordering.','deep_cut','crossed rect'),
row('Crossed square','Self-intersecting four-sided figure obtained from square vertices in crossing order.','deep_cut','bowtie square'),
row('Crossed trapezoid','Self-intersecting quadrilateral with one pair of opposite sides parallel.','deep_cut','crossed trapezium'),
row('Equidiagonal trapezoid','Trapezoid whose two diagonals have equal length.','rare','equal diagonal trapezoid'),
row('Orthodiagonal trapezoid','Trapezoid whose diagonals are perpendicular.','rare','perpendicular diagonal trapezoid'),
row('Bicentric trapezoid','Trapezoid possessing both an incircle and a circumcircle.','deep_cut','bicentric trapezium'),
],
'geo-bash-method':[
row('Sine rule bash','Convert lengths and ratios among several triangles using the sine rule.','schooler','sine rule;law of sines','standard olympiad geometry'),
row('Cosine rule bash','Convert side lengths and angles into algebra using the cosine rule.','schooler','cosine rule;law of cosines','standard olympiad geometry'),
row('Ceva chase','Turn cevian concurrence or ratios into algebraic products using Ceva.','schooler','ceva method','standard olympiad geometry'),
row('Menelaus chase','Turn collinearity and side ratios into algebraic products using Menelaus.','schooler','menelaus method','standard olympiad geometry'),
row('Stewart bash','Compute cevian lengths and force equations using Stewart\'s theorem.','rare','stewart theorem bash','standard olympiad geometry'),
row('Power-of-a-point bash','Generate algebraic length equations from powers with respect to circles.','schooler','power of a point;pop bash','standard olympiad geometry'),
row('Area bash','Compare or decompose areas algebraically to obtain ratios and incidence relations.','schooler','area method','standard olympiad geometry'),
row('Shoelace formula','Compute polygon areas and collinearity directly from coordinates.','rare','shoelace bash','standard analytic geometry'),
row('Determinant area bash','Use signed determinant expressions for area, collinearity, and concurrence.','deep_cut','determinant bash','standard analytic geometry'),
row('Circle equation bash','Substitute point coordinates into expanded circle equations to force intersections or concurrence.','rare','cartesian circle bash','standard analytic geometry'),
row('Slope bash','Use slopes, perpendicularity, and line equations directly in Cartesian coordinates.','schooler','slope method','standard analytic geometry'),
row('Distance formula bash','Expand distance equations directly after placing the figure in coordinates.','schooler','distance formula','standard analytic geometry'),
row('Dot-product bash','Use vector dot products to encode perpendicularity, lengths, and projections.','rare','dot product method','standard vector geometry'),
row('Trilinear equation bash','Compute with line and conic equations in trilinear coordinates.','deep_cut','trilinear bash','triangle-geometry literature'),
row('Barycentric line interpolation','Parametrize points on lines in normalized barycentric coordinates and compute intersections.','deep_cut','bary interpolation','olympiad barycentric handouts'),
],
'cauchy-fe':[
row('Concave','Jensen concavity of an additive function forces linearity by applying the convexity theorem to its negative.','rare','midpoint concave;jensen concave'),
row('Polynomial growth','A finite polynomial growth bound at infinity prevents the local unboundedness of pathological additive functions.','deep_cut','polynomially bounded'),
row('Finite limit at infinity','A finite limit as x goes to infinity forces the additive function to vanish linearly.','deep_cut','limit exists at infinity'),
row('Finite limit at negative infinity','A finite limit as x goes to negative infinity likewise rules out wild additive behavior.','krillion','limit exists at negative infinity'),
row('Locally integrable','Local Lebesgue integrability implies measurability, and measurable additive functions are linear.','rare','lebesgue integrable on compact intervals'),
row('Borel graph','An additive function whose graph is a Borel subset of the plane cannot be pathological and is linear.','deep_cut','graph is borel'),
row('Continuous outside a countable set','If continuity holds except on a countable set, some continuity point exists and propagation gives continuity everywhere.','deep_cut','continuous except countably many points'),
row('Absolutely continuous on an interval','Absolute continuity on an interval is stronger than continuity there and therefore forces linearity.','rare','absolutely continuous'),
]}
for pid,entries in sets.items():
 out=REPO/'data/bank/answers'/pid; out.mkdir(parents=True,exist_ok=True)
 json.dump(entries,open(out/'culture-selective.json','w'),ensure_ascii=False,indent=2)
 print(pid,len(entries))
