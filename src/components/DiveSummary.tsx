import { useState } from 'react';
import { Check, ChevronDown, ChevronUp, Copy, RotateCcw } from 'lucide-react';
import type { RoundResult } from './DivePlay';
import { medalBand, TIER_META, TIER_ORDER, type Tier } from '../engine/types';
import MathText from './MathText';
import { formatProgress } from '../theme/world';

interface Props {
  rounds: RoundResult[];
  score: number;
  daily: boolean;
  label: string;
  depth: number;
  onPlayAgain: () => void;
  onHome: () => void;
}

export default function DiveSummary({ rounds, score, label, depth, onPlayAgain, onHome }: Props) {
  const [expanded, setExpanded] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const maxScore = rounds.length * 100;
  const scaled = Math.round((score / Math.max(1, maxScore)) * 700);
  const medal = medalBand(scaled);

  const shareCard = () => {
    const lines = rounds.map((r, i) => {
      const m = TIER_META[r.tier];
      return `${m.emoji} ${i + 1}. ${m.label} +${m.points}${r.answer ? ' — ' + r.answer : ''}`;
    });
    const text = `🐋 Krillion: Math Olympiad — ${label} — ${score}/${maxScore} · ${formatProgress(depth)} (${medal})\n` + lines.join('\n');
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    });
  };

  return (
    <div className="page-center"><div className="play-stage">
      <div className="card scorecard-hero">
        <div className="eyebrow">{label} — COMPLETE</div>
        <div className="score-big">{score}<span className="of"> / {maxScore}</span></div>
        <div className="score-depth-line">{formatProgress(depth)}</div>
        <div><span className="medal-badge">{medal}</span></div>
        <div className="mosaic">
          {rounds.map((r, i) => {
            const m = TIER_META[r.tier];
            return (
              <span key={i} className="mosaic-tile" data-tier={r.tier} title={`${r.prompt.title} — ${m.label} +${m.points}`}>
                <span className="pts">{m.points > 0 ? `+${m.points}` : '0'}</span>
                <span className="lbl">{m.label.split(' ')[0]}</span>
              </span>
            );
          })}
        </div>
        <div className="summary-actions">
          <button className="btn btn-ink" onClick={shareCard}>
            {copied ? <><Check size={15} strokeWidth={1.75} /> Copied</> : <><Copy size={15} strokeWidth={1.75} /> Copy Share Card</>}
          </button>
          <button className="btn btn-outline" onClick={onPlayAgain}><RotateCcw size={14} strokeWidth={1.75} /> Play Again</button>
          <button className="btn btn-ghost" onClick={onHome}>Home</button>
        </div>
      </div>

      <div className="ledger">
        {rounds.map((r, i) => {
          const m = TIER_META[r.tier];
          const isOpen = expanded === i;
          return (
            <div key={i} className="card ledger-row">
              <span className="ledger-tierbar" style={{ background: `var(--tier-${r.tier}-fg)` }} />
              <button className="ledger-head" onClick={() => setExpanded(isOpen ? null : i)}>
                <span className="ledger-num">{String(i + 1).padStart(2, '0')}</span>
                <span className="ledger-title"><MathText text={r.prompt.title} /></span>
                <span className="ledger-right">
                  <span className="ledger-answer">{r.answer ?? '—'}</span>
                  <span className="ledger-pts" style={{ color: `var(--tier-${r.tier}-fg)` }}>+{m.points} · {m.label}</span>
                </span>
                {isOpen ? <ChevronUp size={15} strokeWidth={1.75} className="ledger-chev" /> : <ChevronDown size={15} strokeWidth={1.75} className="ledger-chev" />}
              </button>
              {isOpen && (
                <div className="ledger-detail">
                  <RoundDetail r={r} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div></div>
  );
}

function RoundDetail({ r }: { r: RoundResult }) {
  const entry = r.answer ? r.prompt.answers.find(a => a.canonical === r.answer) : null;
  const detail = entry?.detail ?? r.detail;
  return (
    <div>
      {detail && <div className="tex-detail"><MathText text={detail} /></div>}
      {entry?.statement && (
        <div className="tex-statement" style={{ marginBottom: 12 }}>
          <MathText text={entry.statement} highlightTerm={r.prompt.highlightTerm} />
        </div>
      )}
      <div className="ladder">
        {TIER_ORDER.map(t => {
          const xs = r.prompt.answers.filter(a => a.tier === t as Tier);
          const note = r.prompt.tierNotes?.[t];
          if (!xs.length && !note) return null;
          const m = TIER_META[t];
          const mine = r.answer && r.tier === t;
          return (
            <div key={t} className={'ladder-row' + (mine ? ' mine' : '')}>
              <span className="ladder-tier" data-tier={t}>{m.label} +{m.points}</span>
              <span className="ladder-examples">
                {note ? `${note} (${xs.slice(0, 2).map(a => a.canonical).join(', ')})` : xs.slice(0, 3).map(a => a.canonical).join(' · ')}
              </span>
              {mine && <span className="your-pick">YOUR PICK</span>}
              <span className="ladder-count">{r.prompt.matchMode === 'number' ? '∞' : xs.length}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
