import { ArrowRight, Infinity as InfinityIcon, Timer } from 'lucide-react';
import type { Meta, Prompt } from '../engine/types';
import { diveNumber, localToday } from '../engine/daily';
import type { KrillionStats } from '../engine/storage';
import { COPY } from '../theme/world';

interface Props {
  prompts: Prompt[];
  meta: Meta | null;
  stats: KrillionStats;
  onPlayDaily: () => void;
  onPlayFeatured: () => void;
  onPlayRandom: (timed: boolean) => void;
  onBrowsePack: (pack: string | null) => void;
  randomTimed: boolean;
  setRandomTimed: (v: boolean) => void;
}

export default function HomeDeck({ prompts, stats, onPlayDaily, onPlayFeatured, onPlayRandom, onBrowsePack, randomTimed, setRandomTimed }: Props) {
  const today = localToday();
  const diveN = diveNumber(today);
  const doneToday = stats.dailyHistory[today];
  const dateLabel = new Date(today + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' }).toUpperCase();

  return (
    <div className="page-center">
      <section className="hero hero-dock">
        <div className="hero-dock-top">
          <div className="hero-dock-copy">
            <div className="hero-eyebrow">{COPY.dailyLabel.toUpperCase()} #{diveN} · {dateLabel}</div>
            <h1>{COPY.homeTitle}</h1>
          </div>
          <button className="btn btn-cyan hero-dock-cta" onClick={onPlayDaily}>
            {doneToday ? COPY.replayButton : COPY.startButton} <ArrowRight size={16} strokeWidth={1.75} />
          </button>
        </div>
        <div className="hero-secondary">
          <button className="btn btn-outline btn-sm" onClick={() => onPlayRandom(randomTimed)}>{COPY.randomLabel}</button>
          <button className="btn btn-ghost btn-sm" onClick={onPlayFeatured}>{COPY.classicLabel}</button>
          <button className="btn btn-ghost btn-sm" onClick={() => onBrowsePack(null)}>Packs ({prompts.length})</button>
          <button
            className="btn btn-ghost btn-sm timer-toggle-btn"
            onClick={() => setRandomTimed(!randomTimed)}
            title={randomTimed ? 'Timed (25s per prompt) — click for untimed' : 'Untimed — click for 25s timer'}
          >
            {randomTimed ? <><Timer size={13} strokeWidth={1.75} /> 25s</> : <><InfinityIcon size={13} strokeWidth={1.75} /> Untimed</>}
          </button>
          {doneToday && <span className="hero-played">{doneToday.score}/700 · {doneToday.medal}</span>}
        </div>
      </section>
    </div>
  );
}
