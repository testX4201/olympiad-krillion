/**
 * Prompts whose answers are numbers ("Write down a prime"): reading what was typed, and the rules that judge
 * it. A rule decides whether the number qualifies and how rare an answer it is. No DOM here.
 */
import type { Tier } from './types';

export type Verdict = { ok: true; tier: Tier; detail: string } | { ok: false; hint: string };

export interface NumberRule {
  /** how many whole numbers make one answer */
  arity: number;
  /** the largest value the rule will examine */
  max: bigint;
  judge: (n: bigint[]) => Verdict;
}

const EXPR_LIMIT = 10n ** 60n;

/** what a player types, reduced to digits and operators */
export function compactNumber(input: string): string {
  return input.trim().toLowerCase()
    .replace(/[−–—]/g, '-').replace(/[×·]/g, '*').replace(/\*\*/g, '^')
    .replace(/(\d)[,_'\s](?=\d{3}(?!\d))/g, '$1')       // thousands separators
    .replace(/\s+/g, '');
}

/**
 * "1,000,000,007", "1 000 000 007" -> 1000000007. With `expressions`, also "10^9+7", "2**61 - 1", "1e9+7",
 * "12!", "2*3*5*7+1". Null when it is not a non-negative whole number (or is absurdly large).
 */
export function parseInteger(input: string, expressions = false): bigint | null {
  const s = compactNumber(input);
  if (/^\d{1,60}$/.test(s)) return BigInt(s);
  if (!expressions || !/^[\d+\-*^!()e]+$/.test(s)) return null;
  let i = 0;
  const fail = (): never => { throw new Error('not a number'); };
  const digits = (): string => {
    const m = /^\d+/.exec(s.slice(i));
    if (!m) return fail();
    i += m[0].length;
    return m[0];
  };
  const atom = (): bigint => {
    let v: bigint;
    if (s[i] === '(') {
      i++;
      v = sum();
      if (s[i] !== ')') fail();
      i++;
    } else {
      v = BigInt(digits());
      if (s[i] === 'e') {
        i++;
        const e = digits();
        if (e.length > 2) fail();
        v *= 10n ** BigInt(e);
      }
    }
    while (s[i] === '!') {
      i++;
      if (v > 45n) fail();
      let f = 1n;
      for (let k = 2n; k <= v; k++) f *= k;
      v = f;
    }
    return v;
  };
  const power = (): bigint => {
    const b = atom();
    if (s[i] !== '^') return b;
    i++;
    const e = power();
    if (e > 400n) fail();
    const v = b ** e;
    return v > EXPR_LIMIT ? fail() : v;
  };
  const product = (): bigint => {
    let v = power();
    while (s[i] === '*') {
      i++;
      v *= power();
      if (v > EXPR_LIMIT) fail();
    }
    return v;
  };
  function sum(): bigint {
    let v = product();
    while (s[i] === '+' || s[i] === '-') {
      const minus = s[i] === '-';
      i++;
      const w = product();
      v = minus ? v - w : v + w;
    }
    return v;
  }
  try {
    const v = sum();
    return i === s.length && v >= 0n && v <= EXPR_LIMIT ? v : null;
  } catch {
    return null;
  }
}

/** "3, 4, 5", "(3 4 5)", "3-4-5", "11 and 13" -> the whole numbers in it, if there are exactly `arity` of them */
export function parseTuple(input: string, arity: number): bigint[] | null {
  const runs = input.match(/\d+/g);
  if (!runs || runs.length !== arity || runs.some(r => r.length > 30)) return null;
  return runs.map(r => BigInt(r));
}

// ---- arithmetic

function modpow(b: bigint, e: bigint, m: bigint): bigint {
  let r = 1n;
  b %= m;
  while (e > 0n) {
    if (e & 1n) r = (r * b) % m;
    b = (b * b) % m;
    e >>= 1n;
  }
  return r;
}

const MR_BASES = [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n, 41n];
/** Miller-Rabin with the first 13 primes as bases is a proof below 3,317,044,064,679,887,385,961,981 */
export const PRIME_LIMIT = 10n ** 24n;

export function isPrime(n: bigint): boolean {
  if (n < 2n) return false;
  for (const p of MR_BASES) if (n % p === 0n) return n === p;
  let d = n - 1n;
  let r = 0;
  while ((d & 1n) === 0n) { d >>= 1n; r++; }
  outer: for (const a of MR_BASES) {
    let x = modpow(a, d, n);
    if (x === 1n || x === n - 1n) continue;
    for (let k = 1; k < r; k++) {
      x = (x * x) % n;
      if (x === n - 1n) continue outer;
    }
    return false;
  }
  return true;
}

export function isqrt(n: bigint): bigint {
  if (n < 2n) return n;
  let x = BigInt(Math.floor(Math.sqrt(Number(n))));
  while (x * x > n) x--;
  while ((x + 1n) * (x + 1n) <= n) x++;
  return x;
}

const isSquare = (n: bigint) => { const r = isqrt(n); return r * r === n; };

/** prime factorisation by trial division; only for n up to 10^12 */
export function factorize(big: bigint): [number, number][] {
  let n = Number(big);
  const out: [number, number][] = [];
  for (let d = 2; d * d <= n; d += d === 2 ? 1 : 2) {
    if (n % d !== 0) continue;
    let e = 0;
    while (n % d === 0) { n /= d; e++; }
    out.push([d, e]);
  }
  if (n > 1) out.push([n, 1]);
  return out;
}

/** a factor below a million, if there is one (for telling the player why a number is not prime) */
function smallFactor(n: bigint): bigint | null {
  if (n < 2n ** 53n) {
    const m = Number(n);
    for (let d = 2; d * d <= m && d <= 1_000_000; d += d === 2 ? 1 : 2) if (m % d === 0) return BigInt(d);
    return null;
  }
  for (let d = 2n; d <= 20_000n; d += d === 2n ? 1n : 2n) if (n % d === 0n) return d;
  return null;
}

const whyComposite = (n: bigint): string => {
  const f = smallFactor(n);
  return f ? `${n} = ${f} × ${n / f}.` : `${n} is not prime.`;
};

let sieve: Uint8Array | null = null;
/** the position of a prime below a million among the primes (2 is the 1st) */
function primeIndex(p: number): number {
  if (!sieve) {
    sieve = new Uint8Array(1_000_000).fill(1);
    sieve[0] = sieve[1] = 0;
    for (let i = 2; i * i < sieve.length; i++) if (sieve[i]) for (let j = i * i; j < sieve.length; j += i) sieve[j] = 0;
  }
  let k = 0;
  for (let i = 2; i <= p; i++) k += sieve[i];
  return k;
}

function ordinal(k: number): string {
  const t = k % 100;
  const suffix = t >= 11 && t <= 13 ? 'th' : ['th', 'st', 'nd', 'rd', 'th', 'th', 'th', 'th', 'th', 'th'][k % 10];
  return k.toLocaleString('en-US') + suffix;
}

const digitsOf = (n: bigint) => n.toString().length;
const yes = (tier: Tier, detail: string): Verdict => ({ ok: true, tier, detail });
const no = (hint: string): Verdict => ({ ok: false, hint });

/** tier of a prime by how many people could write one that long from memory */
function primeSizeTier(p: bigint): Tier {
  const d = digitsOf(p);
  return p < 20n ? 'plankton' : d <= 2 ? 'schooler' : d === 3 ? 'rare' : d <= 5 ? 'deep_cut' : 'krillion';
}

const describePrime = (p: bigint) =>
  p < 1_000_000n ? `The ${ordinal(primeIndex(Number(p)))} prime.` : `A ${digitsOf(p)}-digit prime.`;

const FERMAT_PRIMES = [3, 5, 17, 257, 65537];

const gcd = (a: bigint, b: bigint): bigint => (b === 0n ? a : gcd(b, a % b));

/** ways to write n as a sum of two positive squares, order ignored (n up to 10^12) */
function twoSquareWays(big: bigint): [number, number][] {
  const n = Number(big);
  const out: [number, number][] = [];
  for (let a = 1; 2 * a * a <= n; a++) {
    const b = Math.round(Math.sqrt(n - a * a));
    if (a * a + b * b === n) out.push([a, b]);
  }
  return out;
}

export const NUMBER_RULES: Record<string, NumberRule> = {
  prime: {
    arity: 1, max: PRIME_LIMIT,
    judge: ([n]) => {
      if (n < 2n) return no(`${n} is not prime: a prime has exactly two divisors.`);
      if (!isPrime(n)) return no(n === 57n ? '57 = 3 × 19: the Grothendieck "prime".' : whyComposite(n));
      return yes(primeSizeTier(n), describePrime(n));
    },
  },

  twin_primes: {
    arity: 2, max: PRIME_LIMIT,
    judge: ([p, q]) => {
      if (q - p !== 2n) return no('Twin primes are two primes that differ by 2.');
      for (const x of [p, q]) if (!isPrime(x)) return no(x < 2n ? `${x} is not prime.` : whyComposite(x));
      const tier: Tier = p < 12n ? 'plankton' : primeSizeTier(p);
      return yes(tier, `${p} and ${q} are both prime.`);
    },
  },

  sophie_germain: {
    arity: 1, max: 10n ** 23n,
    judge: ([p]) => {
      if (!isPrime(p)) return no(p < 2n ? `${p} is not prime.` : whyComposite(p));
      const q = 2n * p + 1n;
      if (!isPrime(q)) return no(`${p} is prime, but 2 × ${p} + 1 = ${q} is not.`);
      const tier: Tier = p < 6n ? 'plankton' : primeSizeTier(p) === 'plankton' ? 'schooler' : primeSizeTier(p);
      return yes(tier, `${p} is prime and so is 2 × ${p} + 1 = ${q}.`);
    },
  },

  palindromic_prime: {
    arity: 1, max: PRIME_LIMIT,
    judge: ([n]) => {
      const s = n.toString();
      if (s !== [...s].reverse().join('')) return no(`${n} does not read the same backwards.`);
      if (s.length % 2 === 0 && n !== 11n) return no('A palindrome with an even number of digits is divisible by 11.');
      if (!isPrime(n)) return no(n < 2n ? `${n} is not prime.` : whyComposite(n));
      const tier: Tier = n < 12n ? 'plankton' : s.length === 3 ? 'schooler' : s.length === 5 ? 'deep_cut' : 'krillion';
      return yes(tier, describePrime(n));
    },
  },

  squarefree: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 1n) return no('Squarefree numbers are positive.');
      const f = factorize(n);
      const sq = f.find(([, e]) => e > 1);
      if (sq) return no(`${n} is divisible by ${sq[0]}² = ${sq[0] * sq[0]}.`);
      const how = f.length === 0 ? '1 has no prime factors at all.' : f.length === 1 ? `${n} is prime, and every prime is squarefree.` : `${n} = ${f.map(([p]) => p).join(' × ')}.`;
      const tier: Tier = n <= 10n ? 'plankton' : f.length === 1 ? 'too_clever' : f.length === 2 ? 'schooler' : f.length === 3 ? 'rare' : f.length === 4 ? 'deep_cut' : 'krillion';
      return yes(tier, how);
    },
  },

  triangular: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Triangular numbers start at 1.');
      const r = isqrt(8n * n + 1n);
      if (r * r !== 8n * n + 1n) {
        const k = (r - 1n) / 2n;
        return no(`${n} falls between T(${k}) = ${k * (k + 1n) / 2n} and T(${k + 1n}) = ${(k + 1n) * (k + 2n) / 2n}.`);
      }
      const k = (r - 1n) / 2n;
      const round = k % 10n === 0n || k % 10n === 9n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 13n ? 'schooler' : k <= 44n ? 'rare' : k <= 140n || round ? 'deep_cut' : 'krillion';
      return yes(tier, `T(${k}) = 1 + 2 + … + ${k}.`);
    },
  },

  pythagorean_triple: {
    arity: 3, max: 10n ** 15n,
    judge: (t) => {
      const [a, b, c] = [...t].sort((x, y) => (x < y ? -1 : x > y ? 1 : 0));
      if (a < 1n) return no('All three sides must be positive.');
      if (a * a + b * b !== c * c) return no(`${a}² + ${b}² = ${a * a + b * b}, but ${c}² = ${c * c}.`);
      const g = gcd(gcd(a, b), c);
      const [a0, b0, c0] = [a / g, b / g, c / g];
      const detail = g === 1n ? 'A primitive triple: the sides share no common factor.' : `${g} × (${a0}, ${b0}, ${c0}).`;
      const tier: Tier = c0 === 5n ? 'plankton' : c0 <= 25n ? 'too_clever' : c0 < 100n ? 'schooler' : c0 < 1000n ? 'rare'
        : c0 - b0 <= 2n ? 'deep_cut' : 'krillion';
      return yes(tier, detail);
    },
  },

  two_squares_twice: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      const ways = twoSquareWays(n);
      if (ways.length === 0) return no(`${n} is not a sum of two positive squares.`);
      if (ways.length === 1) return no(`${n} = ${ways[0][0]}² + ${ways[0][1]}², and that is the only way.`);
      const shown = ways.slice(0, 3).map(([a, b]) => `${a}² + ${b}²`).join(' = ');
      const k = ways.length;
      const tier: Tier = k === 2 ? (n < 100n ? 'plankton' : 'schooler') : k === 3 ? 'rare' : k <= 5 ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${shown}${k > 3 ? ` (${k} ways in all)` : ''}.`);
    },
  },

  carmichael: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 2n) return no('Carmichael numbers are composite.');
      if (isPrime(n)) return no(`${n} is prime; a Carmichael number is a composite that passes Fermat's test.`);
      const f = factorize(n);
      const sq = f.find(([, e]) => e > 1);
      if (sq) return no(`${n} is divisible by ${sq[0]}², and a Carmichael number is squarefree.`);
      const bad = f.find(([p]) => (Number(n) - 1) % (p - 1) !== 0);
      if (bad) return no(`Korselt's criterion fails: ${bad[0]} divides ${n}, but ${bad[0] - 1} does not divide ${n - 1n}.`);
      const tier: Tier = n < 10_000n ? 'rare' : n < 1_000_000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${f.map(([p]) => p).join(' × ')}, and each p − 1 divides ${n - 1n}.`);
    },
  },

  abundant: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 1n) return no('Abundant numbers are positive.');
      let sigma = 1n;
      for (const [p, e] of factorize(n)) sigma *= (BigInt(p) ** BigInt(e + 1) - 1n) / BigInt(p - 1);
      const proper = sigma - n;
      if (proper === n) return no(`${n} is perfect: its proper divisors add up to exactly ${n}.`);
      if (proper < n) return no(`The proper divisors of ${n} add up to only ${proper}.`);
      const tier: Tier = n % 2n === 1n ? 'krillion' : n % 3n !== 0n ? 'rare' : n <= 30n ? 'plankton' : 'schooler';
      return yes(tier, `Its proper divisors add up to ${proper}.`);
    },
  },

  constructible_polygon: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 3n) return no('A polygon has at least 3 sides.');
      let odd = Number(n);
      while (odd % 2 === 0) odd /= 2;
      const used: number[] = [];
      for (const p of FERMAT_PRIMES) {
        if (odd % p !== 0) continue;
        odd /= p;
        used.push(p);
        if (odd % p === 0) return no(`${n} is divisible by ${p}²; each Fermat prime may be used only once.`);
      }
      if (odd !== 1) {
        const p = factorize(BigInt(odd))[0][0];
        return no(`${p} divides ${n} and is not a Fermat prime, so the regular ${n}-gon cannot be constructed.`);
      }
      const big = used.filter(p => p >= 17);
      const tier: Tier = used.length >= 3 && big.length >= 1 ? 'krillion' : big.some(p => p >= 257) ? 'deep_cut' : big.length ? 'rare'
        : n <= 12n ? 'plankton' : 'schooler';
      const detail = used.length === 0 ? `${n} is a power of 2.` : `${n} = ${Number(n) / used.reduce((x, y) => x * y, 1) > 1 ? `${Number(n) / used.reduce((x, y) => x * y, 1)} × ` : ''}${used.join(' × ')}: a power of 2 times distinct Fermat primes.`;
      return yes(tier, detail);
    },
  },

  fibonacci: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive Fibonacci numbers start at 1.');
      const fiveN2 = 5n * n * n;
      if (!isSquare(fiveN2 + 4n) && !isSquare(fiveN2 - 4n)) return no(`${n} is not a Fibonacci number.`);
      let a = 1n, b = 1n, idx = 1;
      while (b < n) { const c = a + b; a = b; b = c; idx++; }
      const k = n === 1n ? 1 : idx + 1;
      const tier: Tier = k <= 8 ? 'plankton' : k <= 12 ? 'too_clever' : k <= 18 ? 'schooler' : k <= 25 ? 'rare' : k <= 40 ? 'deep_cut' : 'krillion';
      return yes(tier, `F(${k}) = ${n}.`);
    },
  },

  perfect_power: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 4n) return no('Write a perfect power a^b with a >= 2 and b >= 2.');
      const f = factorize(n);
      let g = 0n;
      for (const [, e] of f) g = gcd(g, BigInt(e));
      if (g < 2n) return no(`${n} is not a perfect power (${f.map(([p, e]) => e > 1 ? `${p}^${e}` : `${p}`).join(' × ')}).`);
      const exp = Number(g);
      const base = Math.round(Math.pow(Number(n), 1 / exp));
      const tier: Tier = exp === 2 && n <= 100n ? 'plankton' : exp === 2 && n <= 1000n ? 'too_clever' : exp === 3 && n <= 1000n ? 'schooler' : exp >= 5 ? 'krillion' : exp >= 4 || n >= 10000n ? 'deep_cut' : 'rare';
      return yes(tier, `${n} = ${base}^${exp}.`);
    },
  },

  semiprime: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 4n) return no('A semiprime is a product of two primes (not necessarily distinct).');
      const f = factorize(n);
      const totalExp = f.reduce((acc, [, e]) => acc + e, 0);
      if (totalExp !== 2) return no(totalExp === 1 ? `${n} is prime, not a product of two primes.` : `${n} has ${totalExp} prime factors (with multiplicity), not 2.`);
      const [p, q] = f.length === 1 ? [f[0][0], f[0][0]] : [f[0][0], f[1][0]];
      const tier: Tier = n <= 25n ? 'plankton' : p === q ? 'too_clever' : n <= 200n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${p} × ${q}.`);
    },
  },

  harshad: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 1n) return no('Harshad (Niven) numbers are positive integers.');
      const s = BigInt([...n.toString()].reduce((acc, ch) => acc + Number(ch), 0));
      if (n % s !== 0n) return no(`Digit sum of ${n} is ${s}, and ${n} is not divisible by ${s}.`);
      const tier: Tier = n <= 12n ? 'plankton' : n % 10n === 0n && n <= 100n ? 'too_clever' : n <= 100n ? 'schooler' : n <= 1000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `Digit sum is ${s}, and ${n} = ${s} × ${n / s}.`);
    },
  },

  powerful: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 1n) return no('Powerful numbers are positive integers.');
      const f = factorize(n);
      const bad = f.find(([, e]) => e < 2);
      if (bad) return no(`${n} is divisible by ${bad[0]} but not by ${bad[0]}² = ${bad[0] * bad[0]}.`);
      const hasBoth = f.some(([, e]) => e % 2 === 1) && f.some(([, e]) => e % 3 !== 0);
      const how = f.length === 0 ? '1 is vacuously powerful.' : `${n} = ${f.map(([p, e]) => `${p}^${e}`).join(' × ')}.`;
      const tier: Tier = n <= 16n ? 'plankton' : isSquare(n) && n <= 1000n ? 'too_clever' : !hasBoth && n <= 1000n ? 'schooler' : n <= 1000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, how);
    },
  },

  catalan: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Catalan numbers are 1, 1, 2, 5, 14, 42, …');
      let c = 1n;
      for (let k = 0; k <= 55; k++) {
        if (c === n) {
          const tier: Tier = k <= 4 ? 'plankton' : k <= 6 ? 'too_clever' : k <= 8 ? 'schooler' : k <= 10 ? 'rare' : k <= 14 ? 'deep_cut' : 'krillion';
          return yes(tier, `C(${k}) = ${n}.`);
        }
        if (c > n) break;
        c = (c * 2n * BigInt(2 * k + 1)) / BigInt(k + 2);
      }
      return no(`${n} is not a Catalan number.`);
    },
  },

  palindromic_square: {
    arity: 1, max: 10n ** 24n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive palindromic squares start at 1.');
      const s = n.toString();
      if (s !== [...s].reverse().join('')) return no(`${n} does not read the same backwards.`);
      const r = isqrt(n);
      if (r * r !== n) return no(`${n} is a palindrome, but not a perfect square (${r}² = ${r * r}).`);
      const tier: Tier = n <= 9n ? 'plankton' : n <= 676n ? 'too_clever' : n <= 15000n ? 'schooler' : n <= 1000000n ? 'rare' : n <= 10n ** 9n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}², and ${n} is a palindrome.`);
    },
  },

  pentagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Pentagonal numbers start at 1 (1, 5, 12, 22, 35, …).');
      const d = 24n * n + 1n;
      const r = isqrt(d);
      if (r * r !== d || (r + 1n) % 6n !== 0n) return no(`${n} is not of the form k(3k − 1)/2.`);
      const k = (r + 1n) / 6n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 15n ? 'schooler' : k <= 40n ? 'rare' : k <= 120n ? 'deep_cut' : 'krillion';
      return yes(tier, `P(${k}) = ${k}(3×${k} − 1)/2 = ${n}.`);
    },
  },

  prime_power: {
    arity: 1, max: 10n ** 15n,
    judge: ([n]) => {
      if (n < 4n) return no('Prime powers p^k (k ≥ 2) start at 4 = 2².');
      const f = factorize(n);
      if (f.length !== 1 || f[0][1] < 2) {
        return no(f.length === 1 ? `${n} is prime (exponent 1); need p^k with k ≥ 2.` : `${n} has ${f.length} distinct prime factors.`);
      }
      const [p, k] = f[0];
      const tier: Tier = n <= 16n ? 'plankton' : (p === 2 || p === 3) && n <= 128n ? 'too_clever' : n <= 1000n ? 'schooler' : n <= 100000n ? 'rare' : n <= 1000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${p}^${k}.`);
    },
  },

  sphenic: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 30n) return no('Sphenic numbers (products of 3 distinct primes) start at 30 = 2 × 3 × 5.');
      const f = factorize(n);
      if (f.length !== 3 || f.some(([, e]) => e !== 1)) {
        return no(`${n} is not a product of three distinct primes.`);
      }
      const [p, q, r] = f.map(([x]) => x);
      const tier: Tier = n <= 70n ? 'plankton' : n <= 130n ? 'too_clever' : n <= 500n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${p} × ${q} × ${r}.`);
    },
  },

  happy: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 1n) return no('Happy numbers are positive integers.');
      const seen = new Set<bigint>();
      let cur = n;
      let steps = 0;
      while (cur !== 1n && !seen.has(cur)) {
        seen.add(cur);
        let next = 0n;
        for (const ch of cur.toString()) {
          const d = BigInt(ch);
          next += d * d;
        }
        cur = next;
        steps++;
      }
      if (cur !== 1n) return no(`${n} enters the unhappy cycle containing ${cur}.`);
      const tier: Tier = n <= 13n ? 'plankton' : n <= 32n ? 'too_clever' : n <= 100n ? 'schooler' : n <= 1000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} reaches 1 in ${steps} step${steps === 1 ? '' : 's'} of summing squared digits.`);
    },
  },

  lucas: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Lucas numbers are 2, 1, 3, 4, 7, 11, 18, 29, …');
      let a = 2n, b = 1n;
      if (n === 2n) return yes('plankton', 'L(0) = 2.');
      if (n === 1n) return yes('plankton', 'L(1) = 1.');
      for (let k = 2; k <= 150; k++) {
        const c = a + b;
        if (c === n) {
          const tier: Tier = k <= 5 ? 'plankton' : k <= 8 ? 'too_clever' : k <= 12 ? 'schooler' : k <= 18 ? 'rare' : k <= 28 ? 'deep_cut' : 'krillion';
          return yes(tier, `L(${k}) = ${n}.`);
        }
        if (c > n) break;
        a = b; b = c;
      }
      return no(`${n} is not a Lucas number.`);
    },
  },

  pronic: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 2n) return no('Positive pronic (oblong) numbers start at 2 = 1 × 2.');
      const k = isqrt(n);
      if (k * (k + 1n) !== n) return no(`${n} is not of the form k(k + 1).`);
      const tier: Tier = k <= 5n ? 'plankton' : k <= 10n ? 'too_clever' : k <= 25n ? 'schooler' : k <= 100n ? 'rare' : k <= 1000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k} × ${k + 1n}.`);
    },
  },

  tetrahedral: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Tetrahedral numbers start at 1 (1, 4, 10, 20, 35, …).');
      // Binary search k such that k(k+1)(k+2)/6 == n
      let lo = 1n, hi = 1n;
      while (hi * (hi + 1n) * (hi + 2n) / 6n < n) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const val = mid * (mid + 1n) * (mid + 2n) / 6n;
        if (val === n) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 7n ? 'too_clever' : mid <= 12n ? 'schooler' : mid <= 25n ? 'rare' : mid <= 80n ? 'deep_cut' : 'krillion';
          return yes(tier, `Te(${mid}) = C(${mid + 2n}, 3) = ${n}.`);
        }
        if (val < n) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a tetrahedral number C(k + 2, 3).`);
    },
  },

  hexagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Hexagonal numbers start at 1 (1, 6, 15, 28, 45, …).');
      const d = 8n * n + 1n;
      const r = isqrt(d);
      if (r * r !== d || (r + 1n) % 4n !== 0n) return no(`${n} is not of the form k(2k − 1).`);
      const k = (r + 1n) / 4n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 15n ? 'schooler' : k <= 40n ? 'rare' : k <= 120n ? 'deep_cut' : 'krillion';
      return yes(tier, `H(${k}) = ${k}(2×${k} − 1) = ${n}.`);
    },
  },

  kaprekar: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 1n) return no('Kaprekar numbers are positive integers.');
      if (n === 1n) return yes('plankton', '1² = 1.');
      const sq = (n * n).toString();
      for (let cut = 1; cut < sq.length; cut++) {
        const left = BigInt(sq.slice(0, cut));
        const right = BigInt(sq.slice(cut));
        if (right > 0n && left + right === n) {
          const tier: Tier = n <= 55n ? 'plankton' : n <= 99n ? 'too_clever' : n <= 999n ? 'schooler' : n <= 9999n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n}² = ${sq}, and ${left} + ${right} = ${n}.`);
        }
      }
      return no(`${n}² = ${sq} cannot be split into two parts summing to ${n}.`);
    },
  },

  smith: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 4n) return no('Smith numbers are composite integers (starting at 4, 22, 27, 58, …).');
      if (isPrime(n)) return no(`${n} is prime; Smith numbers must be composite.`);
      const dsum = (x: bigint | number) => [...x.toString()].reduce((acc, ch) => acc + Number(ch), 0);
      const f = factorize(n);
      const lhs = dsum(n);
      const rhs = f.reduce((acc, [p, e]) => acc + dsum(p) * e, 0);
      if (lhs !== rhs) return no(`Digit sum of ${n} is ${lhs}, while its prime factors' digits sum to ${rhs}.`);
      const tier: Tier = n <= 27n ? 'plankton' : n <= 94n ? 'too_clever' : n <= 350n ? 'schooler' : n <= 1000n ? 'rare' : n <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${f.map(([p, e]) => (e > 1 ? `${p}^${e}` : `${p}`)).join(' × ')}; both digit sums equal ${lhs}.`);
    },
  },

  achilles: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 72n) return no('Achilles numbers (powerful but not a perfect power) start at 72 = 2³ × 3².');
      const f = factorize(n);
      const bad = f.find(([, e]) => e < 2);
      if (bad) return no(`${n} is not powerful: ${bad[0]} divides ${n} only once.`);
      const g = f.reduce((acc, [, e]) => {
        let a = acc, b = e;
        while (b !== 0) { const t = a % b; a = b; b = t; }
        return a;
      }, 0);
      if (g > 1) return no(`${n} is a perfect ${g}th power, so it is not an Achilles number.`);
      const tier: Tier = n <= 200n ? 'plankton' : n <= 500n ? 'too_clever' : n <= 2000n ? 'schooler' : n <= 20000n ? 'rare' : n <= 200000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${f.map(([p, e]) => `${p}^${e}`).join(' × ')} (powerful, not a perfect power).`);
    },
  },

  palindrome: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive palindromes start at 1.');
      const s = n.toString();
      if (s !== [...s].reverse().join('')) return no(`${n} reads ${[...s].reverse().join('')} backwards.`);
      const len = s.length;
      const tier: Tier = len <= 2 ? 'plankton' : len === 3 ? 'too_clever' : len <= 5 ? 'schooler' : len <= 8 ? 'rare' : len <= 12 ? 'deep_cut' : 'krillion';
      return yes(tier, `${len}-digit palindrome.`);
    },
  },

  repdigit: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive repdigits start at 1.');
      const s = n.toString();
      if ([...s].some(ch => ch !== s[0])) return no(`${n} uses more than one distinct digit.`);
      const len = s.length;
      const tier: Tier = len <= 2 ? 'plankton' : len === 3 ? 'too_clever' : len <= 5 ? 'schooler' : len <= 8 ? 'rare' : len <= 12 ? 'deep_cut' : 'krillion';
      return yes(tier, `${len} copies of the digit ${s[0]} (${s[0]} × (10^${len} − 1)/9).`);
    },
  },

  centered_square: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Centered square numbers start at 1 (1, 5, 13, 25, 41, …).');
      // n = k^2 + (k-1)^2 = 2k^2 - 2k + 1 => 2n - 1 = (2k - 1)^2
      const d = 2n * n - 1n;
      const r = isqrt(d);
      if (r * r !== d || r % 2n === 0n) return no(`${n} is not a sum of two consecutive squares k² + (k − 1)².`);
      const k = (r + 1n) / 2n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 15n ? 'schooler' : k <= 40n ? 'rare' : k <= 120n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}² + ${k - 1n}² (C_4(${k})).`);
    },
  },

  automorphic: {
    arity: 1, max: 10n ** 24n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive automorphic numbers start at 1 (1, 5, 6, 25, 76, 376, 625, …).');
      const s = n.toString();
      const sq = (n * n).toString();
      if (!sq.endsWith(s)) return no(`${n}² = ${sq}, which does not end in ${s}.`);
      const len = s.length;
      const tier: Tier = len === 1 ? 'plankton' : len === 2 ? 'too_clever' : len === 3 ? 'schooler' : len === 4 ? 'rare' : len <= 6 ? 'deep_cut' : 'krillion';
      return yes(tier, `${n}² = ${sq}, ending in ${s} (mod 10^${len}).`);
    },
  },

  tribonacci: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive Tribonacci numbers start at 1 (1, 1, 2, 4, 7, 13, 24, 44, …).');
      let a = 1n, b = 1n, c = 2n, idx = 3;
      if (n === 1n) return yes('plankton', 'T_1 = T_2 = 1.');
      if (n === 2n) return yes('plankton', 'T_3 = 2.');
      while (c < n) { const nxt = a + b + c; a = b; b = c; c = nxt; idx++; }
      if (c !== n) return no(`${n} is not a Tribonacci number (nearest above is ${c}).`);
      const tier: Tier = idx <= 6 ? 'plankton' : idx <= 8 ? 'too_clever' : idx <= 11 ? 'schooler' : idx <= 16 ? 'rare' : idx <= 24 ? 'deep_cut' : 'krillion';
      return yes(tier, `T_${idx} = ${n} (each term is the sum of the previous three).`);
    },
  },

  octagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Octagonal numbers start at 1 (1, 8, 21, 40, 65, 96, …).');
      // n = k(3k - 2) => 3k^2 - 2k - n = 0 => disc = 4 + 12n = 4(3n + 1)
      const d = 3n * n + 1n;
      const r = isqrt(d);
      if (r * r !== d || (1n + r) % 3n !== 0n) return no(`${n} is not an octagonal number k(3k − 2).`);
      const k = (1n + r) / 3n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 35n ? 'rare' : k <= 100n ? 'deep_cut' : 'krillion';
      return yes(tier, `O_${k} = ${k}(3·${k} − 2) = ${n}.`);
    },
  },

  sum_of_two_cubes: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 2n) return no('Smallest sum of two positive cubes is 1³ + 1³ = 2.');
      const pairs: [bigint, bigint][] = [];
      let a = 1n;
      while (2n * a * a * a <= n) {
        const rem = n - a * a * a;
        // integer cube root of rem via Newton's method
        let b = BigInt(Math.round(Math.cbrt(Number(rem))));
        if (b < 1n) b = 1n;
        while ((b + 1n) ** 3n <= rem) b++;
        while (b ** 3n > rem && b > 1n) b--;
        if (b >= a && b ** 3n === rem) pairs.push([a, b]);
        a++;
      }
      if (!pairs.length) return no(`${n} cannot be written as a³ + b³ with positive integers a, b.`);
      const rep = pairs.map(([x, y]) => `${x}³ + ${y}³`).join(' = ');
      const tier: Tier = pairs.length >= 2 ? 'krillion'
        : n <= 35n ? 'plankton' : n <= 135n ? 'too_clever' : n <= 1000n ? 'schooler' : n <= 10000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${rep}${pairs.length >= 2 ? ' (taxicab number!)' : ''}.`);
    },
  },

  mersenne_number: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Mersenne numbers 2^k − 1 start at 1 (1, 3, 7, 15, 31, …).');
      const m = n + 1n;
      if ((m & (m - 1n)) !== 0n) return no(`${n} is not of the form 2^k − 1.`);
      let k = 0n, x = m;
      while (x > 1n) { x >>= 1n; k++; }
      const prime = isPrime(n);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 12n ? 'schooler' : k <= 19n ? 'rare' : (prime && k >= 31n) ? 'krillion' : k <= 30n ? 'deep_cut' : 'krillion';
      return yes(tier, `M_${k} = 2^${k} − 1 = ${n}${prime ? ' (Mersenne prime!)' : ''}.`);
    },
  },

  sum_of_two_squares: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 2n) return no('Smallest sum of two positive squares is 1² + 1² = 2.');
      const f = factorize(n);
      for (const [p, e] of f) {
        if (p % 4 === 3 && e % 2 === 1) {
          return no(`${n} has prime factor ${p} ≡ 3 (mod 4) to an odd power (${e}), so it is not a sum of two squares.`);
        }
      }
      // Check it isn't ONLY 0^2 + k^2 (need two POSITIVE squares)
      let found: [bigint, bigint] | null = null;
      let count = 0;
      const lim = isqrt(n / 2n);
      if (lim <= 50000n) {
        for (let a = 1n; a <= lim; a++) {
          const rem = n - a * a;
          const b = isqrt(rem);
          if (b >= a && b * b === rem) {
            if (!found) found = [a, b];
            count++;
          }
        }
        if (!found) return no(`${n} is a square with no representation as a² + b² for positive a, b.`);
      } else {
        // Large valid number: check it's not a pure square with no 1 mod 4 prime factor
        const has1Mod4 = f.some(([p]) => p % 4 === 1);
        const r = isqrt(n);
        if (r * r === n && !has1Mod4) return no(`${n} = ${r}² cannot be written as a² + b² with positive a, b.`);
      }
      const tier: Tier = count >= 3 ? 'krillion'
        : n <= 20n ? 'plankton' : n <= 65n ? 'too_clever' : n <= 500n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, found ? `${n} = ${found[0]}² + ${found[1]}²${count >= 2 ? ` (${count} ways)` : ''}.` : `${n} is a sum of two positive squares (by Fermat's two-square theorem).`);
    },
  },

  deficient: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 1n) return no('Deficient numbers are positive integers.');
      const f = factorize(n);
      let sigma = 1n;
      for (const [p, e] of f) {
        const bp = BigInt(p);
        let term = 1n, pk = 1n;
        for (let i = 0; i < e; i++) { pk *= bp; term += pk; }
        sigma *= term;
      }
      if (sigma >= 2n * n) {
        return no(`${n} has σ(${n}) = ${sigma} ≥ 2×${n} (${sigma === 2n * n ? 'perfect' : 'abundant'}).`);
      }
      const oddComp = n % 2n === 1n && !isPrime(n) && n > 1n;
      const tier: Tier = n <= 10n ? 'plankton' : n <= 50n ? 'too_clever' : n <= 500n ? 'schooler' : n <= 5000n ? 'rare' : (oddComp && n > 100000n) ? 'krillion' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `σ(${n}) = ${sigma} < ${2n * n} (deficiency ${2n * n - sigma}).`);
    },
  },

  pell: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive Pell numbers start at 1 (1, 2, 5, 12, 29, 70, …).');
      let a = 0n, b = 1n, idx = 1;
      while (b < n) {
        const next = 2n * b + a;
        a = b; b = next; idx++;
      }
      if (b !== n) return no(`${n} is not a Pell number (P_n = 2P_{n−1} + P_{n−2}).`);
      const tier: Tier = idx <= 4 ? 'plankton' : idx <= 7 ? 'too_clever' : idx <= 11 ? 'schooler' : idx <= 16 ? 'rare' : idx <= 22 ? 'deep_cut' : 'krillion';
      return yes(tier, `P_${idx} = ${n}.`);
    },
  },

  power_of_two: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Powers of 2 start at 2^0 = 1.');
      if ((n & (n - 1n)) !== 0n) return no(`${n} is not a power of 2.`);
      let k = 0n, x = n;
      while (x > 1n) { x >>= 1n; k++; }
      const tier: Tier = k <= 6n ? 'plankton' : k <= 10n ? 'too_clever' : k <= 16n ? 'schooler' : k <= 24n ? 'rare' : k <= 36n ? 'deep_cut' : 'krillion';
      return yes(tier, `2^${k} = ${n}.`);
    },
  },

  factorial: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Factorials start at 0! = 1! = 1.');
      let cur = 1n, k = 1n;
      while (cur < n) { k++; cur *= k; }
      if (cur !== n) return no(`${n} is not a factorial n!.`);
      const tier: Tier = k <= 5n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 10n ? 'schooler' : k <= 13n ? 'rare' : k <= 17n ? 'deep_cut' : 'krillion';
      return yes(tier, `${k}! = ${n}.`);
    },
  },

  perfect_cube: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive perfect cubes start at 1³ = 1.');
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < n) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === n) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 20n ? 'schooler' : mid <= 50n ? 'rare' : mid <= 120n ? 'deep_cut' : 'krillion';
          return yes(tier, `${mid}³ = ${n}.`);
        }
        if (c < n) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a perfect cube n³.`);
    },
  },

  perfect_square: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive perfect squares start at 1² = 1.');
      const r = isqrt(n);
      if (r * r !== n) return no(`${n} is not a perfect square n².`);
      const tier: Tier = r <= 10n ? 'plankton' : r <= 25n ? 'too_clever' : r <= 60n ? 'schooler' : r <= 200n ? 'rare' : r <= 1000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${r}² = ${n}.`);
    },
  },

  power_of_three: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Powers of 3 start at 3^0 = 1.');
      let x = n, k = 0n;
      while (x % 3n === 0n) { x /= 3n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 3.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 13n ? 'rare' : k <= 18n ? 'deep_cut' : 'krillion';
      return yes(tier, `3^${k} = ${n}.`);
    },
  },

  four_divisors: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 6n) return no('Smallest positive integer with 4 divisors is 6 (1, 2, 3, 6).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 4) return no(`${n} has ${tau} positive divisors, not 4.`);
      const isCube = f.length === 1 && f[0][1] === 3;
      const desc = isCube ? `${f[0][0]}³` : `${f[0][0]} × ${f[1][0]}`;
      const tier: Tier = n <= 15n ? 'plankton' : n <= 50n ? 'too_clever' : n <= 300n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 4 positive divisors.`);
    },
  },

  square_plus_one: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k² + 1 (k ≥ 1) start at 2 (2, 5, 10, 17, 26, …).');
      const m = n - 1n;
      const r = isqrt(m);
      if (r * r !== m) return no(`${n} − 1 = ${m} is not a perfect square.`);
      const prime = isPrime(n);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}² + 1${prime ? ' (prime!)' : ''}.`);
    },
  },

  three_divisors: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 4n) return no('Smallest positive integer with 3 divisors is 4 = 2² (divisors 1, 2, 4).');
      const r = isqrt(n);
      if (r * r !== n || !isPrime(r)) {
        return no(`${n} does not have 3 positive divisors (only squares of primes p² do!).`);
      }
      const tier: Tier = r <= 7n ? 'plankton' : r <= 19n ? 'too_clever' : r <= 53n ? 'schooler' : r <= 200n ? 'rare' : r <= 1000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}² (prime square, divisors 1, ${r}, ${n}).`);
    },
  },

  binary_palindrome: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive binary palindromes start at 1 (1_2, 11_2, 101_2, 111_2, …).');
      const bin = n.toString(2);
      const revBin = [...bin].reverse().join('');
      if (bin !== revBin) return no(`${n} in binary is ${bin}_2, which is not a palindrome.`);
      const dec = n.toString(10);
      const both = dec.length >= 2 && dec === [...dec].reverse().join('');
      const tier: Tier = (both && n >= 500n) ? 'krillion'
        : n <= 15n ? 'plankton' : n <= 63n ? 'too_clever' : n <= 511n ? 'schooler' : n <= 8191n ? 'rare' : n <= 1000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${bin}₂${both ? ' (palindrome in BOTH base 10 and base 2!)' : ''}.`);
    },
  },

  power_of_five: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Powers of 5 start at 5^0 = 1.');
      let x = n, k = 0n;
      while (x % 5n === 0n) { x /= 5n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 5.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 16n ? 'deep_cut' : 'krillion';
      return yes(tier, `5^${k} = ${n}.`);
    },
  },

  square_minus_one: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 3n) return no('Positive numbers of the form k² − 1 (k ≥ 2) start at 3 (3, 8, 15, 24, 35, …).');
      const m = n + 1n;
      const r = isqrt(m);
      if (r * r !== m) return no(`${n} + 1 = ${m} is not a perfect square.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}² − 1 = (${r - 1n})(${r + 1n}).`);
    },
  },

  not_sum_of_three_squares: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 7n) return no(`${n} can be written as a sum of 3 squares (smallest impossible is 7).`);
      let x = n, a = 0n;
      while (x % 4n === 0n) { x /= 4n; a++; }
      if (x % 8n !== 7n) {
        return no(`By Legendre's Three-Square Theorem, ${n} IS a sum of 3 squares (not of the form 4^a(8b+7)).`);
      }
      const b = (x - 7n) / 8n;
      const tier: Tier = (a === 0n && n <= 31n) ? 'plankton' : n <= 100n ? 'too_clever' : (a >= 1n && n <= 500n) ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 4^${a}·(8·${b} + 7) — cannot be a sum of 3 squares (Legendre).`);
    },
  },

  pythagorean_hypotenuse: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 5n) return no('Smallest Pythagorean hypotenuse is 5 (3² + 4² = 5²).');
      const f = factorize(n);
      const p1 = f.find(([p]) => p % 4 === 1);
      if (!p1) return no(`${n} has no prime factor ≡ 1 (mod 4), so it cannot be a Pythagorean hypotenuse.`);
      const tier: Tier = n <= 25n ? 'plankton' : n <= 65n ? 'too_clever' : n <= 250n ? 'schooler' : n <= 2000n ? 'rare' : n <= 50000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} is divisible by ${p1[0]} ≡ 1 (mod 4) — valid Pythagorean hypotenuse!`);
    },
  },

  sum_of_two_powers_of_two: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 3n) return no('Sums of two distinct powers of 2 start at 2^1 + 2^0 = 3.');
      const bin = n.toString(2);
      const bits: number[] = [];
      for (let i = 0; i < bin.length; i++) {
        if (bin[i] === '1') bits.push(bin.length - 1 - i);
      }
      if (bits.length !== 2) {
        return no(`${n} = ${bin}₂ has ${bits.length} one-bits in binary, not 2.`);
      }
      const [a, b] = bits;
      const tier: Tier = a <= 4 ? 'plankton' : a <= 7 ? 'too_clever' : a <= 11 ? 'schooler' : a <= 16 ? 'rare' : a <= 24 ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${a} + 2^${b} (${bin}₂).`);
    },
  },

  odd_square: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive odd squares start at 1² = 1.');
      if (n % 2n === 0n) return no(`${n} is even (odd squares are always ≡ 1 mod 8!).`);
      const r = isqrt(n);
      if (r * r !== n) return no(`${n} is not a perfect square.`);
      const tier: Tier = r <= 9n ? 'plankton' : r <= 25n ? 'too_clever' : r <= 65n ? 'schooler' : r <= 200n ? 'rare' : r <= 1000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}² (≡ 1 mod 8).`);
    },
  },

  sum_of_cubes: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Sums of consecutive cubes 1³ + 2³ + … + k³ start at 1 (1, 9, 36, 100, 225, …).');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} is not a perfect square — by Nicomachus's theorem, ∑_{i=1}^k i³ = (k(k+1)/2)² is always a squared triangular number!`);
      const disc = 1n + 8n * s;
      const d = isqrt(disc);
      if (d * d !== disc || (d - 1n) % 2n !== 0n) {
        return no(`${n} = ${s}², but ${s} is not a triangular number k(k+1)/2.`);
      }
      const k = (d - 1n) / 2n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 8n ? 'too_clever' : k <= 15n ? 'schooler' : k <= 35n ? 'rare' : k <= 100n ? 'deep_cut' : 'krillion';
      return yes(tier, `1³ + 2³ + … + ${k}³ = ${s}² = ${n}.`);
    },
  },

  product_of_three_consecutive: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 6n) return no('Products of 3 consecutive positive integers start at 1·2·3 = 6.');
      let lo = 1n, hi = 1n;
      while (hi * (hi + 1n) * (hi + 2n) < n) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p = mid * (mid + 1n) * (mid + 2n);
        if (p === n) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 80n ? 'rare' : mid <= 300n ? 'deep_cut' : 'krillion';
          return yes(tier, `${mid} × ${mid + 1n} × ${mid + 2n} = ${n}.`);
        }
        if (p < n) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a product of 3 consecutive positive integers m(m+1)(m+2).`);
    },
  },

  prime_1_mod_4: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 5n) return no('Primes ≡ 1 (mod 4) start at 5 (5, 13, 17, 29, 37, …).');
      if (n % 4n !== 1n) return no(`${n} ≡ ${n % 4n} (mod 4), not 1 (mod 4).`);
      if (!isPrime(n)) return no(`${n} ≡ 1 (mod 4), but ${n} is composite.`);
      const tier: Tier = n <= 41n ? 'plankton' : n <= 113n ? 'too_clever' : n <= 500n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} is prime and ≡ 1 (mod 4) — uniquely a sum of two squares!`);
    },
  },

  prime_3_mod_4: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 3n) return no('Primes ≡ 3 (mod 4) start at 3 (3, 7, 11, 19, 23, …).');
      if (n % 4n !== 3n) return no(`${n} ≡ ${n % 4n} (mod 4), not 3 (mod 4).`);
      if (!isPrime(n)) return no(`${n} ≡ 3 (mod 4), but ${n} is composite.`);
      const tier: Tier = n <= 31n ? 'plankton' : n <= 83n ? 'too_clever' : n <= 400n ? 'schooler' : n <= 5000n ? 'rare' : n <= 100000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} is prime and ≡ 3 (mod 4) — stays prime in the Gaussian integers Z[i]!`);
    },
  },

  power_of_two_plus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form 2^k + 1 (k ≥ 0) start at 2 (2, 3, 5, 9, 17, 33, …).');
      const m = n - 1n;
      if ((m & (m - 1n)) !== 0n) return no(`${n} − 1 = ${m} is not a power of 2.`);
      let k = 0n, x = m;
      while (x > 1n) { x >>= 1n; k++; }
      const prime = isPrime(n);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 12n ? 'schooler' : k <= 18n ? 'rare' : k <= 28n ? 'deep_cut' : 'krillion';
      return yes(tier, `2^${k} + 1 = ${n}${prime ? ' (Fermat prime!)' : ''}.`);
    },
  },

  fourth_power: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive fourth powers start at 1⁴ = 1 (1, 16, 81, 256, 625, …).');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} is not a perfect fourth power n⁴.`);
      const r = isqrt(s);
      if (r * r !== s) return no(`${n} = ${s}², but ${s} is not a perfect square.`);
      const tier: Tier = r <= 4n ? 'plankton' : r <= 8n ? 'too_clever' : r <= 15n ? 'schooler' : r <= 35n ? 'rare' : r <= 100n ? 'deep_cut' : 'krillion';
      return yes(tier, `${r}⁴ = ${n}.`);
    },
  },

  square_pyramidal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Square pyramidal numbers 1² + 2² + … + k² start at 1 (1, 5, 14, 30, 55, …).');
      const target = 6n * n;
      let lo = 1n, hi = 1n;
      while (hi * (hi + 1n) * (2n * hi + 1n) < target) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const val = mid * (mid + 1n) * (2n * mid + 1n);
        if (val === target) {
          const cannon = mid === 24n;
          const tier: Tier = cannon ? 'krillion'
            : mid <= 4n ? 'plankton' : mid <= 8n ? 'too_clever' : mid <= 15n ? 'schooler' : mid <= 40n ? 'rare' : mid <= 150n ? 'deep_cut' : 'krillion';
          return yes(tier, `1² + 2² + … + ${mid}² = ${n}${cannon ? ' = 70² (Lucas Cannonball coincidence!)' : ''}.`);
        }
        if (val < target) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a square pyramidal number k(k+1)(2k+1)/6.`);
    },
  },

  sixth_power: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive sixth powers (both a square and a cube!) start at 1⁶ = 1.');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} is not a perfect square, so it cannot be a sixth power k⁶.`);
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < s) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === s) {
          const tier: Tier = mid <= 3n ? 'plankton' : mid <= 6n ? 'too_clever' : mid <= 10n ? 'schooler' : mid <= 25n ? 'rare' : mid <= 80n ? 'deep_cut' : 'krillion';
          return yes(tier, `${mid}⁶ = ${s}² = ${mid * mid}³ = ${n}.`);
        }
        if (c < s) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} = ${s}², but ${s} is not a perfect cube.`);
    },
  },

  cube_plus_one: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k³ + 1 (k ≥ 1) start at 2 (2, 9, 28, 65, 126, …).');
      const m = n - 1n;
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 9n ? 'too_clever' : mid <= 20n ? 'schooler' : mid <= 50n ? 'rare' : mid <= 150n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ + 1 = (${mid + 1n})(${mid * mid - mid + 1n}).`);
        }
        if (c < m) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} − 1 = ${m} is not a perfect cube.`);
    },
  },

  cube_minus_one: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 7n) return no('Positive numbers of the form k³ − 1 (k ≥ 2) start at 7 (7, 26, 63, 124, …).');
      const m = n + 1n;
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 9n ? 'too_clever' : mid <= 20n ? 'schooler' : mid <= 50n ? 'rare' : mid <= 150n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ − 1 = (${mid - 1n})(${mid * mid + mid + 1n}).`);
        }
        if (c < m) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} + 1 = ${m} is not a perfect cube.`);
    },
  },

  sum_of_two_consecutive_cubes: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 9n) return no('Sums of two consecutive positive cubes k³ + (k+1)³ start at 1³ + 2³ = 9.');
      let lo = 1n, hi = 1n;
      while (hi * hi * hi + (hi + 1n) * (hi + 1n) * (hi + 1n) < n) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const s = mid * mid * mid + (mid + 1n) * (mid + 1n) * (mid + 1n);
        if (s === n) {
          const tier: Tier = mid <= 3n ? 'plankton' : mid <= 8n ? 'too_clever' : mid <= 16n ? 'schooler' : mid <= 45n ? 'rare' : mid <= 150n ? 'deep_cut' : 'krillion';
          return yes(tier, `${mid}³ + ${mid + 1n}³ = ${n}.`);
        }
        if (s < n) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not of the form k³ + (k+1)³.`);
    },
  },

  sum_of_three_consecutive_squares: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 14n) return no('Sums of three consecutive positive squares (k−1)² + k² + (k+1)² start at 1² + 2² + 3² = 14.');
      if ((n - 2n) % 3n !== 0n) return no(`${n} is not ≡ 2 (mod 3), so it cannot equal 3k² + 2.`);
      const k2 = (n - 2n) / 3n;
      const k = isqrt(k2);
      if (k * k !== k2 || k < 2n) return no(`(${n} − 2)/3 = ${k2} is not a perfect square k² (k ≥ 2).`);
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${k - 1n}² + ${k}² + ${k + 1n}² = ${n}${k === 11n ? ' = 13² + 14² (days in a year!)' : ''}.`);
    },
  },

  zuckerman: {
    arity: 1, max: 10n ** 18n,
    judge: ([n]) => {
      if (n < 1n) return no('Zuckerman numbers are positive integers divisible by the product of their digits.');
      const s = n.toString();
      if (s.includes('0')) return no(`${n} contains the digit 0, so its digit product is 0 (cannot divide ${n}).`);
      let prod = 1n;
      for (const ch of s) prod *= BigInt(ch.charCodeAt(0) - 48);
      if (n % prod !== 0n) return no(`Digit product of ${n} is ${prod}, which does not divide ${n}.`);
      const tier: Tier = n <= 36n ? 'plankton' : n <= 315n ? 'too_clever' : n <= 2000n ? 'schooler' : n <= 50000n ? 'rare' : n <= 1000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} is divisible by its digit product ${prod} (${n} / ${prod} = ${n / prod}).`);
    },
  },

  central_binomial: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Central binomial coefficients C(2k, k) start at C(0, 0) = 1 (1, 2, 6, 20, 70, 252, …).');
      let c = 1n, k = 0n;
      while (c < n) {
        k++;
        c = (c * 2n * (2n * k - 1n)) / k;
      }
      if (c !== n) return no(`${n} is not a central binomial coefficient C(2k, k).`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 10n ? 'schooler' : k <= 15n ? 'rare' : k <= 25n ? 'deep_cut' : 'krillion';
      return yes(tier, `C(${2n * k}, ${k}) = ${n}.`);
    },
  },

  five_divisors: {
    arity: 1, max: 10n ** 24n,
    judge: ([n]) => {
      if (n < 16n) return no('Smallest positive integer with exactly 5 positive divisors is 16 = 2⁴ (divisors 1, 2, 4, 8, 16).');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} does not have 5 positive divisors (only prime fourth powers p⁴ do!).`);
      const p = isqrt(s);
      if (p * p !== s || !isPrime(p)) return no(`${n} is not a prime fourth power p⁴, so it does not have 5 divisors.`);
      const tier: Tier = p <= 5n ? 'plankton' : p <= 11n ? 'too_clever' : p <= 23n ? 'schooler' : p <= 67n ? 'rare' : p <= 250n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${p}⁴ has exactly 5 positive divisors (1, ${p}, ${p * p}, ${p * p * p}, ${n}).`);
    },
  },

  power_of_ten: {
    arity: 1, max: 10n ** 40n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 10 start at 10^0 = 1 (1, 10, 100, 1000, …).');
      const s = n.toString();
      if (s[0] !== '1' || s.slice(1).split('').some(ch => ch !== '0')) {
        return no(`${n} is not a power of 10.`);
      }
      const k = s.length - 1;
      const tier: Tier = k <= 4 ? 'plankton' : k <= 7 ? 'too_clever' : k <= 12 ? 'schooler' : k <= 18 ? 'rare' : k <= 26 ? 'deep_cut' : 'krillion';
      return yes(tier, `10^${k} = ${n}.`);
    },
  },

  omega_two: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 6n) return no('Smallest positive integer with 2 distinct prime factors is 6 = 2 × 3.');
      const f = factorize(n);
      if (f.length !== 2) return no(`${n} has ${f.length} distinct prime factor${f.length === 1 ? '' : 's'}, not 2.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 30n ? 'plankton' : n <= 150n ? 'too_clever' : n <= 1000n ? 'schooler' : n <= 20000n ? 'rare' : n <= 500000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 2 distinct prime factors (${f[0][0]} and ${f[1][0]}).`);
    },
  },

  power_of_seven: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 7 start at 7^0 = 1 (1, 7, 49, 343, 2401, …).');
      let x = n, k = 0n;
      while (x % 7n === 0n) { x /= 7n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 7.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 18n ? 'deep_cut' : 'krillion';
      return yes(tier, `7^${k} = ${n}.`);
    },
  },

  six_divisors: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 12n) return no('Smallest positive integer with 6 positive divisors is 12 = 2² × 3.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 6) return no(`${n} has ${tau} positive divisors, not 6 (needs p⁵ or p²q).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 45n ? 'plankton' : n <= 150n ? 'too_clever' : n <= 1000n ? 'schooler' : n <= 15000n ? 'rare' : n <= 250000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 6 positive divisors.`);
    },
  },

  eight_divisors: {
    arity: 1, max: 10n ** 12n,
    judge: ([n]) => {
      if (n < 24n) return no('Smallest positive integer with 8 positive divisors is 24 = 2³ × 3.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 8) return no(`${n} has ${tau} positive divisors, not 8 (needs p⁷, p³q, or pqr).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 70n ? 'plankton' : n <= 200n ? 'too_clever' : n <= 1500n ? 'schooler' : n <= 25000n ? 'rare' : n <= 400000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 8 positive divisors.`);
    },
  },

  fifth_power: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive fifth powers start at 1⁵ = 1 (1, 32, 243, 1024, 3125, …).');
      let lo = 1n, hi = 1n;
      while (hi ** 5n < n) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p5 = mid ** 5n;
        if (p5 === n) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 8n ? 'too_clever' : mid <= 15n ? 'schooler' : mid <= 35n ? 'rare' : mid <= 100n ? 'deep_cut' : 'krillion';
          return yes(tier, `${mid}⁵ = ${n} (note: same last digit as ${mid}!).`);
        }
        if (p5 < n) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a perfect fifth power k⁵.`);
    },
  },

  sum_of_two_powers_of_three: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 4n) return no('Sums of two distinct powers of 3 start at 3^1 + 3^0 = 4.');
      const t = n.toString(3);
      if (t.includes('2')) return no(`${n} = ${t}₃ has a digit 2 in base 3, so it is not a sum of distinct powers of 3.`);
      const exps: number[] = [];
      for (let i = 0; i < t.length; i++) {
        if (t[i] === '1') exps.push(t.length - 1 - i);
      }
      if (exps.length !== 2) return no(`${n} = ${t}₃ has ${exps.length} nonzero base-3 digits, not 2.`);
      const [a, b] = exps;
      const tier: Tier = a <= 3 ? 'plankton' : a <= 5 ? 'too_clever' : a <= 8 ? 'schooler' : a <= 12 ? 'rare' : a <= 18 ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 3^${a} + 3^${b} (${t}₃).`);
    },
  },

  diff_consecutive_cubes: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Differences of consecutive cubes k³ − (k−1)³ start at 1³ − 0³ = 1 (1, 7, 19, 37, 61, …).');
      if (n === 1n) return yes('plankton', '1 = 1³ − 0³ (first centered hexagonal number).');
      if ((n - 1n) % 3n !== 0n) return no(`${n} is not ≡ 1 (mod 3), so it cannot equal k³ − (k−1)³ = 3k(k−1) + 1.`);
      const d = 12n * n - 3n;
      const r = isqrt(d);
      if (r * r !== d || (3n + r) % 6n !== 0n) return no(`${n} is not a difference of two consecutive cubes k³ − (k−1)³.`);
      const k = (3n + r) / 6n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 9n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 60n ? 'rare' : k <= 250n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}³ − ${k - 1n}³ (centered hexagonal #${k}).`);
    },
  },

  seven_divisors: {
    arity: 1, max: 10n ** 24n,
    judge: ([n]) => {
      if (n < 64n) return no('Smallest positive integer with 7 positive divisors is 64 = 2⁶.');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} does not have 7 positive divisors (only prime sixth powers p⁶ do!).`);
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < s) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === s) {
          if (!isPrime(mid)) return no(`${n} = ${mid}⁶, but ${mid} is not prime (so it has > 7 divisors).`);
          const tier: Tier = mid <= 3n ? 'plankton' : mid <= 7n ? 'too_clever' : mid <= 13n ? 'schooler' : mid <= 29n ? 'rare' : mid <= 79n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}⁶ has exactly 7 positive divisors (1, ${mid}, …, ${n}).`);
        }
        if (c < s) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a prime sixth power p⁶, so it does not have 7 divisors.`);
    },
  },

  power_of_six: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 6 start at 6^0 = 1 (1, 6, 36, 216, 1296, …).');
      let x = n, k = 0n;
      while (x % 6n === 0n) { x /= 6n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 6.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 18n ? 'deep_cut' : 'krillion';
      return yes(tier, `6^${k} = ${n}.`);
    },
  },

  product_of_consecutive_primes: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 6n) return no('Products of two consecutive primes start at 2 × 3 = 6 (6, 15, 35, 77, 143, …).');
      const r = isqrt(n);
      let p = r;
      while (p >= 2n && !isPrime(p)) p--;
      if (p < 2n || n % p !== 0n) return no(`${n} is not a product of two consecutive primes p_k × p_{k+1}.`);
      const q = n / p;
      if (q <= p || !isPrime(q)) return no(`${n} is not a product of two consecutive primes.`);
      for (let x = p + 1n; x < q; x++) {
        if (isPrime(x)) return no(`${n} = ${p} × ${q}, but ${x} is a prime between them (not consecutive!).`);
      }
      const tier: Tier = p <= 11n ? 'plankton' : p <= 29n ? 'too_clever' : p <= 79n ? 'schooler' : p <= 250n ? 'rare' : p <= 1500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${p} × ${q} (consecutive primes!).`);
    },
  },

  factorial_plus_one: {
    arity: 1, max: 10n ** 40n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k! + 1 (k ≥ 1) start at 1! + 1 = 2 (2, 3, 7, 25, 121, 721, 5041, …).');
      const target = n - 1n;
      let f = 1n, k = 1n;
      while (f < target) {
        k++;
        f *= k;
      }
      if (f !== target) return no(`${n} − 1 = ${target} is not a factorial k!.`);
      const brocard = k === 4n || k === 5n || k === 7n;
      const tier: Tier = k <= 4n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 13n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}! + 1${brocard ? ` = ${isqrt(n)}² (Brocard's problem solution!)` : ''}.`);
    },
  },

  factorial_minus_one: {
    arity: 1, max: 10n ** 40n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive numbers of the form k! − 1 (k ≥ 2) start at 2! − 1 = 1 (1, 5, 23, 119, 719, 5039, …).');
      const target = n + 1n;
      let f = 1n, k = 1n;
      while (f < target) {
        k++;
        f *= k;
      }
      if (f !== target || k < 2n) return no(`${n} + 1 = ${target} is not a factorial k! (k ≥ 2).`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 13n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}! − 1${n <= 10n ** 12n && isPrime(n) ? ' (factorial prime!)' : ''}.`);
    },
  },

  lazy_caterer: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Lazy Caterer numbers k(k+1)/2 + 1 start at 1 (1, 2, 4, 7, 11, 16, 22, …).');
      const d = 8n * (n - 1n) + 1n;
      const r = isqrt(d);
      if (r * r !== d || (r - 1n) % 2n !== 0n) return no(`${n} is not a Lazy Caterer number k(k+1)/2 + 1.`);
      const k = (r - 1n) / 2n;
      const tier: Tier = k <= 6n ? 'plankton' : k <= 15n ? 'too_clever' : k <= 40n ? 'schooler' : k <= 150n ? 'rare' : k <= 1000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}×${k + 1n}/2 + 1 (max pizza slices from ${k} straight cuts!).`);
    },
  },

  power_of_four: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 4 start at 4^0 = 1 (1, 4, 16, 64, 256, 1024, …).');
      let x = n, k = 0n;
      while ((x & 3n) === 0n) { x >>= 2n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 4.`);
      const tier: Tier = k <= 5n ? 'plankton' : k <= 9n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 20n ? 'rare' : k <= 30n ? 'deep_cut' : 'krillion';
      return yes(tier, `4^${k} = 2^${2n * k} = ${n}.`);
    },
  },

  cake_number: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Cake numbers (k³ + 5k + 6)/6 start at 1 (1, 2, 4, 8, 15, 26, 42, 64, …).');
      const target = 6n * n;
      let lo = 0n, hi = 1n;
      while (hi * hi * hi + 5n * hi + 6n < target) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const val = mid * mid * mid + 5n * mid + 6n;
        if (val === target) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 75n ? 'rare' : mid <= 300n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = (${mid}³ + 5×${mid} + 6)/6 (max 3D cake pieces from ${mid} plane cuts!).`);
        }
        if (val < target) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not a Cake number (k³ + 5k + 6)/6.`);
    },
  },

  power_of_eight: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 8 start at 8^0 = 1 (1, 8, 64, 512, 4096, 32768, …).');
      let x = n, k = 0n;
      while ((x & 7n) === 0n) { x >>= 3n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 8.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 11n ? 'schooler' : k <= 16n ? 'rare' : k <= 24n ? 'deep_cut' : 'krillion';
      return yes(tier, `8^${k} = 2^${3n * k} = ${n}.`);
    },
  },

  sum_of_three_powers_of_two: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 7n) return no('Sums of 3 distinct powers of 2 start at 4 + 2 + 1 = 7 (7, 11, 13, 14, 19, 21, …).');
      const b = n.toString(2);
      const exps: number[] = [];
      for (let i = 0; i < b.length; i++) {
        if (b[i] === '1') exps.push(b.length - 1 - i);
      }
      if (exps.length !== 3) return no(`${n} = ${b}₂ has ${exps.length} ones in binary, not 3.`);
      const [a, m, c] = exps;
      const tier: Tier = a <= 5 ? 'plankton' : a <= 9 ? 'too_clever' : a <= 15 ? 'schooler' : a <= 24 ? 'rare' : a <= 40 ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${a} + 2^${m} + 2^${c} (${b}₂).`);
    },
  },

  power_of_nine: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 9 start at 9^0 = 1 (1, 9, 81, 729, 6561, …).');
      let x = n, k = 0n;
      while (x % 9n === 0n) { x /= 9n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 9.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 14n ? 'rare' : k <= 22n ? 'deep_cut' : 'krillion';
      return yes(tier, `9^${k} = 3^${2n * k} = ${n}.`);
    },
  },

  repunit: {
    arity: 1, max: 10n ** 40n,
    judge: ([n]) => {
      if (n < 1n) return no('Base-10 repunits R_k = (10^k − 1)/9 start at 1 (1, 11, 111, 1111, …).');
      const s = n.toString();
      if (s.split('').some(ch => ch !== '1')) return no(`${n} is not a base-10 repunit (all digits must be 1).`);
      const k = s.length;
      const repPrime = k === 2 || k === 19 || k === 23;
      const tier: Tier = k <= 4 ? 'plankton' : k <= 8 ? 'too_clever' : k <= 14 ? 'schooler' : k <= 20 ? 'rare' : k <= 28 ? 'deep_cut' : 'krillion';
      return yes(tier, `R_${k} = (10^${k} − 1)/9 (${k} ones${repPrime ? ' — repunit PRIME!' : ''}).`);
    },
  },

  nine_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 36n) return no('Smallest positive integer with 9 positive divisors is 36 = 2² × 3².');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} is not a perfect square, so it has an even number of divisors (not 9).`);
      const f = factorize(s);
      let tau = 1;
      for (const [, e] of f) tau *= (2 * e + 1);
      if (tau !== 9) return no(`${n} has ${tau} positive divisors, not 9 (needs p⁸ or p²q²).`);
      const desc = f.map(([p, e]) => `${p}^${2 * e}`).join(' × ');
      const tier: Tier = n <= 256n ? 'plankton' : n <= 1225n ? 'too_clever' : n <= 10000n ? 'schooler' : n <= 250000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} = ${s}² has exactly 9 positive divisors.`);
    },
  },

  centered_triangular: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Centered triangular numbers (3k² + 3k + 2)/2 start at 1 (1, 4, 10, 19, 31, 46, …).');
      const d = 24n * n - 15n;
      const r = isqrt(d);
      if (r * r !== d || (r - 3n) % 6n !== 0n) return no(`${n} is not a centered triangular number (3k² + 3k + 2)/2.`);
      const k = (r - 3n) / 6n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = (3×${k}² + 3×${k} + 2)/2 (centered triangular #${k + 1n}).`);
    },
  },

  sum_of_first_k_cubes: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Sums of the first k cubes 1³ + 2³ + … + k³ = (k(k+1)/2)² start at 1 (1, 9, 36, 100, 225, 441, 784, 1296, 2025, …).');
      const s = isqrt(n);
      if (s * s !== n) return no(`${n} is not a perfect square, so it cannot equal (k(k+1)/2)² (Nicomachus's Theorem!).`);
      const d = 8n * s + 1n;
      const r = isqrt(d);
      if (r * r !== d || (r - 1n) % 2n !== 0n) return no(`${n} = ${s}², but ${s} is not a triangular number k(k+1)/2.`);
      const k = (r - 1n) / 2n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 10n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 50n ? 'rare' : k <= 200n ? 'deep_cut' : 'krillion';
      return yes(tier, `1³ + 2³ + … + ${k}³ = ${s}² = ${n}${k === 9n ? ' (the year 2025!)' : ''}.`);
    },
  },

  ten_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 48n) return no('Smallest positive integer with 10 positive divisors is 48 = 2⁴ × 3.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 10) return no(`${n} has ${tau} positive divisors, not 10 (needs p⁹ or p⁴q).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 208n ? 'plankton' : n <= 1000n ? 'too_clever' : n <= 10000n ? 'schooler' : n <= 200000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 10 positive divisors.`);
    },
  },

  heptagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Heptagonal numbers k(5k−3)/2 start at 1 (1, 7, 18, 34, 55, 81, 112, …).');
      const d = 40n * n + 9n;
      const r = isqrt(d);
      if (r * r !== d || (r + 3n) % 10n !== 0n) return no(`${n} is not a heptagonal number k(5k−3)/2.`);
      const k = (r + 3n) / 10n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}(5×${k} − 3)/2 (heptagonal #${k}).`);
    },
  },

  centered_pentagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Centered pentagonal numbers (5k² + 5k + 2)/2 start at 1 (1, 6, 16, 31, 51, 76, …).');
      const d = 40n * n - 15n;
      const r = isqrt(d);
      if (r * r !== d || (r - 5n) % 10n !== 0n) return no(`${n} is not a centered pentagonal number (5k² + 5k + 2)/2.`);
      const k = (r - 5n) / 10n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = (5×${k}² + 5×${k} + 2)/2 (centered pentagonal #${k + 1n}).`);
    },
  },

  star_number: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Star numbers 6k(k − 1) + 1 start at 1 (1, 13, 37, 73, 121, 181, …).');
      const d = 24n * n + 12n;
      const r = isqrt(d);
      if (r * r !== d || (r + 6n) % 12n !== 0n) return no(`${n} is not a 6-pointed star number 6k(k − 1) + 1.`);
      const k = (r + 6n) / 12n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 6×${k}×${k - 1n} + 1 (star number #${k}).`);
    },
  },

  nonagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Nonagonal (9-gonal) numbers k(7k−5)/2 start at 1 (1, 9, 24, 46, 75, 111, …).');
      const d = 56n * n + 25n;
      const r = isqrt(d);
      if (r * r !== d || (r + 5n) % 14n !== 0n) return no(`${n} is not a nonagonal number k(7k−5)/2.`);
      const k = (r + 5n) / 14n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${k}(7×${k} − 5)/2 (nonagonal #${k}).`);
    },
  },

  decagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Decagonal (10-gonal) numbers 4k² − 3k start at 1 (1, 10, 27, 52, 85, 126, …).');
      const d = 16n * n + 9n;
      const r = isqrt(d);
      if (r * r !== d || (r + 3n) % 8n !== 0n) return no(`${n} is not a decagonal number 4k² − 3k.`);
      const k = (r + 3n) / 8n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 4×${k}² − 3×${k} (decagonal #${k}).`);
    },
  },

  octahedral: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Octahedral numbers k(2k² + 1)/3 start at 1 (1, 6, 19, 44, 85, 146, …).');
      const target = 3n * n;
      let lo = 1n, hi = 1n;
      while (hi * (2n * hi * hi + 1n) < target) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const val = mid * (2n * mid * mid + 1n);
        if (val === target) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 75n ? 'rare' : mid <= 300n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}(2×${mid}² + 1)/3 (octahedral #${mid}).`);
        }
        if (val < target) lo = mid + 1n;
        else hi = mid - 1n;
      }
      return no(`${n} is not an octahedral number k(2k² + 1)/3.`);
    },
  },

  power_of_twelve: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 12 start at 12^0 = 1 (1, 12, 144, 1728, 20736, …).');
      let x = n, k = 0n;
      while (x % 12n === 0n) { x /= 12n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 12.`);
      const note = k === 1n ? ' (a dozen!)' : k === 2n ? ' (a gross!)' : k === 3n ? ' (a great gross!)' : '';
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `12^${k} = ${n}${note}.`);
    },
  },

  power_of_eleven: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 11 start at 11^0 = 1 (1, 11, 121, 1331, 14641, …).');
      let x = n, k = 0n;
      while (x % 11n === 0n) { x /= 11n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 11.`);
      const pascal = k <= 4n ? ` (row ${k} of Pascal's Triangle!)` : '';
      const tier: Tier = k <= 4n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 14n ? 'rare' : k <= 22n ? 'deep_cut' : 'krillion';
      return yes(tier, `11^${k} = ${n}${pascal}.`);
    },
  },

  twelve_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 60n) return no('Smallest positive integer with 12 positive divisors is 60 = 2² × 3 × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 12) return no(`${n} has ${tau} positive divisors, not 12 (needs p¹¹, p⁵q, p³q², or p²qr).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 156n ? 'plankton' : n <= 600n ? 'too_clever' : n <= 5000n ? 'schooler' : n <= 100000n ? 'rare' : n <= 2000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 12 positive divisors.`);
    },
  },

  dodecagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Dodecagonal (12-gonal) numbers 5k² − 4k start at 1 (1, 12, 33, 64, 105, 156, …).');
      const d = 5n * n + 4n;
      const r = isqrt(d);
      if (r * r !== d || (r + 2n) % 5n !== 0n) return no(`${n} is not a dodecagonal number 5k² − 4k.`);
      const k = (r + 2n) / 5n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 5×${k}² − 4×${k} (dodecagonal #${k}).`);
    },
  },

  square_plus_two: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k² + 2 (k ≥ 1) start at 3 (3, 6, 11, 18, 27, 38, 51, …).');
      const s = isqrt(n - 2n);
      if (s * s !== n - 2n || s < 1n) return no(`${n} − 2 = ${n - 2n} is not a positive perfect square.`);
      const note = s === 5n ? ' (= 3³, the ONLY cube of the form k² + 2!)' : '';
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 2${note}.`);
    },
  },

  square_minus_two: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k² − 2 (k ≥ 2) start at 2 (2, 7, 14, 23, 34, 47, 62, …).');
      const s = isqrt(n + 2n);
      if (s * s !== n + 2n || s < 2n) return no(`${n} + 2 = ${n + 2n} is not a perfect square ≥ 4.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 2.`);
    },
  },

  sixteen_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 120n) return no('Smallest positive integer with 16 positive divisors is 120 = 2³ × 3 × 5 = 5!.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 16) return no(`${n} has ${tau} positive divisors, not 16 (needs p¹⁵, p⁷q, p³q³, p³qr, or pqrs).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 312n ? 'plankton' : n <= 1200n ? 'too_clever' : n <= 10000n ? 'schooler' : n <= 200000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 16 positive divisors.`);
    },
  },

  centered_heptagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Centered heptagonal numbers (7k² + 7k + 2)/2 start at 1 (1, 8, 22, 43, 71, 106, …).');
      const d = 56n * n - 7n;
      const r = isqrt(d);
      if (r * r !== d || (r - 7n) % 14n !== 0n) return no(`${n} is not a centered heptagonal number (7k² + 7k + 2)/2.`);
      const k = (r - 7n) / 14n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = (7×${k}² + 7×${k} + 2)/2 (centered heptagonal #${k + 1n}).`);
    },
  },

  power_of_thirteen: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 13 start at 13^0 = 1 (1, 13, 169, 2197, 28561, …).');
      let x = n, k = 0n;
      while (x % 13n === 0n) { x /= 13n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 13.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `13^${k} = ${n}.`);
    },
  },

  cullen: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 3n) return no('Cullen numbers k·2^k + 1 (k ≥ 1) start at 3 (3, 9, 25, 65, 161, 385, …).');
      const m = n - 1n;
      let k = 1n;
      while (k <= 120n) {
        const val = k * (1n << k);
        if (val === m) {
          const tier: Tier = k <= 5n ? 'plankton' : k <= 8n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 22n ? 'rare' : k <= 40n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${k} × 2^${k} + 1 (Cullen C_${k}).`);
        }
        if (val > m) break;
        k++;
      }
      return no(`${n} is not a Cullen number k·2^k + 1.`);
    },
  },

  woodall: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Woodall numbers k·2^k − 1 (k ≥ 1) start at 1 (1, 7, 23, 63, 159, 383, …).');
      const m = n + 1n;
      let k = 1n;
      while (k <= 120n) {
        const val = k * (1n << k);
        if (val === m) {
          const tier: Tier = k <= 5n ? 'plankton' : k <= 8n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 22n ? 'rare' : k <= 40n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${k} × 2^${k} − 1 (Woodall W_${k}).`);
        }
        if (val > m) break;
        k++;
      }
      return no(`${n} is not a Woodall number k·2^k − 1.`);
    },
  },

  power_of_sixteen: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 16 start at 16^0 = 1 (1, 16, 256, 4096, 65536, …).');
      let x = n, k = 0n;
      while ((x & 15n) === 0n) { x >>= 4n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 16.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 9n ? 'schooler' : k <= 14n ? 'rare' : k <= 22n ? 'deep_cut' : 'krillion';
      return yes(tier, `16^${k} = 2^${4n * k} = 0x1${'0'.repeat(Number(k))} = ${n}.`);
    },
  },

  square_plus_three: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form k² + 3 (k ≥ 1) start at 4 (4, 7, 12, 19, 28, 39, 52, …).');
      const s = isqrt(n - 3n);
      if (s * s !== n - 3n || s < 1n) return no(`${n} − 3 = ${n - 3n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 3 (every odd prime factor is 3 or ≡ 1 mod 3!).`);
    },
  },

  square_minus_three: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Numbers of the form k² − 3 (k ≥ 2) start at 1 (1, 6, 13, 22, 33, 46, 61, …).');
      const s = isqrt(n + 3n);
      if (s * s !== n + 3n || s < 2n) return no(`${n} + 3 = ${n + 3n} is not a perfect square ≥ 4.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 3 (every odd prime factor is 3 or ≡ ±1 mod 12!).`);
    },
  },

  fourteen_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 192n) return no('Smallest positive integer with 14 positive divisors is 192 = 2⁶ × 3.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 14) return no(`${n} has ${tau} positive divisors, not 14 (needs p¹³ or p⁶q).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 832n ? 'plankton' : n <= 5000n ? 'too_clever' : n <= 50000n ? 'schooler' : n <= 500000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 14 positive divisors.`);
    },
  },

  power_of_fourteen: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 14 start at 14^0 = 1 (1, 14, 196, 2744, 38416, …).');
      let x = n, k = 0n;
      while (x % 14n === 0n) { x /= 14n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 14.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `14^${k} = ${n}.`);
    },
  },

  power_of_fifteen: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 15 start at 15^0 = 1 (1, 15, 225, 3375, 50625, …).');
      let x = n, k = 0n;
      while (x % 15n === 0n) { x /= 15n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 15.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `15^${k} = ${n}.`);
    },
  },

  eighteen_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 180n) return no('Smallest positive integer with 18 positive divisors is 180 = 2² × 3² × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 18) return no(`${n} has ${tau} positive divisors, not 18 (needs p¹⁷, p⁸q, p⁵q², or p²q²r).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 450n ? 'plankton' : n <= 2000n ? 'too_clever' : n <= 20000n ? 'schooler' : n <= 200000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 18 positive divisors.`);
    },
  },

  centered_decagonal: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Centered decagonal numbers 5k² + 5k + 1 start at 1 (1, 11, 31, 61, 101, 151, …).');
      const d = 20n * n + 5n;
      const r = isqrt(d);
      if (r * r !== d || (r - 5n) % 10n !== 0n) return no(`${n} is not a centered decagonal number 5k² + 5k + 1.`);
      const k = (r - 5n) / 10n;
      const tier: Tier = k <= 5n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 30n ? 'schooler' : k <= 100n ? 'rare' : k <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 5×${k}² + 5×${k} + 1 (centered decagonal #${k + 1n}).`);
    },
  },

  twenty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 240n) return no('Smallest positive integer with 20 positive divisors is 240 = 2⁴ × 3 × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 20) return no(`${n} has ${tau} positive divisors, not 20 (needs p¹⁹, p⁹q, p⁴q³, or p⁴qr).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 624n ? 'plankton' : n <= 2500n ? 'too_clever' : n <= 25000n ? 'schooler' : n <= 600000n ? 'rare' : n <= 5000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 20 positive divisors.`);
    },
  },

  square_plus_four: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 5n) return no('Numbers of the form k² + 4 (k ≥ 1) start at 5 (5, 8, 13, 20, 29, 40, 53, …).');
      const s = isqrt(n - 4n);
      if (s * s !== n - 4n || s < 1n) return no(`${n} − 4 = ${n - 4n} is not a positive perfect square.`);
      const note = s === 2n ? ' (= 2³, one of only two cubes of the form k² + 4!)' : s === 11n ? ' (= 5³, the largest cube of the form k² + 4!)' : '';
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 4${note}.`);
    },
  },

  square_minus_four: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 5n) return no('Numbers of the form k² − 4 (k ≥ 3) start at 5 (5, 12, 21, 32, 45, 60, …).');
      const s = isqrt(n + 4n);
      if (s * s !== n + 4n || s < 3n) return no(`${n} + 4 = ${n + 4n} is not a perfect square ≥ 9.`);
      const note = s === 3n ? ' (the ONLY prime of the form k² − 4!)' : ` = (${s - 2n})(${s + 2n})`;
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 4${note}.`);
    },
  },

  twenty_four_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 360n) return no('Smallest positive integer with 24 positive divisors is 360 = 2³ × 3² × 5 (degrees in a circle!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 24) return no(`${n} has ${tau} positive divisors, not 24.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 660n ? 'plankton' : n <= 2500n ? 'too_clever' : n <= 25000n ? 'schooler' : n <= 500000n ? 'rare' : n <= 10000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 24 positive divisors.`);
    },
  },

  thirty_six_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 1260n) return no('Smallest positive integer with 36 positive divisors is 1260 = 2² × 3² × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 36) return no(`${n} has ${tau} positive divisors, not 36.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 2700n ? 'plankton' : n <= 10000n ? 'too_clever' : n <= 100000n ? 'schooler' : n <= 1000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 36 positive divisors.`);
    },
  },

  power_of_twenty: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 20 start at 20^0 = 1 (1, 20, 400, 8000, 160000, …).');
      let x = n, k = 0n;
      while (x % 20n === 0n) { x /= 20n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 20.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 20n ? 'deep_cut' : 'krillion';
      return yes(tier, `20^${k} = ${n}.`);
    },
  },

  thirty_two_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 840n) return no('Smallest positive integer with 32 positive divisors is 840 = 2³ × 3 × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 32) return no(`${n} has ${tau} positive divisors, not 32.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 1600n ? 'plankton' : n <= 8000n ? 'too_clever' : n <= 80000n ? 'schooler' : n <= 1000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 32 positive divisors.`);
    },
  },

  square_plus_five: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form k² + 5 (k ≥ 1) start at 6 (6, 9, 14, 21, 30, 41, 54, …).');
      const s = isqrt(n - 5n);
      if (s * s !== n - 5n || s < 1n) return no(`${n} − 5 = ${n - 5n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 5.`);
    },
  },

  square_minus_five: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form k² − 5 (k ≥ 3) start at 4 (4, 11, 20, 31, 44, 59, …).');
      const s = isqrt(n + 5n);
      if (s * s !== n + 5n || s < 3n) return no(`${n} + 5 = ${n + 5n} is not a perfect square ≥ 9.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 5 (every odd prime factor is 5 or ≡ ±1 mod 5!).`);
    },
  },

  power_of_twenty_five: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 25 start at 25^0 = 1 (1, 25, 625, 15625, 390625, …).');
      let x = n, k = 0n;
      while (x % 25n === 0n) { x /= 25n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 25 (must be an even power of 5: 5^{2k}).`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 18n ? 'deep_cut' : 'krillion';
      return yes(tier, `25^${k} = 5^${2n * k} = ${n}.`);
    },
  },

  power_of_thirty_two: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 32 start at 32^0 = 1 (1, 32, 1024, 32768, 1048576, …).');
      let x = n, k = 0n;
      while ((x & 31n) === 0n) { x >>= 5n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 32 (must be 2^{5k}).`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 18n ? 'deep_cut' : 'krillion';
      return yes(tier, `32^${k} = 2^${5n * k} = ${n}.`);
    },
  },

  fifteen_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 144n) return no('Smallest positive integer with 15 positive divisors is 144 = 2⁴ × 3² = 12² (a gross!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 15) return no(`${n} has ${tau} positive divisors, not 15 (needs p¹⁴ or p⁴q² — always a perfect square!).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 784n ? 'plankton' : n <= 5000n ? 'too_clever' : n <= 50000n ? 'schooler' : n <= 500000n ? 'rare' : n <= 10000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 15 positive divisors (and is a perfect square!).`);
    },
  },

  square_plus_six: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 7n) return no('Numbers of the form k² + 6 (k ≥ 1) start at 7 (7, 10, 15, 22, 31, 42, 55, …).');
      const s = isqrt(n - 6n);
      if (s * s !== n - 6n || s < 1n) return no(`${n} − 6 = ${n - 6n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 6.`);
    },
  },

  twenty_five_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 1296n) return no('Smallest positive integer with 25 positive divisors is 1296 = 2⁴ × 3⁴ = 6⁴.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 25) return no(`${n} has ${tau} positive divisors, not 25 (needs p²⁴ or p⁴q⁴ = (pq)⁴ — always a fourth power!).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 10000n ? 'plankton' : n <= 100000n ? 'too_clever' : n <= 2000000n ? 'schooler' : n <= 50000000n ? 'rare' : n <= 1000000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 25 positive divisors (and is a perfect 4th power!).`);
    },
  },

  square_minus_six: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k² − 6 (k ≥ 3) start at 3 (3, 10, 19, 30, 43, 58, …).');
      const s = isqrt(n + 6n);
      if (s * s !== n + 6n || s < 3n) return no(`${n} + 6 = ${n + 6n} is not a perfect square ≥ 9.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 6.`);
    },
  },

  thirty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 720n) return no('Smallest positive integer with 30 positive divisors is 720 = 6! = 2⁴ × 3² × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 30) return no(`${n} has ${tau} positive divisors, not 30.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 2000n ? 'plankton' : n <= 10000n ? 'too_clever' : n <= 100000n ? 'schooler' : n <= 2000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 30 positive divisors.`);
    },
  },

  square_plus_seven: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 8n) return no('Numbers of the form k² + 7 (k ≥ 1) start at 8 (8, 11, 16, 23, 32, 43, 56, …).');
      const s = isqrt(n - 7n);
      if (s * s !== n - 7n || s < 1n) return no(`${n} − 7 = ${n - 7n} is not a positive perfect square.`);
      const rn = (n === 8n || n === 16n || n === 32n || n === 128n || n === 32768n) ? ' (one of the ONLY FIVE Ramanujan-Nagell powers of 2!)' : '';
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 7${rn}.`);
    },
  },

  twenty_seven_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 900n) return no('Smallest positive integer with 27 positive divisors is 900 = 2² × 3² × 5² = 30².');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 27) return no(`${n} has ${tau} positive divisors, not 27 (needs p²⁶, p⁸q², or p²q²r² — always a perfect square!).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 4356n ? 'plankton' : n <= 25000n ? 'too_clever' : n <= 250000n ? 'schooler' : n <= 5000000n ? 'rare' : n <= 100000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 27 positive divisors (and is a perfect square!).`);
    },
  },

  power_of_sixty_four: {
    arity: 1, max: 10n ** 36n,
    judge: ([n]) => {
      if (n < 1n) return no('Positive powers of 64 start at 64^0 = 1 (1, 64, 4096, 262144, 16777216, …).');
      let x = n, k = 0n;
      while ((x & 63n) === 0n) { x >>= 6n; k++; }
      if (x !== 1n) return no(`${n} is not a power of 64 (must be 2^{6k}).`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 5n ? 'too_clever' : k <= 8n ? 'schooler' : k <= 12n ? 'rare' : k <= 16n ? 'deep_cut' : 'krillion';
      return yes(tier, `64^${k} = 2^${6n * k} = ${n} (a square, cube, AND 6th power!).`);
    },
  },

  square_minus_seven: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k² − 7 (k ≥ 3) start at 2 (2, 9, 18, 29, 42, 57, …).');
      const s = isqrt(n + 7n);
      if (s * s !== n + 7n || s < 3n) return no(`${n} + 7 = ${n + 7n} is not a perfect square ≥ 9.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 7.`);
    },
  },

  twenty_one_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 576n) return no('Smallest positive integer with 21 positive divisors is 576 = 2⁶ × 3² = 24².');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 21) return no(`${n} has ${tau} positive divisors, not 21 (needs p²⁰ or p⁶q² — always a perfect square!).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 3136n ? 'plankton' : n <= 20000n ? 'too_clever' : n <= 200000n ? 'schooler' : n <= 2000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 21 positive divisors (and is a perfect square!).`);
    },
  },

  square_plus_eight: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 9n) return no('Numbers of the form k² + 8 (k ≥ 1) start at 9 (9, 12, 17, 24, 33, 44, 57, …).');
      const s = isqrt(n - 8n);
      if (s * s !== n - 8n || s < 1n) return no(`${n} − 8 = ${n - 8n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 8.`);
    },
  },

  square_minus_eight: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 1n) return no('Numbers of the form k² − 8 (k ≥ 3) start at 1 (1, 8, 17, 28, 41, 56, 73, …).');
      const s = isqrt(n + 8n);
      if (s * s !== n + 8n || s < 3n) return no(`${n} + 8 = ${n + 8n} is not a perfect square ≥ 9.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 8 (every odd prime factor is ≡ ±1 mod 8!).`);
    },
  },

  twenty_eight_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 960n) return no('Smallest positive integer with 28 positive divisors is 960 = 2⁶ × 3 × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 28) return no(`${n} has ${tau} positive divisors, not 28 (needs p²⁷, p¹³q, p⁶q³, or p⁶qr).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 3000n ? 'plankton' : n <= 15000n ? 'too_clever' : n <= 150000n ? 'schooler' : n <= 2000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 28 positive divisors.`);
    },
  },

  square_plus_nine: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 10n) return no('Numbers of the form k² + 9 (k ≥ 1) start at 10 (10, 13, 18, 25, 34, 45, 58, …).');
      const s = isqrt(n - 9n);
      if (s * s !== n - 9n || s < 1n) return no(`${n} − 9 = ${n - 9n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 3² (sum of two squares!).`);
    },
  },

  square_minus_nine: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 7n) return no('Numbers of the form k² − 9 (k ≥ 4) start at 7 (7, 16, 27, 40, 55, 72, …).');
      const s = isqrt(n + 9n);
      if (s * s !== n + 9n || s < 4n) return no(`${n} + 9 = ${n + 9n} is not a perfect square ≥ 16.`);
      const note = s === 4n ? ' (the ONLY prime of the form k² − 9!)' : ` = (${s - 3n})(${s + 3n})`;
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 9${note}.`);
    },
  },

  forty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 1680n) return no('Smallest positive integer with 40 positive divisors is 1680 = 2⁴ × 3 × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 40) return no(`${n} has ${tau} positive divisors, not 40.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 4000n ? 'plankton' : n <= 20000n ? 'too_clever' : n <= 200000n ? 'schooler' : n <= 2000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 40 positive divisors.`);
    },
  },

  forty_eight_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 2520n) return no('Smallest positive integer with 48 positive divisors is 2520 = lcm(1..10) = 2³ × 3² × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 48) return no(`${n} has ${tau} positive divisors, not 48.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 6000n ? 'plankton' : n <= 30000n ? 'too_clever' : n <= 300000n ? 'schooler' : n <= 3000000n ? 'rare' : n <= 50000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 48 positive divisors.`);
    },
  },

  square_plus_ten: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 11n) return no('Numbers of the form k² + 10 (k ≥ 1) start at 11 (11, 14, 19, 26, 35, 46, 59, …).');
      const s = isqrt(n - 10n);
      if (s * s !== n - 10n || s < 1n) return no(`${n} − 10 = ${n - 10n} is not a positive perfect square.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² + 10.`);
    },
  },

  square_minus_ten: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form k² − 10 (k ≥ 4) start at 6 (6, 15, 26, 39, 54, 71, …).');
      const s = isqrt(n + 10n);
      if (s * s !== n + 10n || s < 4n) return no(`${n} + 10 = ${n + 10n} is not a perfect square ≥ 16.`);
      const tier: Tier = s <= 10n ? 'plankton' : s <= 25n ? 'too_clever' : s <= 100n ? 'schooler' : s <= 1000n ? 'rare' : s <= 10000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${s}² − 10.`);
    },
  },

  sixty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 5040n) return no('Smallest positive integer with 60 positive divisors is 5040 = 7! = 2⁴ × 3² × 5 × 7 (Plato\'s number!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 60) return no(`${n} has ${tau} positive divisors, not 60.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 12000n ? 'plankton' : n <= 50000n ? 'too_clever' : n <= 500000n ? 'schooler' : n <= 5000000n ? 'rare' : n <= 100000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 60 positive divisors.`);
    },
  },

  cube_plus_two: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k³ + 2 (k ≥ 1) start at 3 (3, 10, 29, 66, 127, 218, …).');
      const m = n - 2n;
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ + 2.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 2 = ${m} is not a positive perfect cube.`);
    },
  },

  cube_minus_two: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form k³ − 2 (k ≥ 2) start at 6 (6, 25, 62, 123, 214, 341, …).');
      const m = n + 2n;
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const note = n === 25n ? ' = 5² (the ONLY perfect square of the form k³ − 2 — Fermat\'s theorem!)' : '';
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ − 2${note}.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 2 = ${m} is not a perfect cube ≥ 8.`);
    },
  },

  seventy_two_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 10080n) return no('Smallest positive integer with 72 positive divisors is 10080 = 2⁵ × 3² × 5 × 7 (exact minutes in one week!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 72) return no(`${n} has ${tau} positive divisors, not 72.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 25000n ? 'plankton' : n <= 100000n ? 'too_clever' : n <= 1000000n ? 'schooler' : n <= 10000000n ? 'rare' : n <= 200000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 72 positive divisors.`);
    },
  },

  cube_plus_three: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form k³ + 3 (k ≥ 1) start at 4 (4, 11, 30, 67, 128, 219, …).');
      const m = n - 3n;
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ + 3.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 3 = ${m} is not a positive perfect cube.`);
    },
  },

  cube_minus_three: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 5n) return no('Numbers of the form k³ − 3 (k ≥ 2) start at 5 (5, 24, 61, 122, 213, 340, …).');
      const m = n + 3n;
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ − 3.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 3 = ${m} is not a perfect cube ≥ 8.`);
    },
  },

  forty_two_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 2880n) return no('Smallest positive integer with 42 positive divisors is 2880 = 2⁶ × 3² × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 42) return no(`${n} has ${tau} positive divisors, not 42 (needs p⁴¹, p²⁰q, p¹³q², p⁶q⁵, or p⁶q²r).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 10000n ? 'plankton' : n <= 50000n ? 'too_clever' : n <= 500000n ? 'schooler' : n <= 5000000n ? 'rare' : n <= 100000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 42 positive divisors (IMO perfect score!).`);
    },
  },

  cube_plus_four: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 5n) return no('Numbers of the form k³ + 4 (k ≥ 1) start at 5 (5, 12, 31, 68, 129, 220, …).');
      const m = n - 4n;
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ + 4.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 4 = ${m} is not a positive perfect cube.`);
    },
  },

  cube_minus_four: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form k³ − 4 (k ≥ 2) start at 4 (4, 23, 60, 121, 212, 339, …).');
      const m = n + 4n;
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const note = n === 4n ? ' = 2² (one of ONLY TWO squares of the form k³ − 4!)' : n === 121n ? ' = 11² (the largest square of the form k³ − 4 — Fermat!)' : '';
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ − 4${note}.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 4 = ${m} is not a perfect cube ≥ 8.`);
    },
  },

  forty_five_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 3600n) return no('Smallest positive integer with 45 positive divisors is 3600 = 60² = 2⁴ × 3² × 5² (seconds in 1 hour!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 45) return no(`${n} has ${tau} positive divisors, not 45 (always a perfect square!).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 20000n ? 'plankton' : n <= 100000n ? 'too_clever' : n <= 1000000n ? 'schooler' : n <= 10000000n ? 'rare' : n <= 200000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 45 positive divisors (and is a perfect square!).`);
    },
  },

  cube_plus_five: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form k³ + 5 (k ≥ 1) start at 6 (6, 13, 32, 69, 130, 221, …).');
      const m = n - 5n;
      let lo = 1n, hi = 1n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ + 5.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 5 = ${m} is not a positive perfect cube.`);
    },
  },

  cube_minus_five: {
    arity: 1, max: 10n ** 30n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k³ − 5 (k ≥ 2) start at 3 (3, 22, 59, 120, 211, 338, …).');
      const m = n + 5n;
      let lo = 2n, hi = 2n;
      while (hi * hi * hi < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const c = mid * mid * mid;
        if (c === m) {
          const tier: Tier = mid <= 5n ? 'plankton' : mid <= 12n ? 'too_clever' : mid <= 30n ? 'schooler' : mid <= 100n ? 'rare' : mid <= 1000n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}³ − 5.`);
        }
        if (c < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 5 = ${m} is not a perfect cube ≥ 8.`);
    },
  },

  fifty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 6480n) return no('Smallest positive integer with 50 positive divisors is 6480 = 2⁴ × 3⁴ × 5.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 50) return no(`${n} has ${tau} positive divisors, not 50 (needs p⁴⁹, p²⁴q, p⁹q⁴, or p⁴q⁴r).`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 30000n ? 'plankton' : n <= 150000n ? 'too_clever' : n <= 1500000n ? 'schooler' : n <= 20000000n ? 'rare' : n <= 500000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 50 positive divisors.`);
    },
  },

  fourth_power_plus_one: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k⁴ + 1 (k ≥ 1) start at 2 (2, 17, 82, 257, 626, 1297, …).');
      const m = n - 1n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} − 1 = ${m} is not a 4th power.`);
      const r = isqrt(s);
      if (r * r !== s || r < 1n) return no(`${n} − 1 = ${m} is not a positive 4th power.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ + 1.`);
    },
  },

  fourth_power_minus_one: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 15n) return no('Numbers of the form k⁴ − 1 (k ≥ 2) start at 15 (15, 80, 255, 624, 1295, …).');
      const m = n + 1n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} + 1 = ${m} is not a 4th power ≥ 16.`);
      const r = isqrt(s);
      if (r * r !== s || r < 2n) return no(`${n} + 1 = ${m} is not a 4th power ≥ 16.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ − 1 = (${r - 1n})(${r + 1n})(${r * r + 1n}).`);
    },
  },

  fifty_four_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 7200n) return no('Smallest positive integer with 54 positive divisors is 7200 = 2⁵ × 3² × 5² (exact seconds in 2 hours!).');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 54) return no(`${n} has ${tau} positive divisors, not 54.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 30000n ? 'plankton' : n <= 150000n ? 'too_clever' : n <= 1500000n ? 'schooler' : n <= 20000000n ? 'rare' : n <= 500000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 54 positive divisors.`);
    },
  },

  fourth_power_plus_two: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k⁴ + 2 (k ≥ 1) start at 3 (3, 18, 83, 258, 627, …).');
      const m = n - 2n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} − 2 = ${m} is not a 4th power.`);
      const r = isqrt(s);
      if (r * r !== s || r < 1n) return no(`${n} − 2 = ${m} is not a positive 4th power.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ + 2.`);
    },
  },

  fourth_power_minus_two: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 14n) return no('Numbers of the form k⁴ − 2 (k ≥ 2) start at 14 (14, 79, 254, 623, 1294, …).');
      const m = n + 2n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} + 2 = ${m} is not a 4th power ≥ 16.`);
      const r = isqrt(s);
      if (r * r !== s || r < 2n) return no(`${n} + 2 = ${m} is not a 4th power ≥ 16.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ − 2.`);
    },
  },

  sixty_four_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 7560n) return no('Smallest positive integer with 64 positive divisors is 7560 = 2³ × 3³ × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 64) return no(`${n} has ${tau} positive divisors, not 64.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 20000n ? 'plankton' : n <= 100000n ? 'too_clever' : n <= 1000000n ? 'schooler' : n <= 10000000n ? 'rare' : n <= 200000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 64 positive divisors.`);
    },
  },

  fourth_power_plus_three: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form k⁴ + 3 (k ≥ 1) start at 4 (4, 19, 84, 259, 628, …).');
      const m = n - 3n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} − 3 = ${m} is not a 4th power.`);
      const r = isqrt(s);
      if (r * r !== s || r < 1n) return no(`${n} − 3 = ${m} is not a positive 4th power.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ + 3.`);
    },
  },

  fourth_power_minus_three: {
    arity: 1, max: 10n ** 32n,
    judge: ([n]) => {
      if (n < 13n) return no('Numbers of the form k⁴ − 3 (k ≥ 2) start at 13 (13, 78, 253, 622, 1293, …).');
      const m = n + 3n;
      const s = isqrt(m);
      if (s * s !== m) return no(`${n} + 3 = ${m} is not a 4th power ≥ 16.`);
      const r = isqrt(s);
      if (r * r !== s || r < 2n) return no(`${n} + 3 = ${m} is not a 4th power ≥ 16.`);
      const tier: Tier = r <= 5n ? 'plankton' : r <= 12n ? 'too_clever' : r <= 30n ? 'schooler' : r <= 100n ? 'rare' : r <= 500n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${r}⁴ − 3.`);
    },
  },

  eighty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 15120n) return no('Smallest positive integer with 80 positive divisors is 15120 = 2⁴ × 3³ × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 80) return no(`${n} has ${tau} positive divisors, not 80.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 40000n ? 'plankton' : n <= 200000n ? 'too_clever' : n <= 2000000n ? 'schooler' : n <= 25000000n ? 'rare' : n <= 500000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 80 positive divisors.`);
    },
  },

  fifth_power_plus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form k⁵ + 1 (k ≥ 1) start at 2 (2, 33, 244, 1025, 3126, …).');
      const m = n - 1n;
      let lo = 1n, hi = 1n;
      while (hi ** 5n < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p = mid ** 5n;
        if (p === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 80n ? 'rare' : mid <= 400n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}⁵ + 1.`);
        }
        if (p < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 1 = ${m} is not a positive 5th power.`);
    },
  },

  fifth_power_minus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 31n) return no('Numbers of the form k⁵ − 1 (k ≥ 2) start at 31 (31, 242, 1023, 3124, 7775, …).');
      const m = n + 1n;
      let lo = 2n, hi = 2n;
      while (hi ** 5n < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p = mid ** 5n;
        if (p === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 80n ? 'rare' : mid <= 400n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}⁵ − 1.`);
        }
        if (p < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 1 = ${m} is not a 5th power ≥ 32.`);
    },
  },

  ninety_six_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 27720n) return no('Smallest positive integer with 96 positive divisors is 27720 = lcm(1..12) = 2³ × 3² × 5 × 7 × 11.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 96) return no(`${n} has ${tau} positive divisors, not 96.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 60000n ? 'plankton' : n <= 300000n ? 'too_clever' : n <= 3000000n ? 'schooler' : n <= 30000000n ? 'rare' : n <= 500000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 96 positive divisors.`);
    },
  },

  fifth_power_plus_two: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form k⁵ + 2 (k ≥ 1) start at 3 (3, 34, 245, 1026, 3127, …).');
      const m = n - 2n;
      let lo = 1n, hi = 1n;
      while (hi ** 5n < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p = mid ** 5n;
        if (p === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 80n ? 'rare' : mid <= 400n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}⁵ + 2.`);
        }
        if (p < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} − 2 = ${m} is not a positive 5th power.`);
    },
  },

  fifth_power_minus_two: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 30n) return no('Numbers of the form k⁵ − 2 (k ≥ 2) start at 30 (30, 241, 1022, 3123, 7774, …).');
      const m = n + 2n;
      let lo = 2n, hi = 2n;
      while (hi ** 5n < m) hi *= 2n;
      while (lo <= hi) {
        const mid = (lo + hi) / 2n;
        const p = mid ** 5n;
        if (p === m) {
          const tier: Tier = mid <= 4n ? 'plankton' : mid <= 10n ? 'too_clever' : mid <= 25n ? 'schooler' : mid <= 80n ? 'rare' : mid <= 400n ? 'deep_cut' : 'krillion';
          return yes(tier, `${n} = ${mid}⁵ − 2.`);
        }
        if (p < m) lo = mid + 1n; else hi = mid - 1n;
      }
      return no(`${n} + 2 = ${m} is not a 5th power ≥ 32.`);
    },
  },

  one_hundred_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 45360n) return no('Smallest positive integer with 100 positive divisors is 45360 = 2⁴ × 3⁴ × 5 × 7.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 100) return no(`${n} has ${tau} positive divisors, not 100.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 120000n ? 'plankton' : n <= 500000n ? 'too_clever' : n <= 5000000n ? 'schooler' : n <= 50000000n ? 'rare' : n <= 1000000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 100 positive divisors.`);
    },
  },

  pow2_plus_three: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 5n) return no('Numbers of the form 2ᵏ + 3 (k ≥ 1) start at 5 (5, 7, 11, 19, 35, 67, 131, …).');
      const m = n - 3n;
      if (m < 2n || (m & (m - 1n)) !== 0n) return no(`${n} − 3 = ${m} is not a power of 2 (≥ 2).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} + 3.`);
    },
  },

  pow2_minus_three: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Numbers of the form 2ᵏ − 3 (k ≥ 2) start at 1 (1, 5, 13, 29, 61, 125, 253, 509, …).');
      const m = n + 3n;
      if (m < 4n || (m & (m - 1n)) !== 0n) return no(`${n} + 3 = ${m} is not a power of 2 (≥ 4).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} − 3.`);
    },
  },

  one_hundred_twenty_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 55440n) return no('Smallest positive integer with 120 positive divisors is 55440 = 2⁴ × 3² × 5 × 7 × 11.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 120) return no(`${n} has ${tau} positive divisors, not 120.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 150000n ? 'plankton' : n <= 600000n ? 'too_clever' : n <= 6000000n ? 'schooler' : n <= 60000000n ? 'rare' : n <= 1000000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 120 positive divisors.`);
    },
  },

  pow2_plus_five: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 7n) return no('Numbers of the form 2ᵏ + 5 (k ≥ 1) start at 7 (7, 9, 13, 21, 37, 69, 133, …).');
      const m = n - 5n;
      if (m < 2n || (m & (m - 1n)) !== 0n) return no(`${n} − 5 = ${m} is not a power of 2 (≥ 2).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} + 5.`);
    },
  },

  pow2_minus_five: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 3n) return no('Numbers of the form 2ᵏ − 5 (k ≥ 3) start at 3 (3, 11, 27, 59, 123, 251, 507, …).');
      const m = n + 5n;
      if (m < 8n || (m & (m - 1n)) !== 0n) return no(`${n} + 5 = ${m} is not a power of 2 (≥ 8).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} − 5.`);
    },
  },

  one_hundred_twenty_eight_divisors: {
    arity: 1, max: 10n ** 14n,
    judge: ([n]) => {
      if (n < 83160n) return no('Smallest positive integer with 128 positive divisors is 83160 = 2³ × 3³ × 5 × 7 × 11.');
      const f = factorize(n);
      let tau = 1;
      for (const [, e] of f) tau *= (e + 1);
      if (tau !== 128) return no(`${n} has ${tau} positive divisors, not 128.`);
      const desc = f.map(([p, e]) => e === 1 ? `${p}` : `${p}^${e}`).join(' × ');
      const tier: Tier = n <= 200000n ? 'plankton' : n <= 800000n ? 'too_clever' : n <= 8000000n ? 'schooler' : n <= 80000000n ? 'rare' : n <= 1000000000n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = ${desc} has exactly 128 positive divisors.`);
    },
  },

  pow3_minus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 2n) return no('Numbers of the form 3ᵏ − 1 (k ≥ 1) start at 2 (2, 8, 26, 80, 242, 728, …).');
      let m = n + 1n, k = 0n;
      while (m % 3n === 0n) { m /= 3n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} + 1 = ${n + 1n} is not a positive power of 3.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 8n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 22n ? 'rare' : k <= 38n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 3^${k} − 1.`);
    },
  },

  pow3_plus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form 3ᵏ + 1 (k ≥ 1) start at 4 (4, 10, 28, 82, 244, 730, …).');
      let m = n - 1n, k = 0n;
      while (m % 3n === 0n) { m /= 3n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} − 1 = ${n - 1n} is not a positive power of 3.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 8n ? 'too_clever' : k <= 14n ? 'schooler' : k <= 22n ? 'rare' : k <= 38n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 3^${k} + 1.`);
    },
  },

  pow5_plus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form 5ᵏ + 1 (k ≥ 1) start at 6 (6, 26, 126, 626, 3126, …).');
      let m = n - 1n, k = 0n;
      while (m % 5n === 0n) { m /= 5n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} − 1 = ${n - 1n} is not a positive power of 5.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 11n ? 'schooler' : k <= 17n ? 'rare' : k <= 28n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 5^${k} + 1.`);
    },
  },

  pow5_minus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 4n) return no('Numbers of the form 5ᵏ − 1 (k ≥ 1) start at 4 (4, 24, 124, 624, 3124, …).');
      let m = n + 1n, k = 0n;
      while (m % 5n === 0n) { m /= 5n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} + 1 = ${n + 1n} is not a positive power of 5.`);
      const tier: Tier = k <= 4n ? 'plankton' : k <= 7n ? 'too_clever' : k <= 11n ? 'schooler' : k <= 17n ? 'rare' : k <= 28n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 5^${k} − 1.`);
    },
  },

  pow2_plus_seven: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 9n) return no('Numbers of the form 2ᵏ + 7 (k ≥ 1) start at 9 (9, 11, 15, 23, 39, 71, 135, …).');
      const m = n - 7n;
      if (m < 2n || (m & (m - 1n)) !== 0n) return no(`${n} − 7 = ${m} is not a power of 2 (≥ 2).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} + 7.`);
    },
  },

  pow2_minus_seven: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 1n) return no('Numbers of the form 2ᵏ − 7 (k ≥ 3) start at 1 (1, 9, 25, 57, 121, 249, … — Ramanujan-Nagell!).');
      const m = n + 7n;
      if (m < 8n || (m & (m - 1n)) !== 0n) return no(`${n} + 7 = ${m} is not a power of 2 (≥ 8).`);
      const k = BigInt(m.toString(2).length - 1);
      const tier: Tier = k <= 6n ? 'plankton' : k <= 12n ? 'too_clever' : k <= 20n ? 'schooler' : k <= 35n ? 'rare' : k <= 60n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 2^${k} − 7.`);
    },
  },

  pow7_plus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 8n) return no('Numbers of the form 7ᵏ + 1 (k ≥ 1) start at 8 (8, 50, 344, 2402, 16808, …).');
      let m = n - 1n, k = 0n;
      while (m % 7n === 0n) { m /= 7n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} − 1 = ${n - 1n} is not a positive power of 7.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 10n ? 'schooler' : k <= 15n ? 'rare' : k <= 24n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 7^${k} + 1.`);
    },
  },

  pow7_minus_one: {
    arity: 1, max: 10n ** 35n,
    judge: ([n]) => {
      if (n < 6n) return no('Numbers of the form 7ᵏ − 1 (k ≥ 1) start at 6 (6, 48, 342, 2400, 16806, …).');
      let m = n + 1n, k = 0n;
      while (m % 7n === 0n) { m /= 7n; k++; }
      if (m !== 1n || k < 1n) return no(`${n} + 1 = ${n + 1n} is not a positive power of 7.`);
      const tier: Tier = k <= 3n ? 'plankton' : k <= 6n ? 'too_clever' : k <= 10n ? 'schooler' : k <= 15n ? 'rare' : k <= 24n ? 'deep_cut' : 'krillion';
      return yes(tier, `${n} = 7^${k} − 1.`);
    },
  },

  perfect_number: {
    arity: 1, max: 10n ** 60n,
    judge: ([n]) => {
      const MERSENNE_P = [2, 3, 5, 7, 13, 17, 19, 31, 61, 89];
      for (const p of MERSENNE_P) {
        const val = (1n << BigInt(p - 1)) * ((1n << BigInt(p)) - 1n);
        if (n === val) {
          const tier: Tier = p <= 3 ? 'plankton' : p <= 7 ? 'too_clever' : p <= 13 ? 'schooler' : p <= 19 ? 'rare' : p <= 31 ? 'deep_cut' : 'krillion';
          return yes(tier, `2^${p - 1}(2^${p} − 1) — even perfect number from Mersenne prime M_${p}.`);
        }
      }
      return no(`${n} is not a known perfect number (2^(p−1)(2^p − 1) for Mersenne prime 2^p − 1).`);
    },
  },

  mersenne_prime: {
    arity: 1, max: 10n ** 60n,
    judge: ([n]) => {
      const MERSENNE_P = [2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107, 127];
      for (const p of MERSENNE_P) {
        const val = (1n << BigInt(p)) - 1n;
        if (n === val) {
          const tier: Tier = p <= 3 ? 'plankton' : p <= 7 ? 'too_clever' : p <= 17 ? 'schooler' : p <= 31 ? 'rare' : p <= 89 ? 'deep_cut' : 'krillion';
          return yes(tier, `2^${p} − 1 — Mersenne prime M_${p}.`);
        }
      }
      return no(`${n} is not a Mersenne prime (2^p − 1 that is prime).`);
    },
  },

  ramsey_number: {
    arity: 1, max: 1000n,
    judge: ([n]) => {
      const KNOWN: Record<string, [Tier, string]> = {
        '6': ['plankton', 'R(3, 3) = 6 (party problem).'],
        '9': ['plankton', 'R(3, 4) = 9.'],
        '14': ['too_clever', 'R(3, 5) = 14.'],
        '17': ['schooler', 'R(3, 3, 3) = 17 (classic 3-color IMO 1964 P4!).'],
        '18': ['too_clever', 'R(4, 4) = R(3, 6) = 18.'],
        '23': ['schooler', 'R(3, 7) = 23.'],
        '25': ['rare', 'R(4, 5) = 25 (McKay & Radziszowski, 1995).'],
        '28': ['rare', 'R(3, 8) = 28.'],
        '30': ['deep_cut', 'R(3, 3, 4) = 30 (Piwakowski & Radziszowski, 1998).'],
        '36': ['krillion', 'R(3, 9) = 36 (Grinstead & Roberts, 1982).'],
      };
      const hit = KNOWN[n.toString()];
      if (hit) return yes(hit[0], hit[1]);
      return no(`${n} is not one of the known exact nontrivial Ramsey numbers R(s, t) (s, t ≥ 3) or R(3, 3, k).`);
    },
  },
};
