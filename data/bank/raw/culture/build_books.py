#!/usr/bin/env python3
"""Build culture expansion for olympiad-book-author from saved resource pages plus hand-curation."""
import json,re,html,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'scripts'))
import bank
ROOT=Path(__file__).resolve().parent; REPO=ROOT.parents[3]
OUT=REPO/'data/bank/answers/olympiad-book-author'; OUT.mkdir(parents=True,exist_ok=True)
SHOP='https://www.awesomemath.org/shop/'
YZ='https://yufeizhao.com/olympiad/'
EC='https://web.evanchen.cc/olympiad.html'
AOPS='AoPS Olympiad books list'
GEN='standard olympiad bibliography'

def e(c,d,a=None,t='deep_cut',s=GEN): return {'canonical':c,'tier':t,'detail':d,'aliases':a or [],'source':s}
def book(c,kind,authors='',a=None,t='deep_cut',s=GEN):
 d=kind+((' by '+authors) if authors else '')+'.'
 return e(c,d,a,t,s)
def person(c,d,a=None,t='deep_cut',s='author bibliography'):
 if a is None: a=[c.split()[-1]]
 return e(c,d,a,t,s)

# Harvest the visible product names from the saved AwesomeMath shop page. These are all real XYZ/
# AwesomeMath books or compilation volumes. Details are deliberately generic and inferred only from the title.
shophtml=(ROOT/'awesomemath_shop.html').read_text(errors='ignore')
vals=[]
for m in re.finditer(r'<h3[^>]*class=["\'][^"\']*woocommerce-loop-product__title[^"\']*["\'][^>]*>(.*?)</h3>',shophtml,re.S|re.I):
 t=html.unescape(re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',m.group(1)))).strip()
 if t and len(t)<100 and t not in vals: vals.append(t)
def subj(t):
 l=t.lower()
 if 'reflections' in l: return 'Mathematical Reflections compilation volume'
 if 'geometr' in l or 'angle' in l or 'polygon' in l: return 'Olympiad geometry book'
 if 'trigonometr' in l: return 'Olympiad trigonometry problem book'
 if 'number theory' in l: return 'Olympiad number-theory problem book'
 if 'combinator' in l: return 'Olympiad combinatorics problem book'
 if 'inequalit' in l: return 'Olympiad inequalities problem book'
 if 'algebra' in l or 'polynomial' in l or 'exponent' in l or 'logarithm' in l: return 'Olympiad algebra problem book'
 if 'functional equations' in l: return 'Functional-equations olympiad book'
 if 'olympiad' in l or 'competition' in l or 'purple comet' in l or 'awesomemath' in l: return 'Mathematics-competition problem collection'
 if 'mathletes' in l: return 'Contest-training textbook for younger students'
 if 'induction' in l: return 'Book on mathematical induction for competition students'
 if 'calculus' in l: return 'Competition-oriented calculus book'
 return 'Mathematics-competition book'
shop_entries=[]
for t in vals:
 if 'Show Details' in t: continue
 aliases=[]
 core=re.split(r' [–—:] ',t)[0].strip()
 if len(t)>32:
  m=re.search(r'\((\d{4})[-–](\d{4})\)',t)
  if 'Mathematical Reflections' in t:
   aliases=['MR '+m.group(1)[-2:]+'-'+m.group(2)[-2:] if m else 'MR compilation']
  elif 'Admission Tests' in t:
   aliases=['AMSP tests '+m.group(1)+'-'+m.group(2)[-2:] if m else 'AMSP admission tests']
  elif len(core)<=32 and core!=t and not core.startswith('Mathematical Reflections'):
   aliases=[core]
  else:
   words=t.replace('–',' ').replace(':',' ').replace('+',' ').split(); short=''
   for w in words:
    if len((short+' '+w).strip())>31: break
    short=(short+' '+w).strip()
   if short and short!=t: aliases=[short]
 tier='rare' if re.match(r'(10[5-9]|11[0-8]|Lemmas|Straight|Number Theory:)',t) else 'deep_cut'
 shop_entries.append(e(t,subj(t)+' in the AwesomeMath/XYZ Press catalog.',aliases,tier,SHOP))

# Other widely used olympiad books, problem collections and textbooks. Authors are given only when certain.
other_books=[
('Straight from the Book','advanced olympiad problem book','Titu Andreescu and Gabriel Dospinescu',['sftb'],'schooler'),
('The USSR Olympiad Problem Book','classic Soviet olympiad problem book','D. O. Shklarsky, N. N. Chentzov and I. M. Yaglom',['ussr olympiad book'],'schooler'),
('Leningrad Mathematical Olympiads 1987-1991','English translation of Leningrad olympiad problems','Dmitry Fomin and Alexey Kirichenko',['leningrad olympiads'],'rare'),
('Moscow Mathematical Olympiads','collection of Moscow olympiad problems','Roman Fedorov, Alexei Belov and Ivan Ivashko',['moscow olympiads book'],'rare'),
('International Mathematical Olympiads 1959-1977','IMO problem compilation edited by Murray Klamkin','Murray Klamkin',['imo 1959-1977'],'rare'),
('International Mathematical Olympiads 1978-1985','IMO problem compilation with supplementary problems','Murray Klamkin',['imo 1978-1985'],'deep_cut'),
('International Mathematical Olympiads 1986-1999','IMO problem compilation','Murray Klamkin',['imo 1986-1999'],'deep_cut'),
('Mathematical Miniatures','short problem-solving essays','Svetoslav Savchev and Titu Andreescu',['miniatures'],'rare'),
('Solving Mathematical Problems','problem-solving book','Terence Tao',['tao solving mathematical problems'],'schooler'),
('Thinking Mathematically','problem-solving process book','John Mason, Leone Burton and Kaye Stacey',[],'rare'),
('Problems in Mathematics','problem book with hints and solutions','V. V. Prasolov',['prasolov problems in mathematics'],'rare'),
('Problems in Plane and Solid Geometry','massive geometry problem book','V. V. Prasolov',['prasolov geometry'],'schooler'),
('Geometry of Conics','projective geometry of conics for olympiad students','A. V. Akopyan and A. A. Zaslavsky',['akopyan zaslavsky conics'],'schooler'),
('Geometry','geometry textbook in the Gelfand school tradition','I. M. Gelfand and Tatiana Alekseyevskaya',['gelfand geometry'],'rare'),
("Kiselev's Geometry",'classical Russian geometry textbook adapted into English','A. P. Kiselev',['kiselev geometry'],'rare'),
('Mathematics via Problems: Part 1','problem-based translation of the Russian mathematical-school tradition','Mikhail Skopenkov and Alexey Zaslavsky',['mathematics via problems 1'],'deep_cut'),
('Mathematics via Problems: Part 2: Geometry','problem-based geometry book','Alexey Zaslavsky and Mikhail Skopenkov',['mvp geometry','mathematics via problems geometry'],'rare'),
('Mathematics via Problems: Part 3','problem-based mathematics book','Alexey Zaslavsky and Mikhail Skopenkov',['mathematics via problems 3'],'deep_cut'),
('Geometric Transformations I','first volume of Yaglom\'s geometric-transformations series','I. M. Yaglom',['yaglom transformations i'],'deep_cut'),
('Geometric Transformations II','second volume of Yaglom\'s geometric-transformations series','I. M. Yaglom',['yaglom transformations ii'],'deep_cut'),
('Geometric Transformations III','third volume of Yaglom\'s geometric-transformations series','I. M. Yaglom',['yaglom transformations iii'],'deep_cut'),
('Geometric Transformations IV','fourth volume of Yaglom\'s geometric-transformations series','I. M. Yaglom',['yaglom transformations iv'],'deep_cut'),
('Challenging Problems in Algebra','algebra problem book for strong students','Alfred Posamentier and Charles Salkind',['posamentier algebra'],'rare'),
('Episodes in Nineteenth and Twentieth Century Euclidean Geometry','elegant geometry essays','Ross Honsberger',['honsberger episodes'],'rare'),
('Japanese Temple Geometry Problems','sangaku geometry problem collection','Hidetoshi Fukagawa and Dan Pedoe',['sangaku problems'],'deep_cut'),
('An Introduction to Inequalities','classic introduction to inequalities','Richard Bellman and Edwin Beckenbach',['bellman beckenbach inequalities'],'rare'),
('Analytic Inequalities','comprehensive inequalities reference','D. S. Mitrinović',['mitrinovic inequalities'],'deep_cut'),
('The Cauchy-Schwarz Master Class','masterclass in Cauchy-Schwarz and related inequalities','J. Michael Steele',['cauchy schwarz masterclass'],'schooler'),
('Basics of Olympiad Inequalities','free olympiad inequalities text','Samin Riasat',['riasat inequalities'],'schooler'),
('Old and New Inequalities','inequalities problem book','Titu Andreescu, Vasile Cirtoaje, Gabriel Dospinescu and Mircea Lascu',['old new inequalities'],'rare'),
('Old and New Inequalities Volume 2','second inequalities problem collection','Vasile Cirtoaje and Vo Quoc Ba Can',['old new inequalities 2'],'deep_cut'),
('Geometric Inequalities','classic geometric-inequalities reference','O. Bottema and others',['bottema geometric inequalities'],'rare'),
('Recent Advances in Geometric Inequalities','encyclopedic geometric-inequalities reference','D. S. Mitrinović, J. E. Pečarić and V. Volenec',['recent geometric inequalities','mitrinovic geometric inequalities'],'deep_cut'),
('Secrets in Inequalities Volume 1','first volume of Pham Kim Hung\'s inequalities work','Pham Kim Hung',['pham kim hung inequalities'],'rare'),
('Secrets in Inequalities Volume 2','second volume of Pham Kim Hung\'s inequalities work','Pham Kim Hung',['pham hung volume 2'],'deep_cut'),
('Inequalities: Theorems, Techniques and Selected Problems','olympiad inequalities text','Zdravko Cvetkovski',['cvetkovski inequalities'],'rare'),
('Number Theory for Mathematical Contests','free number-theory text for contests','David A. Santos',['david santos number theory'],'rare'),
('Olympiad Number Theory Through Challenging Problems','free introductory olympiad number-theory text','Justin Stevens',['justin stevens nt'],'schooler'),
('Modern Olympiad Number Theory','free olympiad number-theory book','Aditya Khurmi',['mont'],'schooler'),
('An Introduction to Diophantine Equations','olympiad Diophantine-equations book','Titu Andreescu, Dorin Andrica and Ion Cucurezeanu',['diophantine equations andreescu'],'schooler'),
("Pell's Equation","problem-oriented book on Pell equations","Edward J. Barbeau",['pell equation barbeau'],'rare'),
('250 Problems in Elementary Number Theory','classical number-theory problem collection','Wacław Sierpiński',['sierpinski 250 problems'],'schooler'),
('An Introduction to the Theory of Numbers','classical number-theory textbook','Ivan Niven, Herbert Zuckerman and Hugh Montgomery',['niven zuckerman'],'rare'),
('The Theory of Numbers: A Text and Source Book of Problems','number-theory text and problem source','Andrew Adler and John Coury',['adler coury numbers'],'deep_cut'),
('Problem-Solving Methods in Combinatorics','olympiad combinatorics textbook','Pablo Soberón',['soberon combinatorics'],'schooler'),
('Enumerative Combinatorics Through Guided Discovery','guided combinatorics text','Kenneth Bogart',['bogart combinatorics'],'rare'),
('Combinatorial Problems and Exercises','advanced combinatorics problem book','László Lovász',['lovasz problems exercises'],'deep_cut'),
('Combinatorics: Topics, Techniques, Algorithms','broad combinatorics textbook','Peter J. Cameron',['cameron combinatorics'],'rare'),
('A Course in Combinatorics','advanced combinatorics textbook','J. H. van Lint and R. M. Wilson',['van lint wilson'],'deep_cut'),
('Generatingfunctionology','generating-functions textbook','Herbert S. Wilf',['gfology'],'rare'),
('Linear Algebra Methods in Combinatorics','classic linear-algebra combinatorics monograph','László Babai and Péter Frankl',['babai frankl'],'rare'),
('Graphs: An Introduction','olympiad-oriented graph-theory book','Radu Bumbăcea',['bumbracea graphs'],'deep_cut'),
('Counting: The Art of Enumerative Combinatorics','combinatorics textbook with problem-solving emphasis','George E. Martin',['martin counting'],'deep_cut'),
('Principles and Techniques in Combinatorics','combinatorics textbook','Chen Chuan-Chong and Koh Khee-Meng',['chen koh combinatorics'],'rare'),
('Polynomials','problem-oriented polynomial book','Edward J. Barbeau',['barbeau polynomials'],'schooler'),
('Functional Equations and How to Solve Them','olympiad functional-equations book','Christopher G. Small',['small functional equations'],'schooler'),
('Functional Equations','olympiad functional-equations textbook','B. J. Venkatachala',['venkatachala functional equations'],'schooler'),
('Topics in Functional Equations','XYZ Press functional-equations book','Titu Andreescu, Iurie Boreico, Oleg Mushkarov and Nikolai Nikolov',['tfe'],'schooler'),
('A Guide to Functional Equations in Math Olympiads','functional-equations olympiad guide','Amir Hossein Parvardi',['parvardi functional equations'],'rare'),
('The William Lowell Putnam Mathematical Competition 1985-2000','Putnam problems and solutions','Kiran Kedlaya, Bjorn Poonen and Ravi Vakil',['kedlaya poonen vakil'],'schooler'),
('The William Lowell Putnam Mathematical Competition 1938-1964','early Putnam problems and solutions','A. M. Gleason, R. E. Greenwood and L. M. Kelly',['putnam 1938-1964'],'deep_cut'),
('A Path to Combinatorics for Undergraduates','undergraduate combinatorics problem book','Titu Andreescu and Zuming Feng',['path to combinatorics'],'rare'),
('Mathematical Olympiads 1998-1999','contest problems and solutions compilation','Titu Andreescu and Zuming Feng',['math olympiads 1998-1999'],'deep_cut'),
('Mathematical Olympiads 1999-2000','contest problems and solutions compilation','Titu Andreescu and Zuming Feng',['math olympiads 1999-2000'],'deep_cut'),
('Mathematical Olympiads 2000-2001','contest problems and solutions compilation','Titu Andreescu, Zuming Feng and George Lee Jr.',['math olympiads 2000-2001'],'deep_cut'),
('USA and International Mathematical Olympiads 2001','olympiad problem compilation','Titu Andreescu and Zuming Feng',['usa imo 2001'],'deep_cut'),
('USA and International Mathematical Olympiads 2002','olympiad problem compilation','Titu Andreescu and Zuming Feng',['usa imo 2002'],'deep_cut'),
('USA and International Mathematical Olympiads 2003','olympiad problem compilation','Titu Andreescu and Zuming Feng',['usa imo 2003'],'deep_cut'),
('USA and International Mathematical Olympiads 2004','olympiad problem compilation','Titu Andreescu and Zuming Feng',['usa imo 2004'],'deep_cut'),
('USA and International Mathematical Olympiads 2005','olympiad problem compilation','Titu Andreescu and Zuming Feng',['usa imo 2005'],'deep_cut'),
('The Geometry of Numbers','geometry-of-numbers introduction','C. D. Olds, Anneli Lax and Giuliana Davidoff',['geometry of numbers book'],'deep_cut'),
('Complex Numbers and Geometry','complex-number methods in geometry','Liang-shin Hahn',['hahn complex geometry'],'deep_cut'),
('Numbers and Geometry','accessible mathematics book connecting algebra and geometry','John Stillwell',['stillwell numbers geometry'],'deep_cut'),
]
book_entries=[book(c,k,a0,a,t) for c,k,a0,a,t in other_books]

# Handouts, notes and free articles from Zhao, Chen, MOP/OTIS culture and the wider canon.
handouts_data=[
('Cyclic Quadrilaterals—The Big Picture','Yufei Zhao geometry handout on complete cyclic quadrilaterals and Miquel structure',['cyclic quads big picture'],'schooler',YZ),
('Three Lemmas in Geometry','Yufei Zhao handout on three useful olympiad geometry lemmas',['three geometry lemmas'],'schooler',YZ),
('Lemmas in Euclidean Geometry','Yufei Zhao collection of recurring Euclidean-geometry configurations',['zhao geometry lemmas'],'schooler',YZ),
('Integer Polynomials','Yufei Zhao MOP handout on integer-valued and integer polynomials',['zhao integer polynomials'],'rare',YZ),
('Inequalities by Yufei Zhao','Yufei Zhao Canadian-training handout on olympiad inequalities',['yufei zhao inequalities'],'rare',YZ),
('Polynomials by Yufei Zhao','Yufei Zhao advanced polynomials handout for Canadian training',['zhao polynomials'],'rare',YZ),
('Determinants: Evaluation and Manipulation','Yufei Zhao Putnam linear-algebra handout',['determinants handout'],'deep_cut',YZ),
('Linear Algebra Tricks for the Putnam','Yufei Zhao handout on linear-algebra methods',['putnam linear algebra'],'rare',YZ),
('Bijections','Yufei Zhao combinatorics handout on bijective proofs',['zhao bijections'],'schooler',YZ),
('Algebraic Techniques in Combinatorics','Yufei Zhao black-group handout on algebraic combinatorics',['algebraic combinatorics zhao'],'rare',YZ),
('Tiling','Yufei Zhao MOP handout on tiling and coloring arguments',['zhao tiling'],'rare',YZ),
('Counting in Two Ways','Yufei Zhao double-counting handout',['double counting zhao'],'schooler',YZ),
('Power of a Point','Yufei Zhao geometry handout on power of a point',['pop handout'],'schooler',YZ),
('Circles by Yufei Zhao','Yufei Zhao olympiad geometry handout on circles',['zhao circles'],'rare',YZ),
('Similarity by Yufei Zhao','Yufei Zhao geometry handout on similarity',['zhao similarity'],'deep_cut',YZ),
('a^n ± 1','Yufei Zhao exponent-lifting and orders handout',['exponent lifting','an plus minus 1'],'rare',YZ),
('Modular Arithmetic by Yufei Zhao','Yufei Zhao modular-arithmetic handout covering orders and residue classes',['zhao modular arithmetic'],'rare',YZ),
('Probabilistic Method Notes','Yufei Zhao notes on the probabilistic method',['zhao probabilistic method'],'rare','https://yufeizhao.com/pm/probmethod_notes.pdf'),
('Introduction to Functional Equations','Evan Chen introductory functional-equations handout',['func eq intro'],'schooler',EC),
('Monsters','Evan Chen handout on pathological functional equations',['evan chen monsters'],'schooler',EC),
('Lagrange Multipliers Done Correctly','Evan Chen handout on rigorous Lagrange-multiplier solutions',['lm done correctly'],'rare',EC),
('Olympiad Inequalities','Evan Chen handout on standard inequality strategies',['evan chen inequalities'],'schooler',EC),
("SOS: A Dumbass's Perspective",'Evan Chen handout explaining the SOS inequality method',['sos dumbass'],'rare',EC),
('Summation','Evan Chen handout on sums, products and generating functions',['evan chen summation'],'rare',EC),
('Expected Uses of Probability','Evan Chen probabilistic-method article inspired by Po-Shen Loh',['expected probability'],'rare',EC),
('A Guessing Game: Mixtilinear Incircles','Evan Chen handout exploring the mixtilinear-incircle configuration',['mixt geoguessr'],'schooler',EC),
('Barycentric Coordinates in Olympiad Geometry','Evan Chen\'s canonical barycentric-coordinates handout',['bary handout'],'schooler',EC),
('Bashing Geometry with Complex Numbers','Evan Chen complex-bash geometry handout',['complex bash handout'],'schooler',EC),
('Constructing Diagrams','Evan Chen handout on drawing useful olympiad geometry diagrams',['constructions evan chen'],'rare',EC),
('Curves of Degree Greater Than 2','Evan Chen lecture on Chasles and Cayley-Bacharach in geometry',['cubics handout'],'deep_cut',EC),
('How to Use Directed Angles','Evan Chen note on directed-angle bookkeeping',['directed angles handout'],'schooler',EC),
('Lemmas in AoPS Geometry','Evan Chen humorous catalog of AoPS geometry slang and configurations',['geo slang handout'],'rare',EC),
('The Incenter/Excenter Lemma','Evan Chen problem collection around Fact 5',['fact 5 handout'],'schooler',EC),
('Writing Olympiad Geometry Problems','Evan Chen article on composing olympiad geometry problems',['writing oly geo'],'deep_cut',EC),
('Orders Modulo a Prime','Evan Chen handout on orders, primitive roots and cyclotomic polynomials',['orpr'],'schooler',EC),
('The Chinese Remainder Theorem','Evan Chen number-theory handout on CRT',['crt handout'],'rare',EC),
('Unofficial Syllabus for Math Olympiads','Evan Chen topic-syllabus handout for new olympiad students',['oly syllabus'],'schooler',EC),
('From the Author\'s Side','Evan Chen note on writing olympiad problems',['problem writing evan chen'],'deep_cut',EC),
('Intro to Proofs for the Morbidly Curious','Evan Chen long introduction to mathematical proof',['natural proof'],'rare',EC),
('USAMO 2014 Contest Analysis','Evan Chen solution-analysis journal for USAMO 2014',['usamo 2014 analysis'],'deep_cut',EC),
('Olympiad Inequalities by Thomas Mildorf','Thomas Mildorf\'s widely used inequalities handout',['mildorf oly inequalities'],'schooler','https://www.math.cmu.edu/~ploh/docs/math/mop2008/inequalities.pdf'),
('A<B','Kiran Kedlaya\'s classic inequalities handout',['a less than b kedlaya'],'schooler','https://www.math.cmu.edu/~ploh/docs/math/mop2002/ineq.pdf'),
('Inversion on the Fly','Olympiad handout on inversion technique',['inversion handout'],'rare','Awesome-Math-Olympiad repository'),
('The Method of Moving Points','Advanced handout introducing moving-points projective geometry',['moving points handout'],'schooler','Awesome-Math-Olympiad repository'),
('The Method of Animation','Handout on the animation/moving-points method',['animation method handout'],'deep_cut','AoPS geometry handout'),
('Polar Duality in Olympiad Geometry','Mathematical Reflections article on poles, polars and reciprocation',['polar duality handout'],'deep_cut','https://www.awesomemath.org/wp-pdf-files/math-reflections/mr-2020-03/mr_3_2020_polar_duality.pdf'),
('Desargues Involution Theorem','Handout on Desargues\' involution theorem and applications',['dit handout'],'rare','AoPS geometry handout'),
('Linearity of Power of a Point','Handout on LinPOP and linearity in circle powers',['linpop handout'],'rare','Olympiad geometry handout'),
('A Factoring Lemma','Number-theory handout on a useful polynomial factoring lemma',['factoring lemma handout'],'deep_cut','Awesome-Math-Olympiad repository'),
('Lifting the Exponent Lemma','Handout on LTE valuations in olympiad number theory',['lte handout'],'schooler','AoPS LTE handout'),
('Cyclotomic Polynomials in Number Theory','Handout on cyclotomic polynomials in olympiad problems',['cyclotomic handout'],'rare','AoPS cyclotomic handout'),
('A Taste of Analytic Number Theory','Olympiad-oriented introduction to analytic number-theory ideas',['analytic nt handout'],'deep_cut','https://www.cmi.ac.in/~ayannath/olympiad-analytic-nt.pdf'),
('Algorithms','Cody Johnson handout on algorithmic methods in combinatorics',['cody johnson algorithms'],'deep_cut','https://people.bath.ac.uk/masgcs/algorithms.pdf'),
('Stronger Mixing Variables Method','Inequalities handout on mixing variables',['mixing variables handout'],'deep_cut','AoPS inequality handout'),
('Inequalities, A Brief Approach','Concise olympiad inequalities handout',['inequalities brief approach'],'deep_cut','AoPS inequality handout'),
('Geometry by Alexander Remorov','Alexander Remorov\'s widely circulated olympiad geometry notes',['remorov geometry'],'schooler','Olympiad geometry notes'),
('Olympiad Combinatorics Chapters','Pranav A. Sriram\'s chapter-by-chapter combinatorics text circulated online',['pranav combinatorics chapters'],'schooler','Olympiad Combinatorics'),
('Mathematical Excalibur','Hong Kong olympiad journal/newsletter with problem columns',['math excalibur'],'rare','https://www.math.hkust.edu.hk/excalibur/excalibur.htm'),
('Gazeta Matematică','Romanian mathematics magazine central to Romanian olympiad culture',['gazeta matematica'],'deep_cut','Romanian mathematical journal'),
('Mathematics Competitions','Journal of the World Federation of National Mathematics Competitions',['wfnmc journal'],'deep_cut','https://www.wfnmc.org/'),
('Journal of Classical Geometry','Free online journal devoted to classical Euclidean geometry',['jcg'],'deep_cut','Journal of Classical Geometry'),
('Parabola','Australian mathematics enrichment magazine for school students',['parabola magazine'],'deep_cut','https://www.parabola.unsw.edu.au/'),
('Delta','Polish mathematics, physics and astronomy magazine with a strong problem tradition',['delta magazine'],'krillion','Delta magazine'),
('Function','Former Australian school-mathematics journal published at Monash University',['function journal'],'krillion','Function mathematics journal'),
]
handout_entries=[e(c,d,a,t,s) for c,d,a,t,s in handouts_data]

# Authors/expositors (not already primary entries in the base bank). Short forms are surnames.
people_data=[
('George Pólya','Author of How to Solve It and founder of modern problem-solving pedagogy',['polya'],'schooler'),
('Arthur Engel','Author of Problem-Solving Strategies',['engel'],'schooler'),
('Paul Zeitz','Author of The Art and Craft of Problem Solving',['zeitz'],'schooler'),
('Terence Tao','Fields medalist whose early book Solving Mathematical Problems is contest canon',['tao'],'rare'),
('Răzvan Gelca','Coauthor of Putnam and Beyond and Mathematical Olympiad Challenges',['gelca'],'schooler'),
('Loren Larson','Author of Problem-Solving Through Problems',['larson'],'rare'),
('Zuming Feng','USA IMO coach and prolific coauthor of olympiad problem books',['feng'],'schooler'),
('Gabriel Dospinescu','Romanian olympiad problem solver and coauthor of Problems from the Book',['dospinescu'],'rare'),
('Dorin Andrica','Romanian olympiad author and number theorist',['andrica'],'rare'),
('Vasile Cîrtoaje','Romanian inequality specialist and olympiad author',['cirtoaje'],'rare'),
('Mircea Lascu','Romanian olympiad author and inequality specialist',['lascu'],'deep_cut'),
('Pham Kim Hung','Vietnamese author of Secrets in Inequalities',['pham hung'],'rare'),
('Radmila Bulajich Manfrino','Coauthor of Inequalities: A Mathematical Olympiad Approach',['manfrino'],'deep_cut'),
('José Antonio Gómez Ortega','Coauthor of Inequalities: A Mathematical Olympiad Approach',['gomez ortega'],'deep_cut'),
('Rogelio Valdez Delgado','Coauthor of Inequalities: A Mathematical Olympiad Approach',['valdez delgado'],'deep_cut'),
('Zdravko Cvetkovski','Author of an olympiad inequalities text',['cvetkovski'],'deep_cut'),
('Christopher G. Small','Author of Functional Equations and How to Solve Them',['small'],'rare'),
('Edward J. Barbeau','Canadian olympiad author of Pell\'s Equation and Polynomials',['barbeau'],'schooler'),
('Wacław Sierpiński','Polish mathematician whose 250 number-theory problems are olympiad canon',['sierpinski'],'rare'),
('I. M. Yaglom','Soviet author of geometric-transformations and olympiad books',['yaglom'],'rare'),
('D. O. Shklarsky','Coauthor of The USSR Olympiad Problem Book',['shklarsky'],'deep_cut'),
('N. N. Chentzov','Coauthor of The USSR Olympiad Problem Book',['chentzov'],'deep_cut'),
('Dmitry Fomin','Russian olympiad author and coauthor of Leningrad Mathematical Olympiads',['fomin'],'deep_cut'),
('Alexey Kirichenko','Coauthor of Leningrad Mathematical Olympiads',['kirichenko'],'deep_cut'),
('Svetoslav Savchev','Coauthor of Mathematical Miniatures',['savchev'],'deep_cut'),
('Ross Honsberger','MAA problem-book author and expositor of elementary mathematics',['honsberger'],'rare'),
('Alfred Posamentier','Prolific author of school geometry and algebra problem books',['posamentier'],'deep_cut'),
('Charles Salkind','Coauthor of Challenging Problems in Algebra and Geometry',['salkind'],'deep_cut'),
('I. M. Gelfand','Soviet mathematician whose school textbooks shaped problem-solving education',['gelfand'],'rare'),
('A. V. Akopyan','Geometry author, including Geometry of Conics',['akopyan'],'rare'),
('A. A. Zaslavsky','Geometry and problem-book author in the Russian tradition',['zaslavsky'],'deep_cut'),
('Mikhail Skopenkov','Coauthor of Mathematics via Problems',['skopenkov'],'deep_cut'),
('Hidetoshi Fukagawa','Leading expositor of Japanese temple geometry',['fukagawa'],'deep_cut'),
('Dan Pedoe','Geometer and coauthor of Japanese Temple Geometry Problems',['pedoe'],'deep_cut'),
('Pablo Soberón','Author of Problem-Solving Methods in Combinatorics',['soberon'],'rare'),
('Pranav A. Sriram','Author of the circulated Olympiad Combinatorics text',['pranav sriram'],'schooler'),
('Justin Stevens','Author of Olympiad Number Theory Through Challenging Problems',['stevens'],'rare'),
('Samin Riasat','Author of Basics of Olympiad Inequalities',['riasat'],'rare'),
('Amir Hossein Parvardi','Olympiad author and editor, including functional-equations material',['parvardi'],'rare'),
('Masum Bilal','Coauthor of Topics in Number Theory',['masum bilal'],'deep_cut'),
('Navneel Singhal','Author of Lemmas in Olympiad Geometry',['singhal'],'rare'),
('Iurie Boreico','Moldovan olympiad author and functional-equations specialist',['boreico'],'rare'),
('Oleg Mushkarov','Bulgarian olympiad author and coach',['mushkarov'],'deep_cut'),
('Nikolai Nikolov','Bulgarian olympiad author',['nikolov'],'deep_cut'),
('Adrian Andreescu','Olympiad author in the AwesomeMath/XYZ series',['adrian andreescu'],'deep_cut'),
('Vlad Matei','Olympiad author in the AwesomeMath/XYZ series',['matei'],'deep_cut'),
('Elizabeth Reiland','Coauthor of 112 Combinatorial Problems',['reiland'],'deep_cut'),
('Daniel Sitaru','Prolific Romanian problem author and editor',['sitaru'],'deep_cut'),
('Marian Tetiva','Romanian inequalities and olympiad author',['tetiva'],'deep_cut'),
('Radu Bumbăcea','Author of Graphs: An Introduction',['bumbracea'],'deep_cut'),
('Alexander Soifer','Problem-book author and editor associated with mathematical olympiads',['soifer'],'deep_cut'),
('Andy Liu','Canadian problem solver, contest author and mathematical outreach figure',['andy liu'],'deep_cut'),
('Bruce Shawyer','Canadian olympiad and Crux Mathematicorum editor and author',['shawyer'],'deep_cut'),
('David A. Santos','Author of Number Theory for Mathematical Contests',['david santos'],'deep_cut'),
('Naoki Sato','Olympiad problem writer and longtime AoPS/Canadia training figure',['naoki sato'],'deep_cut'),
('Sam Vandervelde','Mathematical-circle leader and olympiad problem author',['vandervelde'],'deep_cut'),
('James Tanton','Mathematical expositor whose problem-solving material is used in circles',['tanton'],'rare'),
('Kenneth Bogart','Author of Enumerative Combinatorics Through Guided Discovery',['bogart'],'deep_cut'),
('Peter J. Cameron','Combinatorics author whose textbook appears in olympiad bibliographies',['cameron'],'deep_cut'),
('Herbert Wilf','Author of generatingfunctionology',['wilf'],'rare'),
('László Babai','Coauthor of Linear Algebra Methods in Combinatorics',['babai'],'deep_cut'),
('Péter Frankl','Coauthor of Linear Algebra Methods in Combinatorics',['frankl'],'deep_cut'),
('Richard Stanley','Author of Enumerative Combinatorics, sometimes used by advanced contestants',['stanley'],'deep_cut'),
('Dušan Djukić','Serbian olympiad author and IMO Compendium contributor',['djukic'],'rare'),
('Vladimir Janković','Serbian olympiad author and IMO Compendium contributor',['jankovic'],'deep_cut'),
('Ivan Matić','Serbian olympiad author and IMO Compendium contributor',['matic'],'deep_cut'),
('Nikola Petrović','Serbian olympiad author and IMO Compendium contributor',['petrovic serbia'],'deep_cut'),
('Michal Rolínek','Olympiad problem author and modern geometry expositor',['rolinek'],'deep_cut'),
('Boris Bukh','Olympiad-trained combinatorialist and author of training material',['bukh'],'deep_cut'),
('Cody Johnson','Olympiad combinatorics handout author',['cody johnson'],'deep_cut'),
('Andrew Lin','OTIS-connected writer of computational olympiad notes',['andrew lin'],'deep_cut'),
('Richard Stanley','Author of Enumerative Combinatorics, sometimes used by advanced contestants',['stanley'],'deep_cut'),
]
people_entries=[]; seenp=set()
for c,d,a,t in people_data:
 if c in seenp: continue
 seenp.add(c); people_entries.append(person(c,d,a,t))

all_entries=shop_entries+book_entries+handout_entries+people_entries
# remove internal exact duplicates and baseline canonical collisions
seen={}; dedup=[]
for x in all_entries:
 keys=bank.keys_of(x['canonical'])
 if not any(k in seen for k in keys):
  dedup.append(x)
  for k in keys: seen[k]=x['canonical']
baseline=json.load(open(REPO/'data/bank/raw/culture/baseline_prompts.json'))['olympiad-book-author']['answers']
owners={}
for a in baseline:
 for f in [a['canonical']]+a.get('aliases',[]):
  for k in bank.keys_of(f): owners.setdefault(k,a['canonical'])
skipped=[]
for x in list(dedup):
 hit=next((owners[k] for k in bank.keys_of(x['canonical']) if k in owners),None)
 if hit: skipped.append((x['canonical'],hit)); dedup.remove(x)
print('candidates',len(all_entries),'baseline collisions',len(skipped),'kept',len(dedup))
for a,b in skipped: print('skip',a,'==',b)
sets=[('culture-awesomemath-books.json',shop_entries),('culture-books.json',book_entries),('culture-handouts.json',handout_entries),('culture-authors.json',people_entries)]
for fname,data in sets:
 out=[x for x in data if x in dedup]
 json.dump(out,open(OUT/fname,'w',encoding='utf8'),ensure_ascii=False,indent=2)
 print(fname,len(out))