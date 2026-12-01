import { describe, it, expect } from 'vitest';
import { matchAnswer, normalizeText, damerauLevenshtein, parseImoslCode, parseProbCode } from '../matcher';
import type { Prompt, ProblemLookup } from '../types';

function mkPrompt(partial: Partial<Prompt>): Prompt {
  return {
    id: 'test', pack: 'theorems', dailySlot: 'subject_theorem',
    title: 't', scopeNote: 's', placeholder: 'p', matchMode: 'text',
    sourceLabel: 'test', answers: [], ...partial,
  };
}

function ans(canonical: string, tier: Prompt['answers'][number]['tier'], aliases: string[] = []): Prompt['answers'][number] {
  return { id: 'a-' + canonical, canonical, tier, aliases };
}

describe('normalizeText / damerauLevenshtein', () => {
  it('strips diacritics and punctuation', () => {
    expect(normalizeText('Erdős–Mordell Inequality')).toBe('erdos mordell inequality');
    expect(normalizeText('Brașov')).toBe('brasov');
    expect(normalizeText('  Ptolemy’s  Theorem ')).toBe("ptolemy s theorem");
  });
  it('computes edit distance with transposition', () => {
    expect(damerauLevenshtein('abc', 'abc')).toBe(0);
    expect(damerauLevenshtein('abc', 'acb')).toBe(1); // transposition
    expect(damerauLevenshtein('ptolemy', 'ptolmey')).toBe(1);
    expect(damerauLevenshtein('abc', 'xyz')).toBe(3);
  });
});

describe('text mode', () => {
  const prompt = mkPrompt({
    stripSuffixes: ['theorem', 'inequality', "'s"],
    answers: [
      ans("Ptolemy's Theorem", 'too_clever', ['Ptolemy theorem', 'ptolemy']),
      ans('Pythagorean Theorem', 'plankton', ['pythagoras theorem']),
      ans('Hjelmslev\u2019s Theorem', 'krillion', ['hjelmslev theorem']),
    ],
  });

  it('exact canonical and alias', () => {
    expect(matchAnswer(prompt, "Ptolemy's Theorem").status).toBe('accepted');
    expect(matchAnswer(prompt, 'ptolemy').status).toBe('accepted');
    expect(matchAnswer(prompt, 'Pythagoras theorem').status).toBe('accepted');
  });
  it('suffix stripping matches bare name', () => {
    const r = matchAnswer(prompt, 'Ptolemy');
    expect(r.status).toBe('accepted');
  });
  it('typo tolerance dist 1', () => {
    const r = matchAnswer(prompt, 'ptolmey');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.matchKind).toBe('typo');
    expect(matchAnswer(prompt, 'pythagorian').status).toBe('accepted');
  });
  it('hjelmslev (long krillion) typo accepted, short krillion guarded', () => {
    const r = matchAnswer(prompt, 'hjelmslevs');
    expect(['accepted', 'close']).toContain(r.status);
  });
  it('rejections for unrelated input', () => {
    expect(matchAnswer(prompt, 'zqxwv').status).toBe('rejected');
  });
  it('does not autocorrect short surname theorems across different mathematicians (Serre vs Segre)', () => {
    const p = mkPrompt({
      stripSuffixes: ['theorem', 'lemma', 'inequality', "'s"],
      answers: [ans("Segre's Theorem", 'deep_cut', ['segre theorem'])],
    });
    expect(matchAnswer(p, "Serre's theorem").status).not.toBe('accepted');
    expect(matchAnswer(p, 'Serre theorem').status).not.toBe('accepted');
    expect(matchAnswer(p, 'Serre').status).not.toBe('accepted');
    expect(matchAnswer(p, "Segre's theorem").status).toBe('accepted');
  });
});

describe('text mode anti-exploit guardrail', () => {
  const prompt = mkPrompt({
    answers: [ans('xonk', 'krillion', ['xonks']), ans('orz', 'plankton', [])],
  });
  it('short krillion typo -> close not accepted', () => {
    const r = matchAnswer(prompt, 'xonx');
    // xonx -> xonk dist 1, but candLen 4 <= 7 and krillion -> close
    expect(r.status).toBe('close');
  });
  it('exact short krillion accepted', () => {
    expect(matchAnswer(prompt, 'xonk').status).toBe('accepted');
  });
});

describe('symbolic meme answers', () => {
  const prompt = mkPrompt({
    answers: [ans('v|^ and ^|v', 'rare', ['v|^', '^|v']), ans('im -> hi', 'deep_cut', ['im hi', 'hi hungry'])],
  });
  it('raw exact symbolic match', () => {
    expect(matchAnswer(prompt, 'v|^').status).toBe('accepted');
    expect(matchAnswer(prompt, '^|v').status).toBe('accepted');
    expect(matchAnswer(prompt, 'im -> hi').status).toBe('accepted');
  });
});

describe('cauchy-fe style short aliases', () => {
  const prompt = mkPrompt({
    answers: [ans('Continuous at a single point', 'too_clever', ['continuous at 0', 'continuous at a point', 'continuous at one point'])],
  });
  it('alias exact', () => {
    expect(matchAnswer(prompt, 'continuous at 0').status).toBe('accepted');
  });
  it('alias typo tolerated', () => {
    expect(matchAnswer(prompt, 'continous at 0').status).toBe('accepted');
  });
});

describe('person mode', () => {
  const prompt = mkPrompt({
    matchMode: 'person',
    answers: [
      ans('Terence Tao', 'plankton', ['Terry Tao']),
      ans('Zhuo Qun (Alex) Song', 'too_clever', ['Alex Song', 'Zhuo Qun Song']),
      ans('Ngô Bào Châu', 'plankton', []),
    ],
  });
  it('exact full name', () => {
    expect(matchAnswer(prompt, 'Terence Tao').status).toBe('accepted');
  });
  it('typo terrence tao', () => {
    const r = matchAnswer(prompt, 'terrence tao');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.matchKind).toBe('typo');
  });
  it('nickname parenthetical Alex Song', () => {
    expect(matchAnswer(prompt, 'alex song').status).toBe('accepted');
    expect(matchAnswer(prompt, 'Zhuo Qun Song').status).toBe('accepted');
  });
  it('diacritic folding', () => {
    expect(matchAnswer(prompt, 'Ngo Bao Chau').status).toBe('accepted');
  });
  it('last-first order for two-token names', () => {
    expect(matchAnswer(prompt, 'Tao Terence').status).toBe('accepted');
  });
  it('nudges bare surnames to include first name', () => {
    const r = matchAnswer(prompt, 'Tao');
    expect(r.status).toBe('close');
    if (r.status === 'close') expect(r.hint).toMatch(/first name/i);
  });
});

describe('host_year mode', () => {
  const prompt = mkPrompt({
    matchMode: 'host_year',
    answers: [
      { ...ans('Romania 1959', 'plankton', ['1959 Romania', 'Romania 1959', 'ROU 1959', '1959 ROU']), detail: 'x' },
      { ...ans('Australia 2025', 'plankton', ['2025 Australia', 'Australia 2025', 'AUS 2025']), detail: 'y' },
      { ...ans('United Kingdom 2024', 'plankton', ['2024 United Kingdom', '2024 UK', 'UK 2024', 'United Kingdom 2024']), detail: 'z' },
    ],
  });
  it('exact country year orders', () => {
    expect(matchAnswer(prompt, 'Romania 1959').status).toBe('accepted');
    expect(matchAnswer(prompt, '1959 Romania').status).toBe('accepted');
  });
  it('alias form 2024 UK', () => {
    expect(matchAnswer(prompt, '2024 UK').status).toBe('accepted');
  });
  it('typo country accepted', () => {
    const r = matchAnswer(prompt, 'austrailia 2025');
    expect(r.status).toBe('accepted');
  });
  it('missing year rejected', () => {
    const r = matchAnswer(prompt, 'Romania');
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('Romania 1959');
  });
  it('1980 cancelled message', () => {
    const r = matchAnswer(prompt, 'Mongolia 1980');
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('1980');
  });
  it('wrong country for valid year', () => {
    const r = matchAnswer(prompt, 'France 1959');
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('Wrong host country');
  });
});

describe('code parsers', () => {
  it('imosl parsing', () => {
    expect(parseImoslCode('2019 G3')).toEqual({ year: 2019, code: 'G3' });
    expect(parseImoslCode('IMOSL 2019 G3')).toEqual({ year: 2019, code: 'G3' });
    expect(parseImoslCode('SL19 G3')).toEqual({ year: 2019, code: 'G3' });
    expect(parseImoslCode('2019G3')).toEqual({ year: 2019, code: 'G3' });
    expect(parseImoslCode('G3 2019')).toEqual({ year: 2019, code: 'G3' });
  });
  it('problem code parsing', () => {
    expect(parseProbCode('2011 P6')).toEqual({ year: 2011, num: 6 });
    expect(parseProbCode('IMO 2011 P6')).toEqual({ year: 2011, num: 6 });
    expect(parseProbCode('2011/6')).toEqual({ year: 2011, num: 6 });
    expect(parseProbCode('2011 #6')).toEqual({ year: 2011, num: 6 });
    expect(parseProbCode('P6 2011')).toEqual({ year: 2011, num: 6 });
    expect(parseProbCode('11 P6')).toEqual({ year: 2011, num: 6 });
  });
});

describe('imosl_code mode', () => {
  const lookup: ProblemLookup = {
    imosl: {
      '2019 G3': { subject: 'Geometry', year: 2019, code: 'G3' },
      '2019 G1': { subject: 'Geometry', year: 2019, code: 'G1' },
      '2019 A1': { subject: 'Algebra', year: 2019, code: 'A1' },
    },
    imo: {}, usamo: {},
  };
  const prompt = mkPrompt({
    matchMode: 'imosl_code',
    answers: [{ ...ans('2019 G3', 'schooler'), statement: 'x' }],
  });
  it('exact accepted', () => {
    expect(matchAnswer(prompt, '2019 G3', lookup).status).toBe('accepted');
    expect(matchAnswer(prompt, 'imosl 2019 g3', lookup).status).toBe('accepted');
  });
  it('never fuzzes G2 to G3', () => {
    const r = matchAnswer(prompt, '2019 G2', lookup);
    expect(r.status).toBe('rejected');
  });
  it('wrong subject hint', () => {
    const geoPrompt = { ...prompt, id: 'imosl-geo-test' };
    const r = matchAnswer(geoPrompt, '2019 A1', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('Algebra');
  });
  it('non-matching same-subject hint', () => {
    const geoPrompt = { ...prompt, id: 'imosl-geo-test' };
    const r = matchAnswer(geoPrompt, '2019 G1', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain("doesn't match");
  });
  it('out of range year', () => {
    const r = matchAnswer(prompt, '2005 G1', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('2006–2023');
  });
});

describe('imo_code mode', () => {
  const lookup: ProblemLookup = {
    imosl: {},
    imo: { '2024 P1': { year: 2024, num: 1, perfectSolves: 395, proposerCountry: 'COL' } },
    usamo: {},
  };
  const prompt = mkPrompt({
    matchMode: 'imo_code',
    answers: [{ ...ans('2011 P6', 'plankton'), statement: 'x' }],
  });
  it('exact accepted', () => {
    expect(matchAnswer(prompt, '2011 P6', lookup).status).toBe('accepted');
    expect(matchAnswer(prompt, 'imo 2011/6', lookup).status).toBe('accepted');
  });
  it('solve count feedback', () => {
    const r = matchAnswer(prompt, '2024 P1', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('395 perfect scores');
  });
});

describe('usamo_code mode', () => {
  const lookup: ProblemLookup = {
    imosl: {}, imo: {},
    usamo: { '2019 P2': { year: 2019, num: 2 } },
  };
  const prompt = mkPrompt({
    matchMode: 'usamo_code',
    answers: [{ ...ans('1986 P1', 'too_clever'), statement: 'x' }],
  });
  it('exact accepted', () => {
    expect(matchAnswer(prompt, '1986 P1', lookup).status).toBe('accepted');
  });
  it('non-matching real usamo problem hint', () => {
    const r = matchAnswer(prompt, '2019 P2', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('prime');
  });
});

describe('number mode', () => {
  const numPrompt = (rule: string, expressions = false) =>
    mkPrompt({ matchMode: 'number', rule, expressions, answers: [] });

  it('checks fibonacci, perfect_power, semiprime, harshad, powerful, catalan', () => {
    expect(matchAnswer(numPrompt('fibonacci'), '144').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fibonacci'), '145').status).toBe('rejected');
    expect(matchAnswer(numPrompt('perfect_power'), '243').status).toBe('accepted');
    expect(matchAnswer(numPrompt('perfect_power'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('semiprime'), '91').status).toBe('accepted');
    expect(matchAnswer(numPrompt('semiprime'), '30').status).toBe('rejected');
    expect(matchAnswer(numPrompt('harshad'), '1729').status).toBe('accepted');
    expect(matchAnswer(numPrompt('harshad'), '19').status).toBe('rejected');
    expect(matchAnswer(numPrompt('powerful'), '72').status).toBe('accepted');
    expect(matchAnswer(numPrompt('powerful'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('catalan'), '42').status).toBe('accepted');
    expect(matchAnswer(numPrompt('catalan'), '43').status).toBe('rejected');
    expect(matchAnswer(numPrompt('palindromic_square'), '121').status).toBe('accepted');
    expect(matchAnswer(numPrompt('palindromic_square'), '144').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pentagonal'), '35').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pentagonal'), '36').status).toBe('rejected');
    expect(matchAnswer(numPrompt('prime_power'), '125').status).toBe('accepted');
    expect(matchAnswer(numPrompt('prime_power'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sphenic'), '105').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sphenic'), '60').status).toBe('rejected');
    expect(matchAnswer(numPrompt('happy'), '19').status).toBe('accepted');
    expect(matchAnswer(numPrompt('happy'), '20').status).toBe('rejected');
    expect(matchAnswer(numPrompt('lucas'), '123').status).toBe('accepted');
    expect(matchAnswer(numPrompt('lucas'), '124').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pronic'), '132').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pronic'), '133').status).toBe('rejected');
    expect(matchAnswer(numPrompt('tetrahedral'), '120').status).toBe('accepted');
    expect(matchAnswer(numPrompt('tetrahedral'), '121').status).toBe('rejected');
    expect(matchAnswer(numPrompt('hexagonal'), '45').status).toBe('accepted');
    expect(matchAnswer(numPrompt('hexagonal'), '46').status).toBe('rejected');
    expect(matchAnswer(numPrompt('kaprekar'), '297').status).toBe('accepted');
    expect(matchAnswer(numPrompt('kaprekar'), '298').status).toBe('rejected');
    expect(matchAnswer(numPrompt('smith'), '666').status).toBe('accepted');
    expect(matchAnswer(numPrompt('smith'), '667').status).toBe('rejected');
    expect(matchAnswer(numPrompt('achilles'), '72').status).toBe('accepted');
    expect(matchAnswer(numPrompt('achilles'), '36').status).toBe('rejected');
    expect(matchAnswer(numPrompt('palindrome'), '12321').status).toBe('accepted');
    expect(matchAnswer(numPrompt('palindrome'), '12345').status).toBe('rejected');
    expect(matchAnswer(numPrompt('repdigit'), '7777').status).toBe('accepted');
    expect(matchAnswer(numPrompt('repdigit'), '7787').status).toBe('rejected');
    expect(matchAnswer(numPrompt('centered_square'), '41').status).toBe('accepted');
    expect(matchAnswer(numPrompt('centered_square'), '42').status).toBe('rejected');
    expect(matchAnswer(numPrompt('automorphic'), '376').status).toBe('accepted');
    expect(matchAnswer(numPrompt('automorphic'), '377').status).toBe('rejected');
    expect(matchAnswer(numPrompt('abundant'), '12').status).toBe('accepted');
    expect(matchAnswer(numPrompt('abundant'), '14').status).toBe('rejected');
    expect(matchAnswer(numPrompt('tribonacci'), '44').status).toBe('accepted');
    expect(matchAnswer(numPrompt('tribonacci'), '45').status).toBe('rejected');
    expect(matchAnswer(numPrompt('octagonal'), '65').status).toBe('accepted');
    expect(matchAnswer(numPrompt('octagonal'), '66').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_two_cubes'), '1729').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_two_cubes'), '10').status).toBe('rejected');
    expect(matchAnswer(numPrompt('mersenne_number'), '127').status).toBe('accepted');
    expect(matchAnswer(numPrompt('mersenne_number'), '128').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_two_squares'), '65').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_two_squares'), '7').status).toBe('rejected');
    expect(matchAnswer(numPrompt('deficient'), '15').status).toBe('accepted');
    expect(matchAnswer(numPrompt('deficient'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pell'), '169').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pell'), '170').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_two'), '65536').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_two'), '65535').status).toBe('rejected');
    expect(matchAnswer(numPrompt('factorial'), '5040').status).toBe('accepted');
    expect(matchAnswer(numPrompt('factorial'), '5041').status).toBe('rejected');
    expect(matchAnswer(numPrompt('perfect_cube'), '1728').status).toBe('accepted');
    expect(matchAnswer(numPrompt('perfect_cube'), '1729').status).toBe('rejected');
    expect(matchAnswer(numPrompt('perfect_square'), '9801').status).toBe('accepted');
    expect(matchAnswer(numPrompt('perfect_square'), '9802').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_three'), '19683').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_three'), '19684').status).toBe('rejected');
    expect(matchAnswer(numPrompt('four_divisors'), '27').status).toBe('accepted');
    expect(matchAnswer(numPrompt('four_divisors'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_one'), '257').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_one'), '258').status).toBe('rejected');
    expect(matchAnswer(numPrompt('three_divisors'), '169').status).toBe('accepted');
    expect(matchAnswer(numPrompt('three_divisors'), '16').status).toBe('rejected');
    expect(matchAnswer(numPrompt('binary_palindrome'), '585').status).toBe('accepted');
    expect(matchAnswer(numPrompt('binary_palindrome'), '10').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_five'), '15625').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_five'), '15626').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_one'), '9999').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_one'), '9998').status).toBe('rejected');
    expect(matchAnswer(numPrompt('not_sum_of_three_squares'), '28').status).toBe('accepted');
    expect(matchAnswer(numPrompt('not_sum_of_three_squares'), '29').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pythagorean_hypotenuse'), '65').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pythagorean_hypotenuse'), '21').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_two_powers_of_two'), '1025').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_two_powers_of_two'), '7').status).toBe('rejected');
    expect(matchAnswer(numPrompt('odd_square'), '225').status).toBe('accepted');
    expect(matchAnswer(numPrompt('odd_square'), '144').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_cubes'), '2025').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_cubes'), '2024').status).toBe('rejected');
    expect(matchAnswer(numPrompt('product_of_three_consecutive'), '720').status).toBe('accepted');
    expect(matchAnswer(numPrompt('product_of_three_consecutive'), '721').status).toBe('rejected');
    expect(matchAnswer(numPrompt('prime_1_mod_4'), '137').status).toBe('accepted');
    expect(matchAnswer(numPrompt('prime_1_mod_4'), '139').status).toBe('rejected');
    expect(matchAnswer(numPrompt('prime_3_mod_4'), '163').status).toBe('accepted');
    expect(matchAnswer(numPrompt('prime_3_mod_4'), '165').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_two_plus_one'), '65537').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_two_plus_one'), '65536').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power'), '14641').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power'), '14642').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_pyramidal'), '4900').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_pyramidal'), '4901').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sixth_power'), '15625').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sixth_power'), '15626').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_plus_one'), '1729').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_plus_one'), '1728').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_minus_one'), '999').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_minus_one'), '998').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_two_consecutive_cubes'), '1729').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_two_consecutive_cubes'), '1728').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_three_consecutive_squares'), '365').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_three_consecutive_squares'), '366').status).toBe('rejected');
    expect(matchAnswer(numPrompt('zuckerman'), '128').status).toBe('accepted');
    expect(matchAnswer(numPrompt('zuckerman'), '129').status).toBe('rejected');
    expect(matchAnswer(numPrompt('central_binomial'), '924').status).toBe('accepted');
    expect(matchAnswer(numPrompt('central_binomial'), '925').status).toBe('rejected');
    expect(matchAnswer(numPrompt('five_divisors'), '14641').status).toBe('accepted');
    expect(matchAnswer(numPrompt('five_divisors'), '256').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_ten'), '1000000').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_ten'), '1000001').status).toBe('rejected');
    expect(matchAnswer(numPrompt('omega_two'), '72').status).toBe('accepted');
    expect(matchAnswer(numPrompt('omega_two'), '30').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_seven'), '16807').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_seven'), '16808').status).toBe('rejected');
    expect(matchAnswer(numPrompt('six_divisors'), '243').status).toBe('accepted');
    expect(matchAnswer(numPrompt('six_divisors'), '24').status).toBe('rejected');
    expect(matchAnswer(numPrompt('eight_divisors'), '128').status).toBe('accepted');
    expect(matchAnswer(numPrompt('eight_divisors'), '36').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifth_power'), '3125').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifth_power'), '3126').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_two_powers_of_three'), '84').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_two_powers_of_three'), '85').status).toBe('rejected');
    expect(matchAnswer(numPrompt('diff_consecutive_cubes'), '169').status).toBe('accepted');
    expect(matchAnswer(numPrompt('diff_consecutive_cubes'), '170').status).toBe('rejected');
    expect(matchAnswer(numPrompt('seven_divisors'), '15625').status).toBe('accepted');
    expect(matchAnswer(numPrompt('seven_divisors'), '4096').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_six'), '46656').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_six'), '46655').status).toBe('rejected');
    expect(matchAnswer(numPrompt('product_of_consecutive_primes'), '323').status).toBe('accepted');
    expect(matchAnswer(numPrompt('product_of_consecutive_primes'), '33').status).toBe('rejected');
    expect(matchAnswer(numPrompt('factorial_plus_one'), '5041').status).toBe('accepted');
    expect(matchAnswer(numPrompt('factorial_plus_one'), '5040').status).toBe('rejected');
    expect(matchAnswer(numPrompt('factorial_minus_one'), '5039').status).toBe('accepted');
    expect(matchAnswer(numPrompt('factorial_minus_one'), '5038').status).toBe('rejected');
    expect(matchAnswer(numPrompt('lazy_caterer'), '56').status).toBe('accepted');
    expect(matchAnswer(numPrompt('lazy_caterer'), '55').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_four'), '65536').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_four'), '32768').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cake_number'), '93').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cake_number'), '94').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_eight'), '32768').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_eight'), '16384').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_three_powers_of_two'), '42').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_three_powers_of_two'), '43').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_nine'), '59049').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_nine'), '19683').status).toBe('rejected');
    expect(matchAnswer(numPrompt('repunit'), '111111').status).toBe('accepted');
    expect(matchAnswer(numPrompt('repunit'), '111112').status).toBe('rejected');
    expect(matchAnswer(numPrompt('nine_divisors'), '256').status).toBe('accepted');
    expect(matchAnswer(numPrompt('nine_divisors'), '144').status).toBe('rejected');
    expect(matchAnswer(numPrompt('centered_triangular'), '64').status).toBe('accepted');
    expect(matchAnswer(numPrompt('centered_triangular'), '65').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sum_of_first_k_cubes'), '2025').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sum_of_first_k_cubes'), '2026').status).toBe('rejected');
    expect(matchAnswer(numPrompt('ten_divisors'), '512').status).toBe('accepted');
    expect(matchAnswer(numPrompt('ten_divisors'), '510').status).toBe('rejected');
    expect(matchAnswer(numPrompt('heptagonal'), '112').status).toBe('accepted');
    expect(matchAnswer(numPrompt('heptagonal'), '113').status).toBe('rejected');
    expect(matchAnswer(numPrompt('centered_pentagonal'), '106').status).toBe('accepted');
    expect(matchAnswer(numPrompt('centered_pentagonal'), '107').status).toBe('rejected');
    expect(matchAnswer(numPrompt('star_number'), '121').status).toBe('accepted');
    expect(matchAnswer(numPrompt('star_number'), '122').status).toBe('rejected');
    expect(matchAnswer(numPrompt('nonagonal'), '111').status).toBe('accepted');
    expect(matchAnswer(numPrompt('nonagonal'), '112').status).toBe('rejected');
    expect(matchAnswer(numPrompt('decagonal'), '126').status).toBe('accepted');
    expect(matchAnswer(numPrompt('decagonal'), '127').status).toBe('rejected');
    expect(matchAnswer(numPrompt('octahedral'), '146').status).toBe('accepted');
    expect(matchAnswer(numPrompt('octahedral'), '147').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_twelve'), '20736').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_twelve'), '20735').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_eleven'), '14641').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_eleven'), '14642').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twelve_divisors'), '60').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twelve_divisors'), '64').status).toBe('rejected');
    expect(matchAnswer(numPrompt('dodecagonal'), '156').status).toBe('accepted');
    expect(matchAnswer(numPrompt('dodecagonal'), '157').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_two'), '27').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_two'), '28').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_two'), '14').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_two'), '15').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sixteen_divisors'), '210').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sixteen_divisors'), '212').status).toBe('rejected');
    expect(matchAnswer(numPrompt('centered_heptagonal'), '106').status).toBe('accepted');
    expect(matchAnswer(numPrompt('centered_heptagonal'), '107').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_thirteen'), '2197').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_thirteen'), '2198').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cullen'), '161').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cullen'), '162').status).toBe('rejected');
    expect(matchAnswer(numPrompt('woodall'), '383').status).toBe('accepted');
    expect(matchAnswer(numPrompt('woodall'), '384').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_sixteen'), '65536').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_sixteen'), '32768').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_three'), '67').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_three'), '68').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_three'), '61').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_three'), '62').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourteen_divisors'), '8192').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourteen_divisors'), '8190').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_fourteen'), '2744').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_fourteen'), '2745').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_fifteen'), '3375').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_fifteen'), '3376').status).toBe('rejected');
    expect(matchAnswer(numPrompt('eighteen_divisors'), '180').status).toBe('accepted');
    expect(matchAnswer(numPrompt('eighteen_divisors'), '181').status).toBe('rejected');
    expect(matchAnswer(numPrompt('centered_decagonal'), '151').status).toBe('accepted');
    expect(matchAnswer(numPrompt('centered_decagonal'), '152').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_divisors'), '240').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_divisors'), '241').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_four'), '125').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_four'), '126').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_four'), '45').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_four'), '46').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_four_divisors'), '360').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_four_divisors'), '361').status).toBe('rejected');
    expect(matchAnswer(numPrompt('thirty_six_divisors'), '1260').status).toBe('accepted');
    expect(matchAnswer(numPrompt('thirty_six_divisors'), '1261').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_twenty'), '8000').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_twenty'), '8001').status).toBe('rejected');
    expect(matchAnswer(numPrompt('thirty_two_divisors'), '840').status).toBe('accepted');
    expect(matchAnswer(numPrompt('thirty_two_divisors'), '841').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_five'), '41').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_five'), '42').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_five'), '59').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_five'), '60').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_twenty_five'), '15625').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_twenty_five'), '3125').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_thirty_two'), '1024').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_thirty_two'), '512').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifteen_divisors'), '144').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifteen_divisors'), '145').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_six'), '42').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_six'), '43').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_five_divisors'), '1296').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_five_divisors'), '1297').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_six'), '43').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_six'), '44').status).toBe('rejected');
    expect(matchAnswer(numPrompt('thirty_divisors'), '720').status).toBe('accepted');
    expect(matchAnswer(numPrompt('thirty_divisors'), '721').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_seven'), '32768').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_seven'), '32769').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_seven_divisors'), '900').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_seven_divisors'), '901').status).toBe('rejected');
    expect(matchAnswer(numPrompt('power_of_sixty_four'), '4096').status).toBe('accepted');
    expect(matchAnswer(numPrompt('power_of_sixty_four'), '2048').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_seven'), '42').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_seven'), '43').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_one_divisors'), '576').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_one_divisors'), '577').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_eight'), '17').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_eight'), '18').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_eight'), '73').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_eight'), '74').status).toBe('rejected');
    expect(matchAnswer(numPrompt('twenty_eight_divisors'), '960').status).toBe('accepted');
    expect(matchAnswer(numPrompt('twenty_eight_divisors'), '961').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_nine'), '25').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_nine'), '26').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_nine'), '7').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_nine'), '8').status).toBe('rejected');
    expect(matchAnswer(numPrompt('forty_divisors'), '1680').status).toBe('accepted');
    expect(matchAnswer(numPrompt('forty_divisors'), '1681').status).toBe('rejected');
    expect(matchAnswer(numPrompt('forty_eight_divisors'), '2520').status).toBe('accepted');
    expect(matchAnswer(numPrompt('forty_eight_divisors'), '2521').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_plus_ten'), '19').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_plus_ten'), '20').status).toBe('rejected');
    expect(matchAnswer(numPrompt('square_minus_ten'), '71').status).toBe('accepted');
    expect(matchAnswer(numPrompt('square_minus_ten'), '72').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sixty_divisors'), '5040').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sixty_divisors'), '5041').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_plus_two'), '127').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_plus_two'), '128').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_minus_two'), '25').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_minus_two'), '26').status).toBe('rejected');
    expect(matchAnswer(numPrompt('seventy_two_divisors'), '10080').status).toBe('accepted');
    expect(matchAnswer(numPrompt('seventy_two_divisors'), '10081').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_plus_three'), '67').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_plus_three'), '68').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_minus_three'), '61').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_minus_three'), '62').status).toBe('rejected');
    expect(matchAnswer(numPrompt('forty_two_divisors'), '2880').status).toBe('accepted');
    expect(matchAnswer(numPrompt('forty_two_divisors'), '2881').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_plus_four'), '31').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_plus_four'), '32').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_minus_four'), '121').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_minus_four'), '122').status).toBe('rejected');
    expect(matchAnswer(numPrompt('forty_five_divisors'), '3600').status).toBe('accepted');
    expect(matchAnswer(numPrompt('forty_five_divisors'), '3601').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_plus_five'), '13').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_plus_five'), '14').status).toBe('rejected');
    expect(matchAnswer(numPrompt('cube_minus_five'), '120').status).toBe('accepted');
    expect(matchAnswer(numPrompt('cube_minus_five'), '121').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifty_divisors'), '6480').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifty_divisors'), '6481').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_plus_one'), '257').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_plus_one'), '258').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_minus_one'), '255').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_minus_one'), '256').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifty_four_divisors'), '7200').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifty_four_divisors'), '7201').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_plus_two'), '83').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_plus_two'), '84').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_minus_two'), '79').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_minus_two'), '80').status).toBe('rejected');
    expect(matchAnswer(numPrompt('sixty_four_divisors'), '7560').status).toBe('accepted');
    expect(matchAnswer(numPrompt('sixty_four_divisors'), '7561').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_plus_three'), '19').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_plus_three'), '20').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fourth_power_minus_three'), '13').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fourth_power_minus_three'), '14').status).toBe('rejected');
    expect(matchAnswer(numPrompt('eighty_divisors'), '15120').status).toBe('accepted');
    expect(matchAnswer(numPrompt('eighty_divisors'), '15121').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifth_power_plus_one'), '244').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifth_power_plus_one'), '245').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifth_power_minus_one'), '31').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifth_power_minus_one'), '32').status).toBe('rejected');
    expect(matchAnswer(numPrompt('ninety_six_divisors'), '27720').status).toBe('accepted');
    expect(matchAnswer(numPrompt('ninety_six_divisors'), '27721').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifth_power_plus_two'), '34').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifth_power_plus_two'), '35').status).toBe('rejected');
    expect(matchAnswer(numPrompt('fifth_power_minus_two'), '241').status).toBe('accepted');
    expect(matchAnswer(numPrompt('fifth_power_minus_two'), '242').status).toBe('rejected');
    expect(matchAnswer(numPrompt('one_hundred_divisors'), '45360').status).toBe('accepted');
    expect(matchAnswer(numPrompt('one_hundred_divisors'), '45361').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_plus_three'), '19').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_plus_three'), '20').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_minus_three'), '29').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_minus_three'), '30').status).toBe('rejected');
    expect(matchAnswer(numPrompt('one_hundred_twenty_divisors'), '55440').status).toBe('accepted');
    expect(matchAnswer(numPrompt('one_hundred_twenty_divisors'), '55441').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_plus_five'), '13').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_plus_five'), '14').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_minus_five'), '11').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_minus_five'), '12').status).toBe('rejected');
    expect(matchAnswer(numPrompt('one_hundred_twenty_eight_divisors'), '83160').status).toBe('accepted');
    expect(matchAnswer(numPrompt('one_hundred_twenty_eight_divisors'), '83161').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow3_minus_one'), '80').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow3_minus_one'), '81').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow3_plus_one'), '82').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow3_plus_one'), '83').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow5_plus_one'), '126').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow5_plus_one'), '127').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow5_minus_one'), '124').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow5_minus_one'), '125').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_plus_seven'), '23').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_plus_seven'), '24').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow2_minus_seven'), '25').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow2_minus_seven'), '26').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow7_plus_one'), '344').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow7_plus_one'), '345').status).toBe('rejected');
    expect(matchAnswer(numPrompt('pow7_minus_one'), '342').status).toBe('accepted');
    expect(matchAnswer(numPrompt('pow7_minus_one'), '343').status).toBe('rejected');
  });

  it('accepts leading "the" and possessive apostrophe-s variations in text mode', () => {
    const p: Prompt = {
      id: 't-poss',
      title: 'Test',
      scopeNote: '',
      sourceLabel: '',
      placeholder: '',
      pack: 'theorems',
      dailySlot: 'theory',
      matchMode: 'text',
      answers: [
        { id: '1', canonical: "Euler's Theorem", tier: 'plankton', detail: '' },
        { id: '2', canonical: 'Pigeonhole Principle', tier: 'plankton', detail: '' },
      ],
    };
    expect(matchAnswer(p, 'Euler Theorem').status).toBe('accepted');
    expect(matchAnswer(p, "The Euler's Theorem").status).toBe('accepted');
    expect(matchAnswer(p, 'The Pigeonhole Principle').status).toBe('accepted');
    expect(matchAnswer(p, "Euler's thm").status).toBe('accepted');
    expect(matchAnswer(p, 'eulers theorem').status).toBe('accepted');
    expect(parseProbCode('2011.2')).toEqual({ year: 2011, num: 2 });
    expect(parseProbCode('imo2011p2')).toEqual({ year: 2011, num: 2 });
    expect(parseProbCode('usamo2014p3')).toEqual({ year: 2014, num: 3 });
  });

  it('expands olympiad shorthands including dual prob (probability vs problem) and colon prefixes', () => {
    const p: Prompt = {
      id: 't-short',
      title: 'Test',
      scopeNote: '',
      sourceLabel: '',
      placeholder: '',
      pack: 'theorems',
      dailySlot: 'theory',
      matchMode: 'text',
      answers: [
        { id: '1', canonical: 'Law of Total Probability', tier: 'plankton', detail: '' },
        { id: '2', canonical: 'Isoperimetric Problem', tier: 'plankton', detail: '' },
        { id: '3', canonical: 'Difference of Squares', tier: 'plankton', detail: '' },
      ],
    };
    expect(matchAnswer(p, 'law of total prob').status).toBe('accepted');
    expect(matchAnswer(p, 'isoperimetric prob').status).toBe('accepted');
    expect(matchAnswer(p, 'difference of squares: a^2-b^2=(a-b)(a+b)').status).toBe('accepted');
  });

  it('uses prompt-accurate rejection hints for non-prime USAMO and non-killer IMO prompts', () => {
    const usamoGeo: Prompt = {
      id: 'usamo-triangle-hunter',
      title: 'USAMO Triangle',
      scopeNote: '',
      sourceLabel: '',
      placeholder: 'e.g. 2019 P2',
      pack: 'problem_hunter',
      dailySlot: 'problem_hunter_2',
      matchMode: 'usamo_code',
      answers: [{ id: '1', canonical: '2019 P2', tier: 'plankton', detail: '' }],
    };
    const r1 = matchAnswer(usamoGeo, '2020 P1', { usamo: { '2020 P1': { year: 2020, num: 1 } }, imo: {}, imosl: {} });
    expect(r1.status).toBe('rejected');
    if (r1.status === 'rejected') expect(r1.hint).not.toContain('prime');

    const imoGeo: Prompt = {
      id: 'imo-geometry-hunter',
      title: 'IMO Geometry',
      scopeNote: 'Any IMO geometry problem.',
      sourceLabel: '',
      placeholder: 'e.g. 2011 P6',
      pack: 'problem_hunter',
      dailySlot: 'problem_hunter_2',
      matchMode: 'imo_code',
      answers: [{ id: '1', canonical: '2011 P6', tier: 'plankton', detail: '' }],
    };
    const r2 = matchAnswer(imoGeo, '2020 P1', { imo: { '2020 P1': { year: 2020, num: 1, proposerCountry: 'POL', perfectSolves: 200 } }, imosl: {}, usamo: {} });
    expect(r2.status).toBe('rejected');
    if (r2.status === 'rejected') expect(r2.hint).not.toContain('< 15');
  });

  it('accepts common English first-name nicknames in person and text modes', () => {
    const people = mkPrompt({
      matchMode: 'person',
      answers: [
        ans('Alexander Gunning', 'rare'),
        ans('Terence Tao', 'plankton'),
      ],
    });
    const r1 = matchAnswer(people, 'Alex Gunning');
    expect(r1.status).toBe('accepted');
    if (r1.status === 'accepted') expect(r1.entry.canonical).toBe('Alexander Gunning');

    const r2 = matchAnswer(people, 'Terry Tao');
    expect(r2.status).toBe('accepted');
    if (r2.status === 'accepted') expect(r2.entry.canonical).toBe('Terence Tao');
  });

  it('does not cross-match different people with the same first name and short surname (Alexander Wang vs Alex Song)', () => {
    const people = mkPrompt({
      matchMode: 'person',
      answers: [
        ans('Zhuo Qun (Alex) Song', 'too_clever', ['Alex Song', 'Zhuo Qun Song']),
      ],
    });
    expect(matchAnswer(people, 'Alexander Wang').status).toBe('rejected');
    expect(matchAnswer(people, 'Alex Wang').status).toBe('rejected');
    expect(matchAnswer(people, 'Alex Song').status).toBe('accepted');
    expect(matchAnswer(people, 'Alexander Song').status).toBe('accepted');
  });

  it('is more lenient on longer non-English names while still separating Serre vs Segre', () => {
    const p = mkPrompt({
      stripSuffixes: ['theorem', 'curve', 'curves'],
      answers: [
        ans('Lissajous Curve', 'rare'),
        ans("Segre's Theorem", 'deep_cut'),
        ans('Cayley-Bacharach Theorem', 'rare'),
      ],
    });
    expect(matchAnswer(p, 'lisajou curve').status).toBe('accepted');
    expect(matchAnswer(p, 'caley bacarach theorem').status).toBe('accepted');
    expect(matchAnswer(p, "Serre's Theorem").status).not.toBe('accepted');
  });
});
