import type { OutcomeTier, Tier } from './types';

export interface DailyRecord {
  date: string;
  score: number;
  medal: string;
  rounds: { promptId: string; tier: OutcomeTier; answer?: string }[];
}

export interface KrillionStats {
  dailyHistory: Record<string, DailyRecord>;
  streak: number;
  bestScore: number;
  bestTiers: Record<string, Tier>; // promptId -> best tier ever
  totalDives: number;
}

const KEY = 'krillion-stats-v1';

export function loadStats(): KrillionStats {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        dailyHistory: parsed.dailyHistory ?? {},
        streak: parsed.streak ?? 0,
        bestScore: parsed.bestScore ?? 0,
        bestTiers: parsed.bestTiers ?? {},
        totalDives: parsed.totalDives ?? 0,
      };
    }
  } catch { /* ignore */ }
  return { dailyHistory: {}, streak: 0, bestScore: 0, bestTiers: {}, totalDives: 0 };
}

export function saveStats(s: KrillionStats): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch { /* ignore */ }
}

const TIER_RANK: Record<string, number> = {
  plankton: 1, too_clever: 2, schooler: 3, rare: 4, deep_cut: 5, krillion: 6,
};

export function recordRoundBest(promptId: string, tier: Tier): void {
  const s = loadStats();
  const cur = s.bestTiers[promptId];
  if (!cur || TIER_RANK[tier] > TIER_RANK[cur]) {
    s.bestTiers[promptId] = tier;
    saveStats(s);
  }
}

function yesterdayOf(dateStr: string): string {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(y, m - 1, d - 1);
  const yy = dt.getFullYear();
  const mm = String(dt.getMonth() + 1).padStart(2, '0');
  const dd = String(dt.getDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

/** Increment totalDives + bestScore for ANY dive (featured/random/pack). */
export function recordDivePlayed(score: number, maxScore: number): KrillionStats {
  const s = loadStats();
  s.totalDives += 1;
  if (maxScore >= 700 && score > s.bestScore) s.bestScore = score;
  saveStats(s);
  return s;
}

export function recordDailyCompletion(rec: DailyRecord): KrillionStats {
  const s = loadStats();
  const isNew = !s.dailyHistory[rec.date];
  s.dailyHistory[rec.date] = rec;
  if (rec.score > s.bestScore) s.bestScore = rec.score;
  if (isNew) {
    s.totalDives += 1;
    // streak: consecutive if yesterday done (or already counted today continuing)
    const yd = yesterdayOf(rec.date);
    if (s.dailyHistory[yd]) {
      s.streak += 1;
    } else {
      s.streak = 1;
    }
  }
  saveStats(s);
  return s;
}
