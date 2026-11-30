import { ArrowRight, Infinity as InfinityIcon, Timer } from 'lucide-react';
import type { Meta, Prompt } from '../engine/types';
import { diveNumber, localToday } from '../engine/daily';
import type { KrillionStats } from '../engine/storage';
import { COPY } from '../theme/world';
import OlyMark from './OlyMark';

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

const SLOT_TAGS = ['Theorem', 'Theory', 'IMO', 'Medalists', 'IMOSL', 'Problem', 'Culture'];

export default function HomeDeck({ prompts, meta, stats, onPlayDaily, onPlayFeatured, onPlayRandom, onBrowsePack, randomTimed, setRandomTimed }: Props) {
  const today = localToday();
  const diveN = diveNumber(today);
  const doneToday = stats.dailyHistory[today];
  const dateLabel = new Date(today + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }).toUpperCase();

  return (
    <div className="page-center">
      <div className="home-brand">
        <OlyMark size={44} />
      </div>
      <section className="hero">
        <div className="hero-eyebrow">{COPY.dailyLabel.toUpperCase()} #{diveN} · {dateLabel}</div>
        <h1>{COPY.homeTitle}</h1>
        <p className="hero-sub">{COPY.homeSubtitle}</p>
        <div className="hero-slots">
          {SLOT_TAGS.map(t => <span key={t} className="hero-slot">{t}</span>)}
        </div>
        <div className="hero-cta-row">
          <button className="btn btn-cyan" onClick={onPlayDaily}>
            {doneToday ? COPY.replayButton : COPY.startButton} <ArrowRight size={16} strokeWidth={1.75} />
          </button>
          {doneToday && <span className="hero-played">Scored {doneToday.score}/700 · {doneToday.medal}</span>}
        </div>
        <div className="hero-secondary">
          <button className="btn btn-outline btn-sm" onClick={onPlayFeatured}>{COPY.classicLabel}</button>
          <div className="seg">
            <button className={'seg-btn' + (randomTimed ? ' active' : '')} onClick={() => setRandomTimed(true)}>
              <Timer size={12} strokeWidth={1.75} /> 25s
            </button>
            <button className={'seg-btn' + (!randomTimed ? ' active' : '')} onClick={() => setRandomTimed(false)}>
              <InfinityIcon size={12} strokeWidth={1.75} /> Untimed
            </button>
          </div>
          <button className="btn btn-outline btn-sm" onClick={() => onPlayRandom(randomTimed)}>{COPY.randomLabel}</button>
          <button className="btn btn-ghost btn-sm" onClick={() => onBrowsePack(null)}>Packs ({prompts.length})</button>
        </div>
      </section>
      {meta && (
        <div className="data-strip">
          {meta.imoGoldMedalistCount.toLocaleString()} IMO Gold Medalists · {meta.imoslProblemCount} IMOSL · {meta.imoProblemCount} IMO · {meta.usamoProblemCount} USAMO · {meta.totalAnswers.toLocaleString()} verified answers
        </div>
      )}
    </div>
  );
}
