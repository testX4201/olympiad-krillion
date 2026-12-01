import type { Prompt } from './types';

/** Simple deterministic string hash (FNV-1a). */
export function hashStr(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** Mulberry32 PRNG. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function pickSeeded<T>(arr: T[], rand: () => number): T {
  return arr[Math.floor(rand() * arr.length)];
}

const SUBJECT_ROTATION = ['geo-theorem', 'alg-theorem', 'combo-theorem', 'nt-theorem'];
const THEORY_PACK_ROTATION = ['theory', 'numbers'] as const;

function dayIndex(dateStr: string): number {
  // days since epoch from YYYY-MM-DD in local terms
  const [y, m, d] = dateStr.split('-').map(Number);
  return Math.floor(Date.UTC(y, m - 1, d) / 86400000);
}

export const DAILY_SLOT_ORDER = [
  'subject_theorem', 'broad_theorem', 'theory', 'imo_history', 'imo_people', 'problem_hunter_2', 'culture',
] as const;

/**
 * Deterministic 7-prompt daily dive: one per dailySlot.
 * The subject_theorem slot rotates G -> A -> C -> N by day index.
 */
export function getDailyDive(prompts: Prompt[], dateStr?: string): Prompt[] {
  const ds = dateStr ?? localToday();
  const seed = hashStr('krillion-daily-' + ds);
  const rand = mulberry32(seed);
  const out: Prompt[] = [];
  const di = dayIndex(ds);
  for (const slot of DAILY_SLOT_ORDER) {
    let pool = prompts.filter(p => p.dailySlot === slot);
    if (slot === 'subject_theorem') {
      const want = SUBJECT_ROTATION[di % SUBJECT_ROTATION.length];
      const exact = pool.find(p => p.id === want);
      if (exact) {
        out.push(exact);
        continue;
      }
    }
    if (slot === 'theory') {
      const wantPack = THEORY_PACK_ROTATION[di % THEORY_PACK_ROTATION.length];
      const byPack = pool.filter(p => p.pack === wantPack);
      if (byPack.length > 0) pool = byPack;
    }
    if (slot === 'problem_hunter_2') {
      // Prefer iconic IMO/USAMO problem prompts in Daily Ascent over niche IMOSL keyword hunts
      const nonImosl = pool.filter(p => p.matchMode !== 'imosl_code');
      if (nonImosl.length > 0) pool = nonImosl;
    }
    if (pool.length === 0) continue;
    out.push(pickSeeded(pool, rand));
  }
  return out;
}

export function localToday(d = new Date()): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function diveNumber(dateStr: string): number {
  // Dive #1 = 2025-01-01
  return dayIndex(dateStr) - dayIndex('2025-01-01') + 1;
}

const FEATURED_ORDER = [
  'geo-theorem', 'named-inequality', 'cauchy-fe', 'imo-host-year',
  'imo-gold-medalist', 'imo-hard-problems', 'oly-slang-degen',
];

export function getFeaturedClassicDive(prompts: Prompt[]): Prompt[] {
  const feat = prompts.filter(p => p.featuredClassic);
  const out: Prompt[] = [];
  for (const id of FEATURED_ORDER) {
    const p = feat.find(x => x.id === id);
    if (p) out.push(p);
  }
  for (const p of feat) {
    if (!out.includes(p)) out.push(p);
  }
  return out;
}

export function getPackDive(prompts: Prompt[], packId: string): Prompt[] {
  if (packId === 'theorems' || packId === 'theorems+theory') {
    return prompts.filter(p => p.pack === 'theorems' || p.pack === 'theory');
  }
  return prompts.filter(p => p.pack === packId);
}

export function getRandomDive(prompts: Prompt[], count = 7): Prompt[] {
  // Exclude niche IMOSL keyword-hunt prompts from Random Ascent (still playable in Problem Hunter pack)
  const eligible = prompts.filter(p => p.matchMode !== 'imosl_code');
  const shuffled = [...(eligible.length >= count ? eligible : prompts)];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  return shuffled.slice(0, count);
}
