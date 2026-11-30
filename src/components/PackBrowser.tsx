import { useMemo, useState } from 'react';
import { ArrowLeft, Infinity as InfinityIcon, Search, Timer } from 'lucide-react';
import type { Prompt } from '../engine/types';
import { TIER_META } from '../engine/types';
import type { KrillionStats } from '../engine/storage';
import MathText from './MathText';

interface Props {
  prompts: Prompt[];
  stats: KrillionStats;
  initialPack: string | null;
  timed: boolean;
  setTimed: (v: boolean) => void;
  onPlaySingle: (prompt: Prompt) => void;
  onPlayPack: (pack: string, label: string) => void;
  onBack: () => void;
}

const PACK_LABELS: Record<string, string> = {
  theorems: 'Theorems & Theory', imo_lore: 'IMO Lore', problem_hunter: 'Problem Hunter', culture: 'Culture & Camp', numbers: 'Numbers',
};

export default function PackBrowser({ prompts, stats, initialPack, timed, setTimed, onPlaySingle, onPlayPack, onBack }: Props) {
  const [filter, setFilter] = useState<string | null>(initialPack);
  const [query, setQuery] = useState('');

  const packCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const p of prompts) {
      const k = p.pack === 'theory' ? 'theorems' : p.pack;
      counts[k] = (counts[k] ?? 0) + 1;
    }
    return counts;
  }, [prompts]);

  const visible = useMemo(() => {
    let list = prompts;
    if (filter === 'theorems') list = list.filter(p => p.pack === 'theorems' || p.pack === 'theory');
    else if (filter) list = list.filter(p => p.pack === filter);
    const q = query.trim().toLowerCase();
    if (q) {
      list = list.filter(p =>
        p.title.toLowerCase().includes(q) ||
        p.scopeNote.toLowerCase().includes(q) ||
        p.id.toLowerCase().includes(q)
      );
    }
    return list;
  }, [prompts, filter, query]);

  return (
    <div className="page">
      <div className="back-row">
        <button className="back-link" onClick={onBack}><ArrowLeft size={14} strokeWidth={1.75} /> Home</button>
      </div>
      <div className="browser-controls">
        {Object.entries(PACK_LABELS).map(([pk, lbl]) => (
          <button key={pk} className={'filter-pill' + (filter === pk ? ' active' : '')} onClick={() => setFilter(filter === pk ? null : pk)}>
            {lbl} <span className="pill-count">{packCounts[pk] ?? 0}</span>
          </button>
        ))}
        <div className="seg" style={{ marginLeft: 'auto' }}>
          <button className={'seg-btn' + (timed ? ' active' : '')} onClick={() => setTimed(true)}><Timer size={12} strokeWidth={1.75} /> 25s</button>
          <button className={'seg-btn' + (!timed ? ' active' : '')} onClick={() => setTimed(false)}><InfinityIcon size={12} strokeWidth={1.75} /> Untimed</button>
        </div>
        {filter && (
          <button className="btn btn-ink btn-sm" onClick={() => onPlayPack(filter, `${PACK_LABELS[filter] ?? filter} Pack`)}>
            Play 7 from {PACK_LABELS[filter] ?? filter}
          </button>
        )}
      </div>
      <div className="browser-search">
        <Search size={14} strokeWidth={1.75} className="browser-search-icon" />
        <input
          type="text"
          className="browser-search-input"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder={`Search ${prompts.length} prompts (e.g. prime, triangle, IMO, game)…`}
          aria-label="Search prompts"
        />
        {query && (
          <button className="browser-search-clear" onClick={() => setQuery('')} aria-label="Clear search">×</button>
        )}
      </div>
      <div className="prompt-list">
        {visible.map(p => {
          const best = stats.bestTiers[p.id];
          return (
            <div key={p.id} className="card prompt-row">
              <div className="prompt-row-main">
                <div className="prompt-row-title"><MathText text={p.title} /></div>
                <div className="prompt-row-sub">
                  {p.matchMode === 'number' ? '∞ answers' : `${p.answers.length.toLocaleString()} answers`} · {p.pack === 'theory' ? 'Theorems & Theory' : (PACK_LABELS[p.pack] ?? p.pack)}{p.featuredClassic ? ' · classic' : ''}
                </div>
              </div>
              {best && <span className="best-stamp" data-tier={best}>{TIER_META[best].label}</span>}
              <button className="btn btn-outline btn-sm" onClick={() => onPlaySingle(p)}>Play</button>
            </div>
          );
        })}
        {visible.length === 0 && (
          <div className="card prompt-row" style={{ justifyContent: 'center', color: 'var(--ink-muted)' }}>
            No prompts match "{query}".
          </div>
        )}
      </div>
    </div>
  );
}
