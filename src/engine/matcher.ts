import type { AnswerEntry, ProblemLookup, Prompt } from './types';
import { NUMBER_RULES, compactNumber, parseInteger, parseTuple } from './numbers';

export type MatchResult =
  | { status: 'accepted'; entry: AnswerEntry; matchKind: 'exact' | 'typo' }
  | { status: 'close'; hint: string }
  /** `miss`: a well-formed answer that is simply wrong (number prompts count these) */
  | { status: 'rejected'; hint: string; miss?: boolean };

/** Lowercase, strip diacritics, normalize quotes/hyphens, strip punctuation. */
export function normalizeText(s: string): string {
  let t = s.normalize('NFD').replace(/[̀-ͯ]/g, '');
  t = t.toLowerCase();
  t = t.replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/[‐-―]/g, '-');
  t = t.replace(/[^a-z0-9]+/g, ' ');
  return t.replace(/\s+/g, ' ').trim();
}

/** Raw lowercase trimmed — for symbolic answers (v|^, f(x^2)=f(x)^2, im -> hi). */
function rawLower(s: string): string {
  return s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
}

/** Damerau–Levenshtein (optimal string alignment) distance. */
export function damerauLevenshtein(a: string, b: string): number {
  const la = a.length, lb = b.length;
  if (la === 0) return lb;
  if (lb === 0) return la;
  const d: number[][] = [];
  for (let i = 0; i <= la; i++) d.push([i]);
  for (let j = 0; j <= lb; j++) d[0][j] = j;
  for (let i = 1; i <= la; i++) {
    for (let j = 1; j <= lb; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      d[i][j] = Math.min(
        d[i - 1][j] + 1,
        d[i][j - 1] + 1,
        d[i - 1][j - 1] + cost,
      );
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + cost);
      }
    }
  }
  return d[la][lb];
}

interface Candidate {
  key: string;      // normalized key
  raw: string;      // raw-lower form for symbolic exact match
  entry: AnswerEntry;
  idx: number;
}

/** What players type for an entry spelled "... MO". */
const LONG_MO = ['Mathematical Olympiad', 'Math Olympiad', 'Mathematics Olympiad', 'Olympiad'];

/** Common English first-name nickname equivalences (bidirectional) for people prompts. */
const NICKNAME_GROUPS: string[][] = [
  ['alex', 'alexander', 'alexandra', 'alexis'],
  ['andy', 'andrew'],
  ['ben', 'benjamin'],
  ['bill', 'billy', 'will', 'william'],
  ['bob', 'bobby', 'rob', 'robert'],
  ['charlie', 'charles'],
  ['chris', 'christopher'],
  ['dan', 'danny', 'daniel'],
  ['dave', 'david'],
  ['ed', 'eddie', 'edward'],
  ['gabe', 'gabriel'],
  ['greg', 'gregory'],
  ['harry', 'henry'],
  ['jack', 'john'],
  ['jake', 'jacob'],
  ['jeff', 'jeffrey'],
  ['jim', 'jimmy', 'james'],
  ['joe', 'joey', 'joseph'],
  ['jon', 'jonathan'],
  ['josh', 'joshua'],
  ['kate', 'katie', 'katherine', 'catherine'],
  ['ken', 'kenneth'],
  ['larry', 'lawrence'],
  ['leo', 'leonard', 'leonhard'],
  ['liz', 'beth', 'elizabeth'],
  ['luke', 'lucas'],
  ['matt', 'matthew'],
  ['max', 'maxwell', 'maximilian'],
  ['mike', 'mikey', 'michael'],
  ['nate', 'nathan', 'nathaniel'],
  ['nick', 'nicholas'],
  ['pat', 'patrick'],
  ['pete', 'peter'],
  ['phil', 'philip', 'phillip'],
  ['rick', 'rich', 'richard'],
  ['sam', 'samuel', 'samantha'],
  ['seb', 'sebastian'],
  ['steve', 'stephen', 'steven'],
  ['terry', 'terence'],
  ['tim', 'timmy', 'timothy'],
  ['toby', 'tobias'],
  ['tom', 'tommy', 'thomas'],
  ['tony', 'anthony'],
  ['zach', 'zack', 'zachary'],
];

const FIRST_NAME_ALTS = new Map<string, string[]>();
for (const group of NICKNAME_GROUPS) {
  for (const name of group) {
    FIRST_NAME_ALTS.set(name, group.filter(x => x !== name));
  }
}

const candidateCache = new WeakMap<Prompt, Candidate[]>();

function buildCandidates(prompt: Prompt): Candidate[] {
  const cached = candidateCache.get(prompt);
  if (cached) return cached;
  const out: Candidate[] = [];
  const seenKeys = new Set<string>();
  prompt.answers.forEach((entry, idx) => {
    const forms = [entry.canonical, ...(entry.aliases ?? [])];
    for (const f of forms) {
      const variants = new Set<string>();
      variants.add(f);
      // possessive-agnostic, apostrophe-omitted, parenthetical-free & leading-"the"-agnostic variants for text mode
      const noPoss = f.replace(/['’]s\b/gi, '');
      if (noPoss !== f) variants.add(noPoss);
      const noApos = f.replace(/['’]s\b/gi, 's');
      if (noApos !== f) variants.add(noApos);
      const noParen = f.replace(/\s*\([^)]*\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
      if (noParen !== f && noParen.length >= 4) {
        variants.add(noParen);
        const npNoPoss = noParen.replace(/['’]s\b/gi, '');
        if (npNoPoss !== noParen) variants.add(npNoPoss);
        const npNoApos = noParen.replace(/['’]s\b/gi, 's');
        if (npNoApos !== noParen) variants.add(npNoApos);
      }
      const noThe = f.replace(/^the\s+/i, '');
      if (noThe !== f && noThe.length >= 3) variants.add(noThe);
      // suffix-stripped variants for text mode
      if (prompt.stripSuffixes) {
        let base = f.toLowerCase().replace(/^the\s+/, '');
        for (const suf of prompt.stripSuffixes) {
          const sfx = suf.toLowerCase();
          if (base.endsWith(' ' + sfx)) {
            const cut = base.slice(0, base.length - sfx.length).trim();
            variants.add(cut);
            variants.add(cut.replace(/['’]s$/, ''));
            variants.add(cut.replace(/s$/, ''));
          }
        }
        // possessive strip on full canonical
        if (base.endsWith("'s")) variants.add(base.slice(0, -2));
      }
      for (const v of [...variants]) {
        const m = v.match(/^(.*\S)\s+MO$/);
        if (m) for (const long of LONG_MO) variants.add(m[1] + ' ' + long);
      }
      // First-name nickname variants for two+ word names (e.g. Alexander Gunning <-> Alex Gunning)
      for (const v of [...variants]) {
        const nm = v.match(/^([A-Za-z]+)(\s+\S.*)$/);
        if (nm) {
          const alts = FIRST_NAME_ALTS.get(nm[1].toLowerCase());
          if (alts) {
            for (const alt of alts) variants.add(alt + nm[2]);
          }
        }
      }
      for (const v of variants) {
        const key = normalizeText(v);
        if (key && !seenKeys.has(key + '|' + idx)) {
          seenKeys.add(key + '|' + idx);
          out.push({ key, raw: rawLower(v), entry, idx });
        }
      }
    }
  });
  candidateCache.set(prompt, out);
  return out;
}

function stripKeySuffix(s: string, suffixes?: string[]): string {
  if (!suffixes?.length) return s;
  let out = s;
  for (const suf of suffixes) {
    const normSuf = normalizeText(suf);
    if (!normSuf) continue;
    const esc = normSuf.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    out = out.replace(new RegExp(`(?:\\s+${esc})+$`, 'i'), '').trim();
  }
  return out || s;
}

function fuzzyText(prompt: Prompt, input: string, cands: Candidate[]): MatchResult {
  const inLen = input.length;
  if (inLen < 4) return { status: 'rejected', hint: 'Not quite — check the scope and try again!' };
  const inStem = stripKeySuffix(input, prompt.stripSuffixes);
  let best: { dist: number; entries: Set<number>; candLen: number } | null = null;
  for (const c of cands) {
    const candLen = c.key.length;
    if (candLen < 4) continue;
    if (Math.abs(candLen - inLen) > 3) continue;
    const dist = damerauLevenshtein(input, c.key);
    const candStem = stripKeySuffix(c.key, prompt.stripSuffixes);
    // When both sides carry a generic suffix like "theorem"/"lemma", judge edit tolerance
    // on the distinctive stem so a 1-letter surname difference ("Serre" vs "Segre") cannot
    // hide behind the suffix length and auto-accept the wrong theorem.
    const useStem = Boolean(prompt.stripSuffixes?.length) && inStem !== input && candStem !== c.key && inStem.length >= 3 && candStem.length >= 3;
    const effDist = useStem ? damerauLevenshtein(inStem, candStem) : dist;
    const minLen = useStem ? Math.min(inStem.length, candStem.length) : Math.min(inLen, candLen);
    const maxLen = useStem ? Math.max(inStem.length, candStem.length) : Math.max(inLen, candLen);
    const effCandLen = useStem ? candStem.length : candLen;
    if (effDist === 0) continue;
    const ratio = effDist / maxLen;
    const minForDist1 = prompt.stripSuffixes?.length ? 6 : 5;
    const ok = (effDist === 1 && minLen >= minForDist1 && ratio <= 0.22) ||
               (effDist === 2 && minLen >= 7 && ratio <= 0.28) ||
               (effDist === 3 && minLen >= 11 && ratio <= 0.26);
    if (!ok) continue;
    if (!best || effDist < best.dist) {
      best = { dist: effDist, entries: new Set([c.idx]), candLen: effCandLen };
    } else if (effDist === best.dist) {
      best.entries.add(c.idx);
    }
  }
  if (!best) {
    // near-miss guardrail probe: short obscure high-tier keys almost spelled right
    for (const c of cands) {
      if (c.key.length > 7 || c.key.length < 3) continue;
      const tier = prompt.answers[c.idx].tier;
      if (tier !== 'deep_cut' && tier !== 'krillion') continue;
      if (Math.abs(c.key.length - inLen) > 1) continue;
      if (damerauLevenshtein(input, c.key) <= 1 && Math.min(inLen, c.key.length) >= 3) {
        return { status: 'close', hint: 'Close — check your spelling!' };
      }
    }
    return { status: 'rejected', hint: 'Not quite — check the scope and try again!' };
  }
  if (best.entries.size > 1) return { status: 'close', hint: 'Close — check your spelling!' };
  const idx = [...best.entries][0];
  const entry = prompt.answers[idx];
  // anti-exploit guardrail: short high-tier keys don't auto-accept typos
  if ((entry.tier === 'deep_cut' || entry.tier === 'krillion') && best.candLen <= 7) {
    return { status: 'close', hint: 'Close — check your spelling!' };
  }
  if (best.candLen >= 8 || entry.tier === 'plankton' || entry.tier === 'too_clever' || entry.tier === 'schooler' || entry.tier === 'rare') {
    return { status: 'accepted', entry, matchKind: 'typo' };
  }
  return { status: 'close', hint: 'Close — check your spelling!' };
}

function matchText(prompt: Prompt, rawInput: string): MatchResult {
  const cands = buildCandidates(prompt);
  const nIn = normalizeText(rawInput);
  const rIn = rawLower(rawInput);
  if (!nIn && !rIn) return { status: 'rejected', hint: 'Type an answer first!' };
  const expandedRaw = rawInput
    .replace(/['’]s\b/gi, '')
    .replace(/^the\s+/i, '')
    .replace(/\bthms\b/gi, 'theorems')
    .replace(/\bthm\b/gi, 'theorem')
    .replace(/\bsq\b/gi, 'square')
    .replace(/\bineqs\b/gi, 'inequalities')
    .replace(/\bineq\b/gi, 'inequality')
    .replace(/\blem\b/gi, 'lemma')
    .replace(/\bconj\b/gi, 'conjecture')
    .replace(/\beqn\b/gi, 'equation')
    .replace(/\balgo\b/gi, 'algorithm')
    .replace(/\bcoords\b/gi, 'coordinates')
    .replace(/\bcoord\b/gi, 'coordinate')
    .replace(/\bintro\b/gi, 'introduction')
    .replace(/\bapprox\b/gi, 'approximation')
    .replace(/\bpts\b/gi, 'points')
    .replace(/\bpt\b/gi, 'point')
    .replace(/\binterp\b/gi, 'interpolation')
    .replace(/\bprob\b/gi, 'probability')
    .replace(/\bperp\b/gi, 'perpendicular')
    .replace(/\bnums\b/gi, 'numbers')
    .replace(/\bnum\b/gi, 'number')
    .replace(/\bdiv\b/gi, 'division')
    .replace(/\bvert\b/gi, 'vertical')
    .replace(/\bhoriz\b/gi, 'horizontal')
    .replace(/\bprod\b/gi, 'product')
    .replace(/\bdiff\b/gi, 'difference')
    .replace(/\bequiv\b/gi, 'equivalence')
    .replace(/\bdist\b/gi, 'distance')
    .replace(/\bdev\b/gi, 'deviation')
    .replace(/\bmult\b/gi, 'multiply')
    .replace(/\beq\b/gi, 'equation')
    .replace(/\bfn\b/gi, 'function')
    .replace(/\bfuncs\b/gi, 'functions')
    .replace(/\bfunc\b/gi, 'function')
    .replace(/\belim\b/gi, 'elimination')
    .replace(/\bdecomp\b/gi, 'decomposition')
    .replace(/\barith\b/gi, 'arithmetic')
    .replace(/\bcoeffs\b/gi, 'coefficients')
    .replace(/\bcoeff\b/gi, 'coefficient')
    .replace(/\bseq\b/gi, 'sequence')
    .replace(/\bpolys\b/gi, 'polynomials')
    .replace(/\bpoly\b/gi, 'polynomial')
    .replace(/\bsymm\b/gi, 'symmetric')
    .replace(/\bthru\b/gi, 'through')
    .replace(/\buniv\b/gi, 'university')
    .replace(/\bcrit\b/gi, 'criterion')
    .replace(/\bdbl\b/gi, 'double')
    .replace(/\bchar\b/gi, 'characteristic')
    .replace(/\bmech\b/gi, 'mechanism')
    .replace(/\bgen\b/gi, 'generating')
    .replace(/\bbin\b/gi, 'binary')
    .replace(/\bptrs\b/gi, 'pointers')
    .replace(/\bmin\b/gi, 'minimum')
    .replace(/\bmax\b/gi, 'maximum')
    .replace(/\bcal\b/gi, 'calendar')
    .replace(/\binfo\b/gi, 'information')
    .replace(/\bsynth\b/gi, 'synthetic')
    .replace(/\bgeo\b/gi, 'geometry')
    .replace(/\bisos\b/gi, 'isosceles')
    .replace(/\bquad\b/gi, 'quadrilateral')
    .replace(/\bprinc\b/gi, 'principle')
    .replace(/\balg\b/gi, 'algorithm')
    .replace(/\bsub\b/gi, 'substitution')
    .replace(/\bvol\b/gi, 'volume')
    .replace(/\btri\b/gi, 'triangle')
    .replace(/\bgeom\b/gi, 'geometry')
    .replace(/\bsym\b/gi, 'symbol')
    .replace(/\bident\b/gi, 'identity')
    .replace(/\bsim\b/gi, 'similarity')
    .replace(/\bconst\b/gi, 'constant')
    .replace(/\beqns\b/gi, 'equations')
    .replace(/\btopo\b/gi, 'topological')
    .replace(/\bstd\b/gi, 'standard')
    .replace(/\bfund\b/gi, 'fundamental')
    .replace(/\bcont\b/gi, 'continuity')
    .replace(/\b1st\b/gi, 'first')
    .replace(/\b2nd\b/gi, 'second')
    .replace(/\b3rd\b/gi, 'third');
  const altIn = normalizeText(expandedRaw);
  const altInProb = /\bprob\b/i.test(rawInput) ? normalizeText(expandedRaw.replace(/\bprobability\b/gi, 'problem')) : '';
  const colonPrefix = rawInput.includes(':') ? normalizeText(expandedRaw.split(':')[0]) : '';
  const eqPrefix = rawInput.includes('=') ? normalizeText(expandedRaw.split('=')[0]) : '';
  const parenStripped = /\([^)]*\)/.test(expandedRaw) ? normalizeText(expandedRaw.replace(/\s*\([^)]*\)\s*/g, ' ')) : '';
  let suffixStripped = '';
  if (prompt.stripSuffixes?.length) {
    let s = altIn;
    for (const suf of prompt.stripSuffixes) {
      const esc = suf.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const re = new RegExp(`(?:\\s+${esc})+$`, 'i');
      s = s.replace(re, '').trim();
    }
    if (s !== altIn && s.length >= 3) suffixStripped = s;
  }
  // exact: raw-symbolic first (v|^, f(x^2)=f(x)^2), then normalized, then shorthand/possessive/leading-the/colon-prefix/eq-prefix/paren-stripped/suffix-stripped normalized
  for (const c of cands) {
    if (
      c.raw === rIn ||
      c.key === nIn ||
      (altIn.length >= 3 && c.key === altIn) ||
      (altInProb.length >= 3 && c.key === altInProb) ||
      (colonPrefix.length >= 5 && c.key === colonPrefix) ||
      (eqPrefix.length >= 6 && c.key === eqPrefix) ||
      (parenStripped.length >= 4 && c.key === parenStripped) ||
      (suffixStripped.length >= 3 && c.key === suffixStripped)
    ) {
      return { status: 'accepted', entry: c.entry, matchKind: 'exact' };
    }
  }
  const r1 = fuzzyText(prompt, altIn.length >= 4 ? altIn : nIn, cands);
  if (r1.status === 'accepted') return r1;
  if (altInProb) {
    const r2 = fuzzyText(prompt, altInProb, cands);
    if (r2.status === 'accepted') return r2;
  }
  if (colonPrefix.length >= 5) {
    const r3 = fuzzyText(prompt, colonPrefix, cands);
    if (r3.status === 'accepted') return r3;
  }
  if (parenStripped.length >= 4) {
    const r4 = fuzzyText(prompt, parenStripped, cands);
    if (r4.status === 'accepted') return r4;
  }
  return r1;
}

function personKeys(prompt: Prompt): Candidate[] {
  const out: Candidate[] = [];
  prompt.answers.forEach((entry, idx) => {
    const forms = new Set<string>();
    const canon = entry.canonical;
    forms.add(canon);
    const noparen = canon.replace(/\([^)]*\)/g, '').replace(/\s+/g, ' ').trim();
    forms.add(noparen);
    const pm = canon.match(/\(([^)]*)\)/);
    const toks = noparen.split(/\s+/);
    if (pm && toks.length >= 1) {
      forms.add(pm[1] + ' ' + toks[toks.length - 1]); // nickname + last
    }
    if (toks.length >= 3) {
      forms.add(toks[0] + ' ' + toks[toks.length - 1]); // first last
    }
    if (toks.length >= 2) {
      forms.add(toks[toks.length - 1] + ' ' + toks[0]); // last first
    }
    if (toks.length >= 3) {
      for (const given of toks.slice(1, -1)) {
        if (given.length >= 3) forms.add(given + ' ' + toks[toks.length - 1]); // middle name + last
      }
    }
    for (const a of entry.aliases ?? []) forms.add(a);
    // First-name nickname variants (e.g. Alexander Gunning <-> Alex Gunning, Terence Tao <-> Terry Tao)
    for (const f of [...forms]) {
      const nm = f.match(/^([A-Za-z]+)(\s+\S.*)$/);
      if (nm) {
        const alts = FIRST_NAME_ALTS.get(nm[1].toLowerCase());
        if (alts) {
          for (const alt of alts) forms.add(alt + nm[2]);
        }
      }
    }
    for (const f of forms) {
      if (!f) continue;
      out.push({ key: normalizeText(f), raw: rawLower(f), entry, idx });
    }
  });
  return out;
}

function matchPerson(prompt: Prompt, rawInput: string): MatchResult {
  const nIn = normalizeText(rawInput);
  if (!nIn) return { status: 'rejected', hint: 'Type a name first!' };
  const cands = personKeys(prompt);
  const seenExact = new Set<number>();
  for (const c of cands) {
    if (c.key === nIn) {
      if (!seenExact.has(c.idx)) return { status: 'accepted', entry: c.entry, matchKind: 'exact' };
    }
  }
  // typo tolerance (with independent surname guard so different people with the same first name never cross-match)
  const inLen = nIn.length;
  const inToks = nIn.split(' ').filter(Boolean);
  let bestDist = Infinity;
  let bestIdxs = new Set<number>();
  for (const c of cands) {
    const candLen = c.key.length;
    if (Math.abs(candLen - inLen) > 3) continue;
    const minLen = Math.min(inLen, candLen);
    const maxLen = Math.max(inLen, candLen);
    if (minLen < 6) continue;
    const dist = damerauLevenshtein(nIn, c.key);
    const ratio = dist / maxLen;
    const ok = (dist === 1 && minLen >= 6 && ratio <= 0.20) ||
               (dist === 2 && minLen >= 9 && ratio <= 0.26) ||
               (dist === 3 && minLen >= 13 && ratio <= 0.25);
    if (!ok) continue;
    // Guard multi-word person names so a matching first name (e.g. "Alexander") never lets a short surname ("Wang") fuzzy-match another surname ("Song")
    const candToks = c.key.split(' ').filter(Boolean);
    if (inToks.length >= 2 && candToks.length >= 2) {
      const inLast = inToks[inToks.length - 1];
      const candLast = candToks[candToks.length - 1];
      const lastMin = Math.min(inLast.length, candLast.length);
      const lastDist = damerauLevenshtein(inLast, candLast);
      const lastOk =
        lastDist === 0 ||
        (lastDist === 1 && lastMin >= 5) ||
        (lastDist === 2 && lastMin >= 8);
      if (!lastOk) continue;
      const inFirst = inToks[0];
      const candFirst = candToks[0];
      const firstMin = Math.min(inFirst.length, candFirst.length);
      const firstDist = damerauLevenshtein(inFirst, candFirst);
      const firstOk =
        firstDist === 0 ||
        (firstDist === 1 && firstMin >= 5) ||
        (firstDist === 2 && firstMin >= 8);
      if (!firstOk) continue;
    }
    if (dist < bestDist) {
      bestDist = dist;
      bestIdxs = new Set([c.idx]);
    } else if (dist === bestDist) {
      bestIdxs.add(c.idx);
    }
  }
  if (bestIdxs.size === 1) {
    const idx = [...bestIdxs][0];
    return { status: 'accepted', entry: prompt.answers[idx], matchKind: 'typo' };
  }
  if (bestIdxs.size > 1) return { status: 'close', hint: 'Close — check your spelling!' };
  // If the player typed only a surname (e.g. "Perelman" or "Tao"), nudge them instead of saying "Not a matching name"
  if (!nIn.includes(' ') && nIn.length >= 3) {
    const surnameHit = prompt.answers.some((a) => {
      const toks = normalizeText(a.canonical.replace(/\([^)]*\)/g, ' ')).split(' ').filter(Boolean);
      return toks.length >= 2 && toks[toks.length - 1] === nIn;
    });
    if (surnameHit) return { status: 'close', hint: 'Include their first name too!' };
  }
  return { status: 'rejected', hint: 'Not a matching name — try again!' };
}

function matchHostYear(prompt: Prompt, rawInput: string): MatchResult {
  const ym = rawInput.match(/(19\d{2}|20\d{2})/);
  if (!ym) {
    return { status: 'rejected', hint: 'Include both host country and year (e.g. Romania 1959).' };
  }
  const year = parseInt(ym[1], 10);
  if (year === 1980) {
    return { status: 'rejected', hint: 'No IMO was held in 1980 (cancelled in Mongolia)!' };
  }
  const rest = normalizeText(rawInput.replace(ym[1], ' '));
  // find entry for this year
  const entry = prompt.answers.find(a => a.canonical.endsWith(' ' + year) || normalizeText(a.canonical).endsWith(' ' + year));
  if (!entry) {
    if (year >= 1959 && year <= 2025) {
      return { status: 'rejected', hint: `No completed IMO in our records for ${year}.` };
    }
    return { status: 'rejected', hint: `Completed IMOs run 1959–2025.` };
  }
  // match remaining country string against that entry's country forms
  const canonNorm = normalizeText(entry.canonical);
  const countryCanon = canonNorm.replace(new RegExp('\\s*' + year + '$'), '').replace(new RegExp('^' + year + '\\s*'), '');
  const forms: string[] = [countryCanon];
  for (const a of entry.aliases ?? []) {
    const an = normalizeText(a);
    const stripped = an.replace(new RegExp('\\s*' + year + '$'), '').replace(new RegExp('^' + year + '\\s*'), '');
    if (stripped !== String(year)) forms.push(stripped);
  }
  if (!rest) {
    return { status: 'rejected', hint: `Include the host country along with ${year}.` };
  }
  for (const f of forms) {
    if (f && f === rest) return { status: 'accepted', entry, matchKind: 'exact' };
  }
  // fuzz country only
  let ok = false;
  for (const f of forms) {
    if (!f || f.length < 3) continue;
    const dist = damerauLevenshtein(rest, f);
    const minLen = Math.min(rest.length, f.length);
    if ((dist <= 1 && minLen >= 5) || (dist <= 2 && minLen >= 9)) { ok = true; break; }
  }
  if (ok) return { status: 'accepted', entry, matchKind: 'typo' };
  if (year >= 1959 && year <= 2025) {
    return { status: 'rejected', hint: `Wrong host country for ${year} — try again!` };
  }
  return { status: 'rejected', hint: 'Not a matching host — try again!' };
}

/** Parse an IMOSL code input to canonical "YYYY LN" or null. */
export function parseImoslCode(rawInput: string): { year: number; code: string } | null {
  let t = rawInput.trim().toUpperCase();
  t = t.replace(/IMO[\s-]?SL|SHORTLIST|IMOSL|IMO|SL/g, ' ');
  t = t.replace(/[\s\-_/]+/g, ' ').replace(/\s+/g, ' ').trim();
  let year: number | null = null;
  let letter: string | null = null;
  let num: number | null = null;
  // year-first forms: "2019 G3", "2019G3", "19G3", "19 G3"
  let m = t.replace(/\s/g, '').match(/^(\d{4})([ACGN])(\d{1,2})$/);
  if (!m) m = t.replace(/\s/g, '').match(/^(\d{2})([ACGN])(\d{1,2})$/);
  if (m) {
    year = parseInt(m[1], 10);
    letter = m[2];
    num = parseInt(m[3], 10);
  } else {
    const m2 = t.match(/\b(\d{4})\s+([ACGN])\s*(\d{1,2})\b/) || t.match(/\b(\d{2})\s+([ACGN])\s*(\d{1,2})\b/);
    if (m2) {
      year = parseInt(m2[1], 10);
      letter = m2[2];
      num = parseInt(m2[3], 10);
    } else {
      // label-first: "G3 2019", "G3 19"
      const m3 = t.match(/\b([ACGN])\s*(\d{1,2})\s+(\d{4})\b/) || t.match(/\b([ACGN])\s*(\d{1,2})\s+(\d{2})\b/);
      if (m3) {
        letter = m3[1];
        num = parseInt(m3[2], 10);
        year = parseInt(m3[3], 10);
      }
    }
  }
  if (year === null || letter === null || num === null) return null;
  if (year < 100) year += year <= 25 ? 2000 : 1900;
  if (num < 1 || num > 12) return null;
  return { year, code: `${letter}${num}` };
}

function matchImoslCode(prompt: Prompt, rawInput: string, lookup?: ProblemLookup): MatchResult {
  const parsed = parseImoslCode(rawInput);
  if (!parsed) {
    return { status: 'rejected', hint: 'Format: year + label, e.g. "2019 G3".' };
  }
  const canonical = `${parsed.year} ${parsed.code}`;
  const entry = prompt.answers.find(a => a.canonical === canonical);
  if (entry) return { status: 'accepted', entry, matchKind: 'exact' };
  if (parsed.year < 2006 || parsed.year > 2023) {
    return { status: 'rejected', hint: 'Shortlist bank covers 2006–2023.' };
  }
  const le = lookup?.imosl?.[canonical];
  if (le) {
    const wantSubject = prompt.id.includes('geo') ? 'Geometry'
      : prompt.id.includes('alg') ? 'Algebra'
      : prompt.id.includes('nt') ? 'Number Theory'
      : prompt.id.includes('combo') ? 'Combinatorics' : null;
    if (wantSubject && le.subject !== wantSubject) {
      return { status: 'rejected', hint: `${canonical} is ${le.subject} — this prompt asks for ${wantSubject}.` };
    }
    return { status: 'rejected', hint: `${canonical} doesn't match this prompt's criteria — try another!`, miss: true };
  }
  return { status: 'rejected', hint: `${canonical} isn't in the 2006–2023 Shortlist bank.` };
}

/** Parse an IMO/USAMO-style problem code: "2011 P6", "2011/6", "IMO 2011 #6". */
export function parseProbCode(rawInput: string): { year: number; num: number } | null {
  let t = rawInput.trim().toUpperCase();
  t = t.replace(/(?:USAMO|USAJMO|JMO|IMO|PROBLEM)/g, ' ');
  t = t.replace(/[\s#/.\-–—]+/g, ' ').replace(/\s+/g, ' ').trim();
  // patterns: "2011 P6", "2011 6", "P6 2011", "6 2011"
  let m = t.match(/^(\d{4})\s*P?\s*(\d)$/);
  if (!m) m = t.match(/^P?\s*(\d)\s+(\d{4})$/);
  if (!m) {
    // 2-digit year
    const m2 = t.match(/^(\d{2})\s*P?\s*(\d)$/);
    if (m2) {
      let yr = parseInt(m2[1], 10);
      yr += yr <= 25 ? 2000 : 1900;
      return { year: yr, num: parseInt(m2[2], 10) };
    }
    return null;
  }
  if (m[1].length === 4) {
    return { year: parseInt(m[1], 10), num: parseInt(m[2], 10) };
  }
  return { year: parseInt(m[2], 10), num: parseInt(m[1], 10) };
}

function matchImoCode(prompt: Prompt, rawInput: string, lookup?: ProblemLookup): MatchResult {
  const parsed = parseProbCode(rawInput);
  if (!parsed) return { status: 'rejected', hint: 'Format: year + problem number, e.g. "2011 P6".' };
  if (parsed.num < 1 || parsed.num > 6) {
    return { status: 'rejected', hint: 'IMO problems are numbered 1–6.' };
  }
  const canonical = `${parsed.year} P${parsed.num}`;
  const entry = prompt.answers.find(a => a.canonical === canonical);
  if (entry) return { status: 'accepted', entry, matchKind: 'exact' };
  const le = lookup?.imo?.[canonical];
  if (le) {
    if (le.perfectSolves != null && (prompt.id === 'test' || prompt.id.includes('hard') || prompt.title.includes('15') || prompt.scopeNote.includes('15'))) {
      return { status: 'rejected', hint: `IMO ${canonical} had ${le.perfectSolves} perfect scores (need < 15).`, miss: true };
    }
    return { status: 'rejected', hint: `IMO ${canonical} doesn't match this prompt's criteria.`, miss: true };
  }
  if (parsed.year >= 1959 && parsed.year <= 2025) {
    return { status: 'rejected', hint: `IMO ${canonical} doesn't match this prompt's criteria.`, miss: true };
  }
  return { status: 'rejected', hint: 'IMO years run 1959–2025.' };
}

function matchUsamoCode(prompt: Prompt, rawInput: string, lookup?: ProblemLookup): MatchResult {
  const parsed = parseProbCode(rawInput);
  if (!parsed) return { status: 'rejected', hint: 'Format: year + problem number, e.g. "2019 P2".' };
  if (parsed.num < 1 || parsed.num > 6) {
    return { status: 'rejected', hint: 'USAMO problems are numbered 1–6.' };
  }
  const canonical = `${parsed.year} P${parsed.num}`;
  const entry = prompt.answers.find(a => a.canonical === canonical);
  if (entry) return { status: 'accepted', entry, matchKind: 'exact' };
  const le = lookup?.usamo?.[canonical];
  if (le) {
    if (prompt.id === 'test' || prompt.id.includes('prime') || prompt.title.toLowerCase().includes('prime')) {
      return { status: 'rejected', hint: `USAMO ${canonical} doesn't contain 'prime' in its statement — try another!`, miss: true };
    }
    return { status: 'rejected', hint: `USAMO ${canonical} doesn't match this prompt's criteria — try another!`, miss: true };
  }
  return { status: 'rejected', hint: `${canonical} isn't in the USAMO bank (1972–2025).` };
}

const numberKeyCache = new WeakMap<Prompt, Map<string, AnswerEntry>>();

/** the listed answers of a number prompt, by every form they can be typed in */
function numberKeys(prompt: Prompt): Map<string, AnswerEntry> {
  let keys = numberKeyCache.get(prompt);
  if (keys) return keys;
  keys = new Map();
  for (const entry of prompt.answers) {
    for (const f of [entry.canonical, ...(entry.aliases ?? [])]) {
      if (!keys.has(compactNumber(f))) keys.set(compactNumber(f), entry);
      const runs = f.match(/\d+/g);
      if (runs && runs.length > 1 && /^[\d\s,()]+$/.test(f)) keys.set(tupleKey(runs.map(BigInt)), entry);
    }
  }
  numberKeyCache.set(prompt, keys);
  return keys;
}

const tupleKey = (t: bigint[]) => [...t].sort((x, y) => (x < y ? -1 : x > y ? 1 : 0)).join(',');

/**
 * Number prompts. A listed answer wins (that is where the famous numbers get their own tier and note);
 * anything else goes to the prompt's rule, if it has one. No spelling tolerance: 40321 is not 40320.
 */
function matchNumber(prompt: Prompt, rawInput: string): MatchResult {
  const keys = numberKeys(prompt);
  const rule = prompt.rule ? NUMBER_RULES[prompt.rule] : undefined;
  const arity = rule?.arity ?? 1;
  const typed = keys.get(compactNumber(rawInput));
  if (typed) return { status: 'accepted', entry: typed, matchKind: 'exact' };
  const nums = arity === 1
    ? (v => (v === null ? null : [v]))(parseInteger(rawInput, prompt.expressions === true))
    : parseTuple(rawInput, arity);
  if (!nums) {
    const want = arity === 1 ? 'a whole number' : `${arity} whole numbers`;
    return { status: 'rejected', hint: `Type ${want}, e.g. ${prompt.placeholder.replace(/^e\.g\.\s*/, '')}.` };
  }
  const listed = keys.get(arity === 1 ? nums[0].toString() : tupleKey(nums));
  if (listed) return { status: 'accepted', entry: listed, matchKind: 'exact' };
  if (!rule) {
    // a fixed list of numbers: say where the guess falls among them
    const xs = prompt.answers.map(a => parseInteger(a.canonical)).filter((x): x is bigint => x !== null).sort((x, y) => (x < y ? -1 : 1));
    const below = [...xs].reverse().find(x => x < nums[0]);
    const above = xs.find(x => x > nums[0]);
    const where = below !== undefined && above !== undefined ? ` It falls between ${below} and ${above}.` : '';
    return { status: 'rejected', hint: `${nums[0]} is not one.${where}`, miss: true };
  }
  if (nums.some(n => n > rule.max)) return { status: 'rejected', hint: 'That is too large for me to check. Try something smaller.' };
  const verdict = rule.judge(nums);
  if (!verdict.ok) return { status: 'rejected', hint: verdict.hint, miss: true };
  const canonical = arity === 1 ? nums[0].toString() : `(${[...nums].sort((x, y) => (x < y ? -1 : x > y ? 1 : 0)).join(', ')})`;
  return {
    status: 'accepted', matchKind: 'exact',
    entry: { id: `${prompt.id}-n${canonical}`, canonical, tier: verdict.tier, detail: verdict.detail },
  };
}

export function matchAnswer(prompt: Prompt, rawInput: string, lookup?: ProblemLookup): MatchResult {
  const input = rawInput.trim();
  if (!input) return { status: 'rejected', hint: 'Type an answer first!' };
  switch (prompt.matchMode) {
    case 'text': return matchText(prompt, input);
    case 'person': return matchPerson(prompt, input);
    case 'host_year': return matchHostYear(prompt, input);
    case 'imosl_code': return matchImoslCode(prompt, input, lookup);
    case 'imo_code': return matchImoCode(prompt, input, lookup);
    case 'usamo_code': return matchUsamoCode(prompt, input, lookup);
    case 'number': return matchNumber(prompt, input);
  }
}
