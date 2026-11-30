#!/usr/bin/env python3
"""Build culture-* olympiad-contest answer files from the harvested sources in this folder.

The lists are hand-curated against the saved sources; the generated details are deliberately
conservative rather than embellished. Sources are either the exact official site or one of the
harvested list pages.
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4]/'scripts'))
import bank

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[3]
OUT=REPO/'data/bank/answers/olympiad-contest'
OUT.mkdir(parents=True, exist_ok=True)
WIKI_LIST='https://en.wikipedia.org/wiki/List_of_mathematics_competitions'
WIKI_REGIONAL='https://en.wikipedia.org/wiki/List_of_United_States_regional_mathematics_competitions'
IMO_COUNTRIES='https://www.imo-official.org/countries.aspx'
PROMYS_LINKS='https://promys.org/resources/math-links/'
MATHCAMP_LINKS='https://www.mathcamp.org/math/online_math_resources/'

def e(canonical, detail, aliases=None, tier='deep_cut', source=''):
    return {'canonical':canonical,'tier':tier,'detail':detail,'aliases':aliases or [],'source':source}

def ndetail(country):
    return f'National mathematical olympiad of {country}, used in its mathematics-olympiad selection system.'

# Verified international, multinational and widely known contests/programs not already in the base bank.
international = [
 e('International Mathematical Modeling Challenge','International team mathematical-modelling contest for secondary-school students.',['IM2C','IMMC'],'rare','https://www.immchallenge.org/'),
 e('Mathematical Contest in Modeling','COMAP\'s international undergraduate team contest in mathematical modelling.',['MCM','comap mcm'],'schooler','https://www.comap.com/contests/mcm-icm'),
 e('Interdisciplinary Contest in Modeling','COMAP\'s undergraduate interdisciplinary sibling contest to the MCM.',['ICM','comap icm'],'rare','https://www.comap.com/contests/mcm-icm'),
 e('High School Mathematical Contest in Modeling','COMAP\'s team modelling contest for high-school students.',['HiMCM','high school mcm'],'schooler','https://www.comap.com/contests/himcm-midmcm'),
 e('MathWorks Math Modeling Challenge','SIAM\'s internet-based high-school modelling contest, formerly the Moody\'s Mega Math Challenge.',['M3 Challenge','moodys mega math','mega math challenge'],'schooler','https://m3challenge.siam.org/'),
 e('International Tournament of Young Mathematicians','International team tournament in which students present and defend research-style solutions.',['ITYM'],'rare','https://www.itym.org/'),
 e('International Olympiad of Metropolises','Team olympiad for large-city delegations, including a mathematics round.',['IOM metropolises','olympiad of metropolises'],'rare','https://www.olympiad.ru/en/'),
 e('BRICS+ International Olympiad in Mathematics','International mathematics olympiad associated with the BRICS+ countries.',['BRICS math olympiad'],'deep_cut','https://en.wikipedia.org/wiki/BRICS%2B_International_Olympiad_in_Mathematics'),
 e('Formula of Unity Olympiad','International Russian correspondence olympiad formally called Formula of Unity / The Third Millennium.',['formula of unity','foto olympiad','third millennium olympiad'],'rare','https://www.formulo.org/en/'),
 e('Mathematical Holiday','Russian team oral mathematics tournament, also translated as Mathematical Festival.',['mathematical festival'],'deep_cut','https://olimpiada.ru/en/activity/72'),
 e('Mediterranean Mathematics Competition','Proof olympiad for countries around the Mediterranean.',['MMC mediterranean'],'rare',WIKI_LIST),
 e('Mediterranean Youth Mathematical Championship','Team mathematics championship for students from Mediterranean countries.',['MYMC'],'deep_cut','https://www.mathematica.gr/forum/viewtopic.php?f=82&t=57049'),
 e('Centroamerican and Caribbean Mathematical Olympiad','Regional olympiad for Central American and Caribbean countries.',['OMCC','central american and caribbean mo'],'schooler','https://en.wikipedia.org/wiki/Centroamerican_and_Caribbean_Mathematical_Olympiad'),
 e('Asia International Mathematical Olympiad','Asia-wide olympiad organised by the Hong Kong Mathematical Olympiad Association.',['AIMO'],'deep_cut',WIKI_LIST),
 e('South East Asian Mathematics Competition','Team-and-individual mathematics competition for schools in South-East Asia.',['SEAMC'],'rare',WIKI_LIST),
 e('North East Asian Mathematics Competition','Regional mathematics competition for schools in North-East Asia.',['NEAMC'],'deep_cut',WIKI_LIST),
 e('Southeast Asian Mathematical Olympiad','Asia-Pacific olympiad papers written by Terry Chew and administered internationally.',['SEAMO'],'deep_cut','https://seamo-official.org/'),
 e('Singapore and Asian Schools Math Olympiad','Large Asia-Pacific multiple-round school mathematics olympiad founded in 2006.',['SASMO'],'deep_cut','https://sasmo.sg/'),
 e('World Mathematics Invitational','Taiwan-based international K-12 mathematics invitational with English and Chinese papers.',['WMI'],'deep_cut','https://wminv.org/'),
 e('SUPERTMATIK Mental Math International Competition','Worldwide mental-arithmetic competition for grades 1 through 9.',['supertmatik'],'deep_cut',WIKI_LIST),
 e('Championnat International de Jeux Mathématiques et Logiques','International mathematical and logical games championship centred on the French-speaking world.',['CIJML','international mathematical games championship'],'deep_cut',WIKI_LIST),
 e('Mental Calculation World Cup','International contest for elite mental calculators.',['mental math world cup'],'deep_cut','https://en.wikipedia.org/wiki/Mental_Calculation_World_Cup'),
 e('Integration Bee','Timed integral-calculus bee run at MIT and many other universities.',['integration bee competition'],'schooler','https://en.wikipedia.org/wiki/Integration_Bee'),
 e('Purple Comet! Math Meet','Free international online team contest for middle- and high-school students.',['purple comet','pcmm'],'schooler','https://purplecomet.org/'),
 e('Girls\' Adventures in Math','Team mathematics competition for girls, run in person and online.',['GAIM','girls adventures in math'],'deep_cut','https://www.girlsadventuresinmath.com/'),
 e('Hong Kong Mathematical High Achievers Selection Contest','Hong Kong selection contest for younger high-achieving students in Forms 1-3.',['HKMHASC'],'deep_cut',WIKI_LIST),
 e('Pui Ching Invitational Mathematics Competition','Hong Kong invitational school mathematics competition hosted by Pui Ching.',['PCIMC'],'deep_cut',WIKI_LIST),
 e('Primary Mathematics World Contest','International primary-school team mathematics contest based in Hong Kong.',['PMWC'],'deep_cut',WIKI_LIST),
 e('Kangaroo Math Thailand','Thailand\'s national round of the international Mathematical Kangaroo.',['math kangaroo thailand'],'deep_cut','https://www.mathkangaroo.in.th/'),
 e('Australian Intermediate Mathematics Olympiad','Australian Maths Trust olympiad for younger students in the Challenge and Enrichment pathway.',['AIMO australia'],'rare','https://amt.edu.au/'),
 e('Mathematics Challenge for Young Australians','Australian Maths Trust multi-stage challenge and enrichment program ending in olympiad problems.',['MCYA'],'deep_cut','https://amt.edu.au/'),
 e('Australian Mathematics Competition','Mass-participation Australian Maths Trust multiple-choice competition.',['AMC australia','australian amc'],'rare','https://amt.edu.au/'),
 e('Noetic Learning Math Contest','Semiannual elementary and middle-school problem-solving contest in the US and Canada.',['noetic math contest'],'deep_cut',WIKI_LIST),
 e('Pi Math Contest','US mathematics contest with elementary, middle-school and high-school divisions.',['pimc'],'deep_cut','https://pimathcontest.com/'),
 e('iTest','Former American online mathematics competition aimed at high-school problem solvers.',['the itest'],'deep_cut',WIKI_LIST),
 e('Math-O-Vision','Former US video-based applied-mathematics competition for high-school students.',['mathovision'],'deep_cut',WIKI_LIST),
 e('AMATYC Mathematics Contest','American Mathematical Association of Two-Year Colleges student mathematics contest.',['amatyc math contest'],'deep_cut','https://amatyc.org/page/student-math-league'),
 e('Mu Alpha Theta National Convention Contest','Contest program of the US high-school mathematics honor society Mu Alpha Theta.',['mu alpha theta contest','mao national convention'],'deep_cut','https://mao-west.org/'),
 e('AMC 8','The American Mathematics Competition for middle-school students, formerly the AJHSME.',['american mathematics contest 8','amc8'],'schooler','https://maa.org/student-programs/amc-8/'),
 e('American High School Mathematics Examination','The historical precursor of AMC 12, replaced by the modern AMC series.',['AHSME'],'deep_cut','https://maa.org/student-programs/amc-1012/'),
 e('American Junior High School Mathematics Examination','The historical precursor of the AMC 8.',['AJHSME'],'deep_cut','https://maa.org/student-programs/amc-8/'),
 e('Math League','Long-running US contest series for grades 4-12, with state and regional leagues.',['mathleague.com contests'],'schooler','https://www.mathleague.com'),
 e('Mathematical Olympiads for Elementary and Middle Schools','US elementary and middle-school problem-solving olympiad series.',['MOEMS'],'schooler','https://moems.org/'),
 e('Mandelbrot Competition','American high-school contest historically run in national and regional formats.',['mandelbrot'],'rare','https://en.wikipedia.org/wiki/Mandelbrot_Competition'),
 e('Caribou Mathematics Competition','International online mathematics contest series offered in several languages.',['caribou contest'],'deep_cut','https://cariboutests.com/'),
 e('Continental Mathematics League','US school mathematics league running grade-level contest meets.',['CML'],'deep_cut','https://continentalmathematicsleague.com/'),
 e('East African Mathematical Olympiad','Regional mathematical olympiad for East African countries, first held in 2023.',['EAMO'],'rare','https://www.africaeuropecoremath.org/programmes/mathematics-competitions/'),
 e("Pan American Girls' Mathematical Olympiad","Pan-American olympiad for girls' national delegations.",['PAGMO','olimpiada panamericana femenil'],'rare','https://en.wikipedia.org/wiki/Pan_American_Girls%27_Mathematical_Olympiad'),
 e('World Mathematics Team Championship','International team mathematics championship for school students.',['WMTC'],'deep_cut','https://wmtc-online.com/'),
 e('Ontario Mathematics Olympiad','Annual mathematics olympiad for students in Ontario.',['OMO Ontario'],'deep_cut','https://en.wikipedia.org/wiki/Ontario_Mathematics_Olympiad'),
 e('Olimpíada de Matemática do Grande ABC','Regional Brazilian mathematical olympiad in the Grande ABC area.',['grande abc math olympiad'],'krillion','https://en.wikipedia.org/wiki/Olimp%C3%ADada_de_Matem%C3%A1tica_do_Grande_ABC'),
]

# Exact national olympiads, national rounds, and major national training-contest stages.
# Most are deep cuts by design; the canonical name is the real official or commonly used English/native name.
national = [
 e('Olimpíada Matemática Argentina',ndetail('Argentina'),['OMA','Argentine Mathematical Olympiad'],'rare','http://www.oma.org.ar/'),
 e('Olimpiada Kombëtare e Matematikës',ndetail('Albania'),['OKM','Albanian Mathematical Olympiad'],'deep_cut','https://www.ama.org.al/olympiads/'),
 e('Olimpiada Matematike Kosovë-Shqipëri','Albanian/Kosovar regional olympiad for students in Albanian-speaking areas.',['EMO Kosove Shqiperi'],'krillion','https://www.ama.org.al/olympiads/'),
 e('Österreichische Mathematik-Olympiade',ndetail('Austria'),['Austrian Mathematical Olympiad','OeMO Austria'],'rare','https://www.oemo.at'),
 e('Bangladesh Mathematical Olympiad',ndetail('Bangladesh'),['BdMO','Jatiyo Gonit Utshob'],'schooler','http://www.matholympiad.org.bd/'),
 e('Vlaamse Wiskunde Olympiade','Belgium\'s Dutch-language olympiad, selecting three of Belgium\'s IMO students.',['VWO','Flemish Mathematical Olympiad'],'rare','https://www.vwo.be/'),
 e('Olympiade Mathématique Belge','Belgium\'s French-language mathematical olympiad.',['OMB','Belgian Mathematical Olympiad'],'rare','https://www.vwo.be/vwo/belgianmatholympiads'),
 e('Olimpíada Brasileira de Matemática',ndetail('Brazil'),['OBM','Brazilian Mathematical Olympiad'],'schooler','http://www.obm.org.br/'),
 e('Olimpíada Brasileira de Matemática das Escolas Públicas','Brazil\'s enormous national olympiad for public-school students.',['OBMEP'],'rare','http://www.obmep.org.br/'),
 e('Olimpiada Matemática Boliviana',ndetail('Bolivia'),['Bolivian Mathematical Olympiad','OMAT Bolivia'],'deep_cut','https://www.omatbol.org'),
 e('Canadian Open Mathematics Challenge','Canada\'s open national contest and principal gateway to the Canadian Mathematical Olympiad.',['COMC'],'schooler','https://cms.math.ca/competitions/comc/'),
 e('Canadian Junior Mathematical Olympiad','Canada\'s proof olympiad for younger students.',['CJMO'],'rare','https://cms.math.ca/competitions/cmo/'),
 e('Euclid Contest','University of Waterloo CEMC written contest for senior secondary students.',['euclid mathematics contest','cemc euclid'],'schooler','https://cemc.uwaterloo.ca/contests/euclid.html'),
 e('Pascal Contest','University of Waterloo CEMC contest for grade 9 students.',['cemc pascal'],'deep_cut','https://cemc.uwaterloo.ca/contests/pcf.html'),
 e('Cayley Contest','University of Waterloo CEMC contest for grade 10 students.',['cemc cayley'],'deep_cut','https://cemc.uwaterloo.ca/contests/pcf.html'),
 e('Fermat Contest','University of Waterloo CEMC contest for grade 11 students.',['cemc fermat'],'deep_cut','https://cemc.uwaterloo.ca/contests/pcf.html'),
 e('Fryer Contest','University of Waterloo CEMC full-solution contest for grade 9 students.',['cemc fryer'],'deep_cut','https://cemc.uwaterloo.ca/contests/fgh.html'),
 e('Galois Contest','University of Waterloo CEMC full-solution contest for grade 10 students.',['cemc galois'],'deep_cut','https://cemc.uwaterloo.ca/contests/fgh.html'),
 e('Hypatia Contest','University of Waterloo CEMC full-solution contest for grade 11 students.',['cemc hypatia'],'deep_cut','https://cemc.uwaterloo.ca/contests/fgh.html'),
 e('Gauss Contest','University of Waterloo CEMC contest for grade 7 and 8 students.',['cemc gauss'],'deep_cut','https://cemc.uwaterloo.ca/contests/gauss.html'),
 e('Canadian Team Mathematics Contest','University of Waterloo team mathematics contest for secondary schools.',['CTMC'],'deep_cut','https://cemc.uwaterloo.ca/contests/ctmc.html'),
 e('Canadian Mathematical Gray Jay Competition','Canadian Mathematical Society multiple-choice competition for younger students.',['CMGC','gray jay competition'],'deep_cut','https://cms.math.ca/competitions/cmgc/'),
 e('Chinese Mathematical Olympiad','China\'s national proof olympiad and IMO-selection contest.',['china cmo','chinese mo'],'schooler','https://en.wikipedia.org/wiki/Chinese_Mathematical_Olympiad'),
 e('National High School Mathematics Competition','China\'s first-stage national high-school contest leading into the Chinese Mathematical Olympiad.',['chinese national high school math competition','nhsmc'],'rare','https://en.wikipedia.org/wiki/International_Mathematical_Olympiad_selection_process'),
 e('China Western Mathematical Olympiad','Chinese invitational olympiad originally created to encourage western-region participation.',['CWMO'],'deep_cut','https://artofproblemsolving.com/community/c3152_china_western_mathematical_olympiad'),
 e('China Southeast Mathematical Olympiad','Chinese regional invitational mathematical olympiad.',['CSMO','china south east mo'],'deep_cut','https://artofproblemsolving.com/community/c3151_china_southeast_mathematical_olympiad'),
 e('Croatian Mathematical Olympiad',ndetail('Croatia'),['Hrvatska matematička olimpijada','HMO'],'rare','http://www.matematika.hr/index.php/natjecanja/'),
 e('Cyprus Mathematical Olympiad',ndetail('Cyprus'),['Pancyprian Mathematics Competition'],'deep_cut','http://www.cms.org.cy'),
 e('Matematická olympiáda',ndetail('the Czech Republic'),['Czech Mathematical Olympiad'],'rare','http://www.matematickaolympiada.cz/'),
 e('Georg Mohr-Konkurrencen','Denmark\'s national mathematics competition named for geometer Georg Mohr.',['Georg Mohr Competition','Danish Math Competition'],'rare','http://www.georgmohr.dk/'),
 e('Eesti matemaatikaolümpiaad',ndetail('Estonia'),['Estonian Mathematical Olympiad'],'deep_cut','http://www.math.olympiaadid.ut.ee/'),
 e('Matematiikan olympialaiset',ndetail('Finland'),['Finnish Mathematical Olympiad'],'deep_cut','http://matematiikkakilpailut.fi/'),
 e('Olympiades académiques de mathématiques','France\'s academic mathematics olympiads for upper-secondary students.',['French Academic Mathematics Olympiad'],'deep_cut','https://www.education.gouv.fr/les-olympiades-de-mathematiques-3296'),
 e('Bundeswettbewerb Mathematik','Germany\'s multi-round federal mathematics competition.',['German Federal Mathematics Competition','BWM'],'rare','https://www.mathe-wettbewerbe.de/bundeswettbewerb-mathematik'),
 e('Mathematik-Olympiade Germany','Germany\'s long-running multi-round mathematical olympiad tradition.',['German Mathematical Olympiad'],'deep_cut','https://www.mathematik-olympiaden.de/'),
 e('Hellenic Mathematical Olympiad',ndetail('Greece'),['Greek Mathematical Olympiad'],'deep_cut','http://www.hms.gr'),
 e('National Secondary School Academic Competition in Mathematics','Hungary\'s national academic subject competition in mathematics.',['OKTV mathematics','Hungarian National Mathematics Competition'],'rare',WIKI_LIST),
 e('György Hajós Mathematics Competition','Hungarian university-level mathematics competition named after György Hajós.',['Hajos competition'],'deep_cut','https://www.wikidata.org/wiki/Q124038614'),
 e('Indian Olympiad Qualifier in Mathematics','India\'s first-stage national olympiad qualifier in mathematics.',['IOQM','PRMO'],'schooler','https://olympiads.hbcse.tifr.res.in/'),
 e('Regional Mathematical Olympiad','India\'s regional proof contest between IOQM and the INMO.',['RMO'],'schooler','https://en.wikipedia.org/wiki/Regional_Mathematical_Olympiad'),
 e('Olimpiade Sains Nasional','Indonesia\'s National Science Olympiad, whose mathematics branch feeds international selection.',['OSN Matematika','Indonesian National Science Olympiad'],'rare',WIKI_LIST),
 e('Irish Mathematical Olympiad',ndetail('Ireland'),['IrMO'],'rare','https://www.irmo.ie'),
 e('Gillis Olympiad','Israeli mathematical olympiad run at the Weizmann Institute of Science.',['Gillis competition'],'deep_cut','http://www.weizmann.ac.il/zemed/gillis'),
 e('Grossman Math Olympiad','Israeli mathematical olympiad run at the Technion.',['Grossman olympiad'],'deep_cut','https://en.wikipedia.org/wiki/International_Mathematical_Olympiad_selection_process'),
 e('Italian Mathematical Olympiad',ndetail('Italy'),['Olimpiadi Italiane della Matematica','Italy MO'],'rare','http://olimpiadi.dm.unibo.it/'),
 e('Archimedean Games','The multiple-choice first round of the Italian Mathematical Olympiad system.',['Giochi di Archimede','Archimedes games'],'deep_cut','http://olimpiadi.dm.unibo.it/'),
 e('Japan Mathematical Olympiad',ndetail('Japan'),['japan mo','jmo japan'],'rare','http://www.imojp.org'),
 e('Junior Japan Mathematical Olympiad','Japan\'s mathematical olympiad for middle-school students.',['JJMO'],'deep_cut','http://www.imojp.org'),
 e('Kosovar Mathematical Olympiad',ndetail('Kosovo'),['OMK'],'deep_cut','http://www.kms-ks.org'),
 e('Latvian Mathematical Olympiad',ndetail('Latvia'),['Latvian MO'],'deep_cut','http://nms.lu.lv'),
 e('Matematikos olimpiados',ndetail('Lithuania'),['Lithuanian Mathematical Olympiad'],'deep_cut','https://mif.vu.lt/matematikos-olimpiados/'),
 e('Olimpiada Mexicana de Matemáticas',ndetail('Mexico'),['Mexican Mathematical Olympiad','OMM'],'schooler','http://www.ommenlinea.org'),
 e('New Zealand Mathematical Olympiad',ndetail('New Zealand'),['NZMO'],'rare','https://www.mathsolympiad.org.nz'),
 e('Niels Henrik Abels Matematikkonkurranse','Norway\'s national mathematics competition, commonly called the Abel Competition.',['Abel Competition','Norwegian Math Competition'],'rare','https://www.abelkonkurransen.no'),
 e('Philippine Mathematical Olympiad',ndetail('the Philippines'),['PMO'],'schooler','https://pmo.ph'),
 e('Polish Junior Mathematical Olympiad','Poland\'s mathematical olympiad for primary-school students.',['polish junior mo'],'deep_cut','https://www.wikidata.org/wiki/Q11797998'),
 e('Olimpíadas Portuguesas da Matemática',ndetail('Portugal'),['OPM','Portuguese Mathematical Olympiad'],'rare','http://www.spm.pt/olimpiadas'),
 e('Romanian National Mathematical Olympiad',ndetail('Romania'),['Olimpiada Națională de Matematică','romanian mo'],'rare','http://rms.unibuc.ro'),
 e('South African Mathematics Olympiad',ndetail('South Africa'),['SAMO'],'rare','http://www.samf.ac.za'),
 e('Olimpiada Matemática Española',ndetail('Spain'),['OME','Spanish Mathematical Olympiad'],'rare','https://www.rsme.es/olimpiada-matematica-espanola'),
 e('Skolornas matematiktävling','Sweden\'s Schools\' Mathematics Competition, its national secondary-school contest.',['Swedish Schools Mathematics Competition'],'deep_cut','http://www.mattetavling.se'),
 e('Swiss Mathematical Olympiad',ndetail('Switzerland'),['SMO Switzerland','Mathematical Olympiad Switzerland'],'rare','https://mathematical.olympiad.ch/en/'),
 e('POSN Mathematical Olympiad','Thailand\'s Promotion of Academic Olympiad mathematics selection pathway.',['Thailand POSN','Thai Mathematical Olympiad'],'deep_cut','https://www.posn.or.th/'),
 e('TÜBİTAK Mathematics Olympiad','Turkey\'s national mathematics olympiad administered within the TÜBİTAK science olympiads.',['Turkish Mathematical Olympiad','TUBITAK olympiad'],'rare','https://bilimolimpiyatlari.tubitak.gov.tr/'),
 e('Ukrainian Mathematical Olympiad',ndetail('Ukraine'),['Ukraine MO'],'rare','http://matholymp.com.ua/'),
 e('Senior Mathematical Challenge','UKMT\'s national multiple-choice challenge for senior secondary students.',['SMC','ukmt smc'],'schooler','https://www.ukmt.org.uk/competitions/solo/senior-mathematical-challenge'),
 e('Intermediate Mathematical Challenge','UKMT\'s national multiple-choice challenge for intermediate-age students.',['ukmt imc'],'schooler','https://www.ukmt.org.uk/competitions/solo/intermediate-mathematical-challenge'),
 e('Junior Mathematical Challenge','UKMT\'s national multiple-choice challenge for younger students.',['JMC','ukmt jmc'],'rare','https://www.ukmt.org.uk/competitions/solo/junior-mathematical-challenge'),
 e('Junior Mathematical Olympiad UK','UKMT\'s proof olympiad following the Junior Mathematical Challenge.',['uk jmo'],'rare','https://www.ukmt.org.uk/competitions/solo/junior-mathematical-olympiad'),
 e('Junior Kangaroo','UKMT follow-on multiple-choice contest for high scorers in the Junior Mathematical Challenge.',['ukmt junior kangaroo'],'deep_cut','https://www.ukmt.org.uk/'),
 e('Grey Kangaroo','UKMT follow-on contest for high scorers in the Intermediate Mathematical Challenge.',['ukmt grey kangaroo'],'deep_cut','https://www.ukmt.org.uk/'),
 e('Pink Kangaroo','UKMT follow-on contest for high scorers in the Intermediate Mathematical Challenge.',['ukmt pink kangaroo'],'deep_cut','https://www.ukmt.org.uk/'),
 e('Olimpiadas Colombianas de Matemáticas',ndetail('Colombia'),['Colombian Mathematical Olympiad','OCM'],'rare','http://oc.uan.edu.co'),
 e('Olimpiada de Matemática de Chile',ndetail('Chile'),['Chilean Mathematical Olympiad','ONM Chile'],'deep_cut','https://www.olimpiadadematematica.cl/'),
 e('IMONST','Malaysia\'s International Math Olympiad National Selection Test, the gateway to its IMO training camps.',['International Math Olympiad National Selection Test'],'deep_cut','https://imo-malaysia.org/'),
 e('Olimpiadas Costarricenses de Matemáticas',ndetail('Costa Rica'),['OLCOMA','Costa Rican Mathematical Olympiad'],'deep_cut','http://olcoma.ac.cr/'),
 e('Olimpíada Panameña de Matemática',ndetail('Panama'),['Panamanian Mathematical Olympiad'],'deep_cut','http://www.opm.org.pa/'),
 e('Olimpiadas Matemáticas de Puerto Rico',ndetail('Puerto Rico'),['Puerto Rico Mathematical Olympiad','OMPR'],'deep_cut','http://om.pr'),
 e('Olimpiada Nacional Escolar de Matemática','Peru\'s national school mathematical olympiad.',['ONEM','Peruvian Mathematical Olympiad'],'deep_cut','https://es.wikipedia.org/wiki/Olimpiada_Nacional_Escolar_de_Matem%C3%A1tica'),
 e('Sri Lanka Mathematical Olympiad',ndetail('Sri Lanka'),['SLMO'],'deep_cut','http://www.slmathsolympiad.org/'),
 e('Mongolian Mathematical Olympiad',ndetail('Mongolia'),['MMO Mongolia'],'deep_cut','http://www.mmo.mn'),
 e('Namibian Mathematics Olympiad',ndetail('Namibia'),['NMO Namibia'],'deep_cut','https://nmo.ncrst.na/'),
 e('Venezuelan Mathematical Olympiad',ndetail('Venezuela'),['Olimpíada Matemática Venezolana'],'deep_cut','https://www.acmven.org'),
 e('Kì thi Học sinh giỏi Quốc gia môn Toán','Vietnam\'s national scholastic competition in mathematics, used for international-team selection.',['Vietnamese National Mathematics Competition','HSGQG math'],'deep_cut',WIKI_LIST),
 e('Kapek Kenya Mathematical Olympiad','Kenya\'s annual secondary-school olympiad selecting teams for the IMO and PAMO.',['KKMO','Kenya Mathematical Olympiad'],'deep_cut','http://kkmo-official.com'),
 e('Cameroon Mathematical Olympiad',ndetail('Cameroon'),['Olympiad Cameroun'],'deep_cut','https://olympiad.cm/'),
 e('Rwanda Mathematics Competition','Rwanda\'s nationwide mathematics competition feeding olympiad training and selection.',['RMC Rwanda'],'deep_cut','https://www.africaeuropecoremath.org/programmes/mathematics-competitions/'),
 e('Uganda Mathematical Olympiad',ndetail('Uganda'),['Uganda MO'],'deep_cut','https://ums.ug/'),
]

# Summer schools and training programs recommended by PROMYS/Mathcamp or already established olympiad institutions.
programs = [
 e('PROMYS Europe','European branch of the PROMYS number-theory summer program at Oxford.',['promys oxford'],'rare','https://www.promys-europe.org'),
 e('PROMYS India','Indian branch of the PROMYS summer number-theory program.',['promys in india'],'rare','https://promys.org/programs/promys-india/'),
 e('PROMYS Italia','Italian branch of the PROMYS mathematics program.',['promys italy'],'deep_cut','https://promysitalia.math.unipd.it/'),
 e('PROMYS for Teachers','PROMYS\'s summer mathematics program for secondary-school teachers.',['pft'],'deep_cut','https://promys.org/programs/for-teachers/'),
 e('PROMYS Pathways','PROMYS outreach program for Boston-area students.',['promys pathways'],'deep_cut','https://promys.org/programs/pathways/'),
 e('MathILy','Five-week residential summer mathematics program for talented high-school students.',['mathily'],'schooler','http://www.mathily.org/'),
 e('MathILy-Er','MathILy variant for students not yet ready for the main MathILy program.',['mathily er'],'rare','http://www.mathily.org/'),
 e('MathILy-EST','MathILy program for exceptional younger students.',['mathily est'],'deep_cut','http://www.mathily.org/'),
 e('MathPath','Residential summer mathematics camp for students ages 11-14.',['mathpath camp'],'schooler','https://www.mathpath.org/'),
 e('Mathroots','MIT\'s summer program for mathematically talented students from underrepresented backgrounds.',['mit mathroots','√mathroots'],'rare','https://mathroots.mit.edu/'),
 e('G2 Math Program','Girls Together mathematics program for high-school students.',['g2 girls together'],'deep_cut','https://www.g2mathprogram.org/'),
 e('SigmaCamp','Math-and-science residential camp for students ages 12-16.',['sigma camp'],'rare','https://sigmacamp.org/'),
 e('SigmaCamp Next','SigmaCamp program for students ages 14-17.',['sigma next'],'deep_cut','https://sigmacamp.org/'),
 e('Texas Honors Summer Math Camp','Mathworks residential summer mathematics camp at Texas State University.',['HSSC','mathworks hsmc'],'rare','https://www.txst.edu/mathworks/mathworks-camps/hsmc.html'),
 e('PZMC Number Theory Camp','PZ Math Camp, a selective number-theory summer camp.',['PZMC','pz math camp'],'rare','https://pzmath.com/pzmc/'),
 e('National Math Camps','Network of mathematics camps for students ages 11-14.',['nmc camps'],'deep_cut','https://nationalmathcamps.org/'),
 e('Math In the Mountains','Montana summer mathematics camp for ages 10-14.',['mim math camp'],'deep_cut','https://www.mathmountains.org/'),
 e('Math Circles of Chicago Summer Camps','Chicago math-circle summer camp programs.',['mc2 summer camps'],'deep_cut','https://www.mathcirclesofchicago.org/programs'),
 e('Bridge to Enter Advanced Mathematics','BEAM\'s mathematics enrichment pathway, including summer programs for students.',['BEAM'],'rare','https://www.beammath.org/'),
 e('AGAM Nebraska Cryptography Camp','University of Nebraska mathematics and cryptography camp.',['AGAM'],'deep_cut','http://www.math.unl.edu/programs/agam/'),
 e('All Girls/All Math','University of Nebraska-Lincoln summer mathematics camp for girls.',['AGAM all girls all math'],'deep_cut','https://math.unl.edu/agam'),
 e('Prove it! Math Academy','Former Colorado State summer academy focused on proof writing.',['prove it math academy'],'deep_cut','https://www.math.colostate.edu/~mbudge/prove-it-math-academy/'),
 e('Williams College Math Camp','Small summer mathematics camp at Williams College.',['WCMC'],'deep_cut','https://math.williams.edu/wcmc/'),
 e('Young Scholars Program in Discrete Mathematics','Rutgers summer program introducing high-school students to discrete mathematics.',['YSPDM'],'deep_cut','https://dimacs.rutgers.edu/archive/ysp/'),
 e('C&! Campersand','Albuquerque mathematics camp blending serious mathematics with camp culture.',['campersand'],'krillion','https://www.campersand.org/'),
 e('Maths Beyond Limits','Polish international mathematics camp for talented secondary-school students.',['MBL'],'rare','https://mathsbeyondlimits.eu/'),
 e('MathZoom','Summer mathematics camp and contest-preparation program founded by olympiad coaches.',['math zoom'],'deep_cut','https://www.mathzoom.org/'),
 e('IDEA MATH','US contest-training program and summer camp founded by Zuming Feng.',['ideamath'],'rare','https://ideamath.org/'),
 e('AlphaStar Summer Math Camp','Contest-mathematics summer camp run by AlphaStar Academy.',['alphastar camp'],'deep_cut','https://alphastar.academy/'),
 e('Areteem Summer Camp','Contest-mathematics summer camp run by Areteem Institute.',['areteem camp'],'deep_cut','https://areteem.org/summer-camps/'),
 e('CTY Mathematics','Johns Hopkins Center for Talented Youth mathematics courses and residential programs.',['cty'],'schooler','https://cty.jhu.edu/'),
 e('MIT PRIMES-USA','MIT\'s year-round research and mentoring program for advanced high-school mathematicians.',['primes usa'],'rare','https://math.mit.edu/research/highschool/primes/'),
 e('Mathworks Junior Summer Math Camp','Texas State Mathworks camp for younger students.',['JSMC'],'deep_cut','https://www.txst.edu/mathworks/mathworks-camps/jsmc.html'),
]

# US regional contests harvested from the saved Wikipedia wikitext. Hand-cleaned: generic sub-round
# entries (January Regional etc.) and organizers rather than contests are omitted.
regionals = {
'Alabama':['Alabama Statewide High School Mathematics Contest','Virgil Grissom High School Math Tournament','Vestavia Hills High School Math Tournament'],
'Arizona':['Great Plains Math League','AATM State High School Contest'],
'California':['Berkeley Math Tournament','Lawrence Livermore Annual High School Math Challenge','Cal Poly Math Contest','Polya Competition','Bay Area Math Meet','College of Creative Studies Math Competition','LA Math Cup','Math Day at the Beach','Math Field Day for San Diego Middle Schools','Mesa Day Math Contest','Santa Barbara County Math Superbowl','Pomona College Mathematical Talent Search','Redwood Empire Mathematics Tournament','San Diego Math League','San Diego Math Olympiad','Santa Clara University High School Mathematics Contest','Southern California Mathematics Competition','UCSD High School Honors Mathematics Contest'],
'Colorado':['Colorado Mathematics Olympiad'],
'District of Columbia':[],
'Florida':['Florida-Stuyvesant Alumni Mathematics Competition','David Essner Mathematics Competition','Rickards Fall Invitational','FAMAT Regional Competitions','FGCU Math Competition'],
'Georgia':['Central Math Meet','Georgia State Varsity Math Tournament','Valdosta State Middle Grades Mathematics Competition'],
'Illinois':['ICTM Math Contest'],
'Indiana':['IUPUI High School Math Contest','Huntington University Math Competition','Indiana Math League','Rose-Hulman High School Mathematics Contest','Trine University Math Competition'],
'Louisiana':['LSU High School Mathematics Contest'],
'Maine':['Pi-Cone South Math League','Maine Association of Math Leagues Contest'],
'Maryland':['University of Maryland High School Mathematics Competition','Eastern Shore High School Mathematics Competition','Maryland Trig-Star','Maryland Math League','JHU Math Competition','Montgomery Blair Math Tournament'],
'Massachusetts':['Worcester Polytechnic Institute Mathematics Meet','Massachusetts Mathematics Olympiad','Greater Boston Mathematics League','Massachusetts Mathematics League','Southeastern Massachusetts Mathematics League','Southern Massachusetts Conference Mathematics League','Western Massachusetts Mathematics League','Worcester County Mathematics League','Intermediate Math League of Eastern Massachusetts','Lexington Mathematics Tournament','Winchester Mathematics Competition'],
'Michigan':['Lower Michigan Mathematics Competition','Michigan Autumn Take Home','Michigan Mathematics Prize Competition'],
'Minnesota':['St. Cloud State University Math Competition'],
'Missouri':['KCATM Math Contest','Missouri Council of Teachers of Mathematics Math Contest'],
'New Jersey':['West Windsor-Plainsboro Math Tournament'],
'New York':['Nassau County Interscholastic Mathematics League','New York City Interscholastic Mathematics League','New York State Mathematics League','New York Math League','Suffolk County Math Tournament'],
'North Carolina':['Duke Math Meet','North Carolina State High School Math Contest'],
'Ohio':['OCTM State Contest','Ohio Mathematics Invitational Olympiad'],
'Oklahoma':['OSU High School Math Contest'],
'Pennsylvania':['Lehigh University High School Math Contest'],
'Rhode Island':['Rhode Island Math League'],
'South Carolina':['Clemson Calculus Challenge','Coastal Carolina University Math Competition','College of Charleston Math Meet','Florence-Darlington Tech Math Competition','Furman Wylie Mathematics Tournament','Pee-Dee Regional High-School Mathematics Tournament','University of South Carolina High School Math Contest','USC Aiken Math Competition','USC Upstate Math Competition','Wando High Math Tournament'],
'Texas':['Rice Mathematics Tournament','Texas A&M Mathematics Tournament','Texas Academy of Mathematics and Science Tournament'],
'Utah':['Utah Math Olympiad','Utah State Math Contest','Snow College Math Contest','Intermountain Math Competition'],
'Virginia':['Christopher Newport Regional High School Mathematics Contest'],
'Washington':['Washington State Math Championship','Northwest Math Championship','Math is Cool Championships','Math is Cool Masters','Mount Rainier Mathematics Invitational','Washington State Mu Alpha Theta Contest','Knights of Pi Math Tournament','Interlake Invitational Math Contest','WSMA Math Bowl'],
'Wisconsin':['Wisconsin Mathematics Engineering and Science Talent Search'],
'West Virginia':['West Virginia State Math Field Day'],
}
alias_override={
 'Alabama Statewide High School Mathematics Contest':['alabama statewide math contest'],
 'College of Creative Studies Math Competition':['CCS math competition'],
 'Santa Barbara County Math Superbowl':['SB math superbowl'],
 'Pomona College Mathematical Talent Search':['pomona talent search'],
 'Redwood Empire Mathematics Tournament':['redwood empire tournament'],
 'Southern California Mathematics Competition':['socal math competition'],
 'Florida-Stuyvesant Alumni Mathematics Competition':['florida-stuyvesant math'],
 'David Essner Mathematics Competition':['essner competition'],
 'Huntington University Math Competition':['huntington math competition'],
 'Trine University Math Competition':['trine math competition'],
 'Maine Association of Math Leagues Contest':['MAML contest'],
 'Massachusetts Mathematics Olympiad':['massachusetts mo'],
 'Greater Boston Mathematics League':['GBML'],
 'Worcester County Mathematics League':['WOCOMAL'],
 'Winchester Mathematics Competition':['winchester math comp'],
 'St. Cloud State University Math Competition':['SCSU math competition'],
 'Missouri Council of Teachers of Mathematics Math Contest':['MCTM math contest'],
 'North Carolina State High School Math Contest':['NC state math contest'],
 'Lehigh University High School Math Contest':['lehigh math contest'],
 'Coastal Carolina University Math Competition':['ccu math competition'],
 'Florence-Darlington Tech Math Competition':['fdtc math competition'],
 'Furman Wylie Mathematics Tournament':['wylie math tournament'],
 'Pee-Dee Regional High-School Mathematics Tournament':['pee-dee math tournament'],
 'Christopher Newport Regional High School Mathematics Contest':['cnu math contest'],
 'Mount Rainier Mathematics Invitational':['MRMI'],
 'Washington State Mu Alpha Theta Contest':['washington mao contest'],
 'West Virginia State Math Field Day':['WV math field day'],
 'Virgil Grissom High School Math Tournament':['grissom math tournament'],
 'Vestavia Hills High School Math Tournament':['vestavia math tournament'],
 'Lawrence Livermore Annual High School Math Challenge':['llnl math challenge'],
 'Math Field Day for San Diego Middle Schools':['san diego math field day'],
 'Santa Clara University High School Mathematics Contest':['scu math contest'],
 'UCSD High School Honors Mathematics Contest':['ucsd honors math contest'],
 'Moody\'s Mega Math Challenge':['m3 challenge','mega math'],
 'Rickards Fall Invitational':['rickards invitational'],
 'Georgia State Varsity Math Tournament':['gctm state tournament'],
 'Valdosta State Middle Grades Mathematics Competition':['vsu middle grades math'],
 'Rose-Hulman High School Mathematics Contest':['rose-hulman math contest'],
 'LSU High School Mathematics Contest':['lsu math contest'],
 'University of Maryland High School Mathematics Competition':['umd math competition'],
 'Eastern Shore High School Mathematics Competition':['eastern shore math competition'],
 'Montgomery Blair Math Tournament':['MBMT','blair math tournament'],
 'Worcester Polytechnic Institute Mathematics Meet':['WPI math meet'],
 'Southeastern Massachusetts Mathematics League':['SEML math league'],
 'Southern Massachusetts Conference Mathematics League':['smcml'],
 'Western Massachusetts Mathematics League':['wmml'],
 'Intermediate Math League of Eastern Massachusetts':['imlem'],
 'Lower Michigan Mathematics Competition':['LMMC'],
 'Michigan Mathematics Prize Competition':['MMPC'],
 'West Windsor-Plainsboro Math Tournament':['WWPMT'],
 'Nassau County Interscholastic Mathematics League':['NCIML'],
 'New York City Interscholastic Mathematics League':['NYCIML'],
 'New York State Mathematics League':['NYSML'],
 'Ohio Mathematics Invitational Olympiad':['OHMIO'],
 'University of South Carolina High School Math Contest':['usc math contest'],
 'Texas Academy of Mathematics and Science Tournament':['TAMS tournament'],
 'Washington State Math Championship':['WSMC'],
 'Knights of Pi Math Tournament':['KPMT'],
 'Interlake Invitational Math Contest':['I2MC'],
 'Wisconsin Mathematics Engineering and Science Talent Search':['wisconsin talent search'],
}
krillional_regional={'Pi-Cone South Math League','College of Creative Studies Math Competition','Mesa Day Math Contest','Pomona College Mathematical Talent Search','Florida-Stuyvesant Alumni Mathematics Competition','Florence-Darlington Tech Math Competition','Math is Cool Masters','Pi-Cone South Math League'}
rare_regional={'Berkeley Math Tournament','Michigan Mathematics Prize Competition','New York State Mathematics League','Utah Math Olympiad','Duke Math Meet','Rice Mathematics Tournament','Massachusetts Mathematics Olympiad','Colorado Mathematics Olympiad','Rhode Island Math League'}
regional_entries=[]
for state,names in regionals.items():
    for name in names:
        short=name
        det=f'Regional mathematics competition associated with {state}, as listed in the US regional contest directory.'
        tier='rare' if name in rare_regional else ('krillion' if name in krillional_regional else 'deep_cut')
        aliases=alias_override.get(name,[])
        regional_entries.append(e(name,det,aliases,tier,WIKI_REGIONAL))

# Additional exact contest names from the main Wikipedia list not covered above.
extra_wiki = [
 e('Concours général','France\'s elite national academic competition, including a mathematics paper.',['concours general mathematiques'],'deep_cut',WIKI_LIST),
 e('National Mathematics Talent Contests','Indian talent-search examinations in mathematics.',['NMTC India'],'deep_cut',WIKI_LIST),
 e('Moi National Mathematics Contest','Kenyan national mathematics contest hosted by Mang\'u High School.',['moi math contest','kenya moi contest'],'deep_cut',WIKI_LIST),
 e('Cowbellpedia','Nigerian sponsored mathematics competition for students aged roughly eight to eighteen.',['cowbellpedia math competition'],'deep_cut',WIKI_LIST),
 e('KFUPM Mathematics Olympiad','Saudi mathematical olympiad organized by King Fahd University of Petroleum and Minerals.',['kfupm mo'],'deep_cut',WIKI_LIST),
 e('UCT Mathematics Competition','University of Cape Town mathematics competition for Western Cape school students.',['University of Cape Town Math Competition'],'deep_cut',WIKI_LIST),
 e('Liga Matemática','Spanish mathematics competition organized by the National Association of Mathematics Students.',['liga matematica'],'deep_cut',WIKI_LIST),
 e('Metrobank-MTAP-DepEd Math Challenge','Long-running nationwide school mathematics challenge in the Philippines.',['MTAP math challenge'],'deep_cut','https://en.wikipedia.org/wiki/Metrobank-MTAP-DepEd_Math_Challenge'),
 e('Icelandic Junior College Mathematics Competition','Icelandic secondary-school mathematics competition.',['Stærðfræðikeppni Framhaldsskólanema'],'deep_cut','https://en.wikipedia.org/wiki/Icelandic_Junior_College_Mathematics_Competition'),
]

all_entries=international+national+programs+regional_entries+extra_wiki

# Fill in a few short informal forms that are needed for the 25-second typing constraint.
short_aliases={
 'Olympiades académiques de mathématiques':['olympiades de maths'],
 'Icelandic Junior College Mathematics Competition':['iceland jc math competition'],
}
for x in all_entries:
    if x['canonical'] in short_aliases:
        x['aliases']=list(dict.fromkeys(x.get('aliases',[])+short_aliases[x['canonical']]))
# Dedup within ourselves by normal/loose canonical keys, keeping first.
seen={}; dedup=[]; dup=[]
for x in all_entries:
    keys=bank.keys_of(x['canonical'])
    if any(k in seen for k in keys):
        dup.append((x['canonical'],next(seen[k] for k in keys if k in seen)))
    else:
        dedup.append(x)
        for k in keys: seen[k]=x['canonical']
if dup:
    print('internal duplicates dropped:')
    for a,b in dup: print(' ',a,'==',b)

# canonical collision detector against baseline is only informative here; check_bank does the authoritative merge.
baseline=json.load(open(REPO/'data/bank/raw/culture/baseline_prompts.json'))['olympiad-contest']['answers']
owners={}
for a in baseline:
    for form in [a['canonical']]+a.get('aliases',[]):
        for k in bank.keys_of(form): owners.setdefault(k,a['canonical'])
kept=[]; skipped=[]
for x in dedup:
    hit=next((owners[k] for k in bank.keys_of(x['canonical']) if k in owners),None)
    if hit: skipped.append((x['canonical'],hit))
    else: kept.append(x)
print('candidates',len(all_entries),'dedup',len(dedup),'baseline collisions skipped',len(skipped),'kept',len(kept))
for a,b in skipped: print(' baseline skip',a,'==',b)
# write in thematic files
sets=[('culture-international.json',international),('culture-national.json',national),('culture-programs.json',programs),('culture-us-regional.json',regional_entries),('culture-wiki-extra.json',extra_wiki)]
keptkeys={k for x in kept for k in bank.keys_of(x['canonical'])}
for fname,data in sets:
    out=[]
    # use same internal/ baseline logic per entry
    locseen={}
    for x in data:
        if x not in dedup: continue
        keys=bank.keys_of(x['canonical'])
        if any(k in owners for k in keys): continue
        out.append(x)
    with open(OUT/fname,'w',encoding='utf8') as f: json.dump(out,f,ensure_ascii=False,indent=2)
    print(fname,len(out))
