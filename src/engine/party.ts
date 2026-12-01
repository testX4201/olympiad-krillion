import type { OutcomeTier, ProblemLookup, Prompt, Tier } from './types';
import { TIER_META } from './types';
import { matchAnswer } from './matcher';

export type PartyPhase = 'lobby' | 'playing' | 'reveal' | 'podium';
export type ClashMode = 'half' | 'zero' | 'off';

export interface PartySettings {
  pack: string; // 'mix' | 'theorems' | 'theory' | 'culture' | 'imo_lore' | 'numbers' | 'problem_hunter'
  rounds: number;
  seconds: number;
  clashMode: ClashMode;
}

export interface PartyPlayer {
  id: string;
  name: string;
  color: string;
  badge: string;
  isHost: boolean;
  isBot?: boolean;
  score: number;
  connected: boolean;
  locked: boolean;
  joinedMidGame?: boolean;
}

export interface PlayerSubmission {
  playerId: string;
  playerName: string;
  playerColor: string;
  rawInput: string;
  canonical: string | null;
  tier: OutcomeTier;
  basePoints: number;
  points: number;
  clashedWith: string[];
  matchKind: 'exact' | 'typo' | 'miss';
  detail: string;
  elapsedMs: number;
}

export interface PartyRoundRecord {
  roundIdx: number;
  promptId: string;
  promptTitle: string;
  results: PlayerSubmission[];
}

export interface PartyReaction {
  id: string;
  playerId: string;
  playerName: string;
  label: string;
  color: string;
  ts: number;
}

export interface PartyState {
  roomCode: string;
  phase: PartyPhase;
  settings: PartySettings;
  players: PartyPlayer[];
  roundIdx: number;
  totalRounds: number;
  promptIds: string[];
  /** Epoch ms when current playing round ends (synchronized via remainingMs) */
  roundEndsAt: number | null;
  /** Remaining ms sent at broadcast time to avoid host/client clock skew */
  remainingMs: number | null;
  history: PartyRoundRecord[];
  latestRound: PartyRoundRecord | null;
}

export const PARTY_COLORS = [
  '#38bdf8', '#f472b6', '#a78bfa', '#34d399',
  '#fbbf24', '#fb7185', '#2dd4bf', '#818cf8',
  '#fb923c', '#4ade80',
];

export const PARTY_BADGES = [
  'IMO', 'MOP', 'GEO', 'NT', 'ALG', 'CMB', 'OTIS', 'ORZ', 'QED', 'FIN',
];

export const PARTY_REACTIONS = [
  'orz', 'clashed!', 'trivial', 'fakesolve', 'slick!', 'deep cut!',
];

export const PARTY_PACKS: { id: string; label: string }[] = [
  { id: 'mix', label: 'All Mix (No IMOSL Hunts)' },
  { id: 'culture', label: 'Olympiad Culture & Camps' },
  { id: 'theorems', label: 'Theorems & Inequalities' },
  { id: 'theory', label: 'Theory & Techniques' },
  { id: 'imo_lore', label: 'IMO Lore & People' },
  { id: 'numbers', label: 'Numbers & Constants' },
];

export const BOT_ROSTER: { name: string; badge: string; color: string; skill: 'casual' | 'strong' | 'cracked' }[] = [
  { name: 'MOPper', badge: 'MOP', color: '#a78bfa', skill: 'cracked' },
  { name: 'GeoMain', badge: 'GEO', color: '#34d399', skill: 'strong' },
  { name: 'OTISKid', badge: 'OTIS', color: '#fbbf24', skill: 'strong' },
  { name: 'DegenBot', badge: 'ORZ', color: '#f472b6', skill: 'casual' },
  { name: 'ComboWizard', badge: 'CMB', color: '#fb923c', skill: 'cracked' },
];

export const DEFAULT_PARTY_SETTINGS: PartySettings = {
  pack: 'mix',
  rounds: 7,
  seconds: 25,
  clashMode: 'half',
};

const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

export function generateRoomCode(len = 4): string {
  let out = '';
  for (let i = 0; i < len; i++) {
    out += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)];
  }
  return out;
}

export function normalizeRoomCode(raw: string): string {
  return raw.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6);
}

export function peerIdForRoom(code: string): string {
  return `olykrillion-puffer-${normalizeRoomCode(code)}`;
}

export function pickPartyPrompts(allPrompts: Prompt[], pack: string, count: number): Prompt[] {
  let pool = allPrompts.filter(p => p.matchMode !== 'imosl_code');
  if (pack !== 'mix') {
    const filtered = pool.filter(p => p.pack === pack);
    if (filtered.length >= Math.min(3, count)) pool = filtered;
  }
  // Prefer rich, interactive prompts (avoid tiny factual sets when mixing)
  const rich = pool.filter(p => p.matchMode === 'number' || p.answers.length >= 25);
  const src = rich.length >= count ? rich : pool;
  const copy = [...src];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy.slice(0, Math.min(count, copy.length));
}

export interface RawSubmit {
  playerId: string;
  rawInput: string;
  elapsedMs: number;
}

export function evaluateSubmission(
  player: PartyPlayer,
  rawInput: string,
  elapsedMs: number,
  prompt: Prompt,
  lookup: ProblemLookup | null,
): PlayerSubmission {
  const trimmed = rawInput.trim();
  if (!trimmed) {
    return {
      playerId: player.id,
      playerName: player.name,
      playerColor: player.color,
      rawInput: '',
      canonical: null,
      tier: 'no_echo',
      basePoints: 0,
      points: 0,
      clashedWith: [],
      matchKind: 'miss',
      detail: 'No answer submitted.',
      elapsedMs,
    };
  }
  const res = matchAnswer(prompt, trimmed, lookup ?? undefined);
  if (res.status === 'accepted') {
    const basePoints = TIER_META[res.entry.tier].points;
    return {
      playerId: player.id,
      playerName: player.name,
      playerColor: player.color,
      rawInput: trimmed,
      canonical: res.entry.canonical,
      tier: res.entry.tier,
      basePoints,
      points: basePoints,
      clashedWith: [],
      matchKind: res.matchKind,
      detail: res.entry.detail ?? '',
      elapsedMs,
    };
  }
  return {
    playerId: player.id,
    playerName: player.name,
    playerColor: player.color,
    rawInput: trimmed,
    canonical: null,
    tier: 'no_echo',
    basePoints: 0,
    points: 0,
    clashedWith: [],
    matchKind: 'miss',
    detail: res.hint,
    elapsedMs,
  };
}

/** Resolve all submissions for a round, applying duplicate-answer clash rules and updating player scores. */
export function resolvePartyRound(
  players: PartyPlayer[],
  rawSubmits: Map<string, RawSubmit>,
  prompt: Prompt,
  lookup: ProblemLookup | null,
  roundIdx: number,
  clashMode: ClashMode,
): { record: PartyRoundRecord; updatedPlayers: PartyPlayer[] } {
  const activePlayers = players.filter(p => !p.joinedMidGame);
  const subs: PlayerSubmission[] = activePlayers.map(p => {
    const sub = rawSubmits.get(p.id);
    return evaluateSubmission(p, sub?.rawInput ?? '', sub?.elapsedMs ?? 0, prompt, lookup);
  });

  // Detect clashes on exact canonical answer (case-insensitive)
  if (clashMode !== 'off') {
    const byCanon = new Map<string, PlayerSubmission[]>();
    for (const s of subs) {
      if (!s.canonical) continue;
      const key = s.canonical.trim().toLowerCase();
      const arr = byCanon.get(key) ?? [];
      arr.push(s);
      byCanon.set(key, arr);
    }
    for (const group of byCanon.values()) {
      if (group.length < 2) continue;
      for (const s of group) {
        s.clashedWith = group.filter(o => o.playerId !== s.playerId).map(o => o.playerName);
        s.points = clashMode === 'zero' ? 0 : Math.floor(s.basePoints / 2);
      }
    }
  }

  subs.sort((a, b) => (b.points - a.points) || (b.basePoints - a.basePoints) || (a.elapsedMs - b.elapsedMs));

  const gained = new Map<string, number>();
  for (const s of subs) gained.set(s.playerId, s.points);

  const updatedPlayers = players.map(p => ({
    ...p,
    score: p.score + (gained.get(p.id) ?? 0),
    locked: false,
    joinedMidGame: false,
  }));

  return {
    record: {
      roundIdx,
      promptId: prompt.id,
      promptTitle: prompt.title,
      results: subs,
    },
    updatedPlayers,
  };
}

/** Pick a realistic bot answer for solo/hybrid party play. */
export function pickBotAnswer(prompt: Prompt, skill: 'casual' | 'strong' | 'cracked'): string {
  const missChance = skill === 'casual' ? 0.28 : skill === 'strong' ? 0.14 : 0.06;
  if (Math.random() < missChance) return '';
  if (prompt.answers.length === 0) return '';

  const weights: Record<Tier, number> =
    skill === 'cracked'
      ? { plankton: 5, too_clever: 5, schooler: 20, rare: 36, deep_cut: 24, krillion: 10 }
      : skill === 'strong'
      ? { plankton: 12, too_clever: 6, schooler: 34, rare: 32, deep_cut: 13, krillion: 3 }
      : { plankton: 34, too_clever: 8, schooler: 38, rare: 15, deep_cut: 4, krillion: 1 };

  const byTier = new Map<Tier, typeof prompt.answers>();
  for (const a of prompt.answers) {
    const arr = byTier.get(a.tier) ?? [];
    arr.push(a);
    byTier.set(a.tier, arr);
  }
  const available = [...byTier.keys()].filter(t => (weights[t] ?? 0) > 0);
  const totalW = available.reduce((acc, t) => acc + weights[t], 0);
  let r = Math.random() * totalW;
  let chosenTier: Tier = available[0] ?? 'schooler';
  for (const t of available) {
    r -= weights[t];
    if (r <= 0) {
      chosenTier = t;
      break;
    }
  }
  const bucket = byTier.get(chosenTier) ?? prompt.answers;
  const pick = bucket[Math.floor(Math.random() * bucket.length)];
  return pick ? pick.canonical : '';
}

export interface PartyAward {
  title: string;
  winner: string;
  detail: string;
}

export function computePartyAwards(players: PartyPlayer[], history: PartyRoundRecord[]): PartyAward[] {
  const awards: PartyAward[] = [];
  if (history.length === 0 || players.length === 0) return awards;

  // Deepest Cut (highest single-round points, preferring krillion/deep_cut)
  let bestSub: PlayerSubmission | null = null;
  const clashCount = new Map<string, number>();
  const speedSum = new Map<string, { total: number; count: number; name: string }>();

  for (const r of history) {
    for (const s of r.results) {
      if (s.points > 0 && (!bestSub || s.basePoints > bestSub.basePoints || (s.basePoints === bestSub.basePoints && s.points > bestSub.points))) {
        bestSub = s;
      }
      if (s.clashedWith.length > 0) {
        clashCount.set(s.playerName, (clashCount.get(s.playerName) ?? 0) + 1);
      }
      if (s.points > 0 && s.elapsedMs > 0) {
        const cur = speedSum.get(s.playerId) ?? { total: 0, count: 0, name: s.playerName };
        cur.total += s.elapsedMs;
        cur.count += 1;
        speedSum.set(s.playerId, cur);
      }
    }
  }

  if (bestSub && bestSub.canonical) {
    awards.push({
      title: 'Deepest Cut',
      winner: bestSub.playerName,
      detail: `${bestSub.canonical} (${TIER_META[bestSub.tier].label}, +${bestSub.points})`,
    });
  }

  let topSpeed: { name: string; avg: number } | null = null;
  for (const v of speedSum.values()) {
    if (v.count >= Math.min(2, history.length)) {
      const avg = v.total / v.count;
      if (!topSpeed || avg < topSpeed.avg) topSpeed = { name: v.name, avg };
    }
  }
  if (topSpeed) {
    awards.push({
      title: 'Speed Demon',
      winner: topSpeed.name,
      detail: `${(topSpeed.avg / 1000).toFixed(1)}s avg lock-in`,
    });
  }

  let topClash: { name: string; count: number } | null = null;
  for (const [name, count] of clashCount.entries()) {
    if (!topClash || count > topClash.count) topClash = { name, count };
  }
  if (topClash && topClash.count > 0) {
    awards.push({
      title: 'Hivemind Magnet',
      winner: topClash.name,
      detail: `Clashed ${topClash.count} time${topClash.count === 1 ? '' : 's'}`,
    });
  }

  return awards;
}

export function buildDiscordPartySummary(state: PartyState): string {
  const ranked = [...state.players].sort((a, b) => b.score - a.score);
  const maxScore = state.totalRounds * 100;
  const lines = [
    `Olympiad Party (${state.roomCode}) — ${state.totalRounds} Rounds · Clash: ${state.settings.clashMode}`,
    ...ranked.map((p, i) => `${i + 1}. ${p.name} — ${p.score}/${maxScore}`),
  ];
  return lines.join('\n');
}
