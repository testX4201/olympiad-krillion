export type Tier = 'plankton' | 'too_clever' | 'schooler' | 'rare' | 'deep_cut' | 'krillion';
export type OutcomeTier = Tier | 'no_echo';

export interface TierMeta {
  label: string;
  points: number;
  color: string;
  emoji: string;
  tagline: string;
}

export const TIER_META: Record<OutcomeTier, TierMeta> = {
  no_echo: { label: 'Fakesolve', points: 0, color: '#64748b', emoji: '⬛', tagline: 'Timed out or passed.' },
  plankton: { label: 'Trivial', points: 10, color: '#38bdf8', emoji: '🟦', tagline: 'Left as an exercise to the reader.' },
  too_clever: { label: 'Too Clever', points: 15, color: '#f59e0b', emoji: '🟨', tagline: 'The "obscure" flex everyone reaches for.' },
  schooler: { label: 'Standard', points: 30, color: '#2dd4bf', emoji: '🟩', tagline: 'Solid pull. Right out of the handout.' },
  rare: { label: 'Slick', points: 60, color: '#818cf8', emoji: '🟪', tagline: 'Genuinely uncommon. Clean insight.' },
  deep_cut: { label: 'Shortlist #8', points: 85, color: '#e879f9', emoji: '🔮', tagline: 'Buried at the bottom of the Shortlist.' },
  krillion: { label: 'Special Prize', points: 100, color: '#fbbf24', emoji: '🏆', tagline: 'Peak olympiad rarity. One in a Krillion.' },
};

export const TIER_ORDER: Tier[] = ['plankton', 'too_clever', 'schooler', 'rare', 'deep_cut', 'krillion'];

export interface MedalBand {
  min: number;
  label: string;
}

export const MEDAL_BANDS: MedalBand[] = [
  { min: 600, label: 'IMO Special Prize' },
  { min: 450, label: '42/42 Sweep' },
  { min: 351, label: 'Gold Medalist' },
  { min: 251, label: 'Silver Medalist' },
  { min: 151, label: 'Bronze Medalist' },
  { min: 0, label: 'Honorable Mention' },
];

export function medalBand(score: number): string {
  for (const b of MEDAL_BANDS) {
    if (score >= b.min) return b.label;
  }
  return 'Honorable Mention';
}

export interface AnswerEntry {
  id: string;
  canonical: string;
  aliases?: string[];
  tier: Tier;
  detail?: string;
  statement?: string;
  aopsQuery?: string;
}

export type MatchMode = 'text' | 'person' | 'host_year' | 'imosl_code' | 'imo_code' | 'usamo_code' | 'number';
export type Pack = 'theorems' | 'theory' | 'imo_lore' | 'problem_hunter' | 'culture' | 'numbers';
export type DailySlot = 'subject_theorem' | 'theory' | 'imo_history' | 'imo_people' | 'imosl_hunter' | 'problem_hunter_2' | 'culture';

export interface Prompt {
  id: string;
  pack: Pack;
  dailySlot: DailySlot;
  featuredClassic?: boolean;
  title: string;
  scopeNote: string;
  placeholder: string;
  matchMode: MatchMode;
  stripSuffixes?: string[];
  highlightTerm?: string;
  sourceLabel: string;
  answers: AnswerEntry[];
  /** matchMode 'number': a number that is not among `answers` is judged by this rule (see engine/numbers.ts) */
  rule?: string;
  /** matchMode 'number': also read "10^9+7", "2^61-1", "12!" (off where typing the formula would give the answer away) */
  expressions?: boolean;
  /** matchMode 'number': what earns each tier, shown on the result card, since the listed answers are only examples */
  tierNotes?: Partial<Record<Tier, string>>;
}

export interface ImoslLookupEntry { subject: string; year: number; code: string }
export interface ImoLookupEntry { year: number; num: number; perfectSolves: number | null; proposerCountry: string | null }
export interface UsamoLookupEntry { year: number; num: number }

export interface ProblemLookup {
  imosl: Record<string, ImoslLookupEntry>;
  imo: Record<string, ImoLookupEntry>;
  usamo: Record<string, UsamoLookupEntry>;
}

export interface Meta {
  generatedAt: string;
  promptCount: number;
  totalAnswers: number;
  imoslProblemCount: number;
  imoProblemCount: number;
  usamoProblemCount: number;
  imoGoldMedalistCount: number;
  imoEditionCount: number;
  sources: string[];
}
