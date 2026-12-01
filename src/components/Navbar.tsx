import { Bug, Flame, Trophy, Users, Volume2, VolumeX } from 'lucide-react';
import type { KrillionStats } from '../engine/storage';
import { COPY, formatUnitsShort } from '../theme/world';
import OlyMark from './OlyMark';

interface Props {
  stats: KrillionStats;
  depth: number;
  muted: boolean;
  onToggleMute: () => void;
  onHome: () => void;
  onOpenParty?: () => void;
  onReportBug?: () => void;
  playing?: { current: number; total: number } | null;
  showDepth?: boolean;
}

export default function Navbar({ stats, depth, muted, onToggleMute, onHome, onOpenParty, onReportBug, playing, showDepth }: Props) {
  return (
    <nav className="navbar">
      <div className="navbar-inner">
        <button className="navbar-brand" onClick={onHome} aria-label="Krillion home">
          <OlyMark />
          <span className="navbar-brand-name">Krillion</span>
        </button>
        {playing && (
          <div className="navbar-center">
            <div className="hud-dots">
              {Array.from({ length: playing.total }, (_, i) => (
                <span key={i} className={'hud-dot' + (i === playing.current ? ' active' : '')} />
              ))}
            </div>
            <span className="hud-progress-label">{playing.current + 1}/{playing.total}</span>
          </div>
        )}
        <div className="navbar-right">
          {!playing && onOpenParty && (
            <button className="nav-chip nav-party-btn" onClick={onOpenParty} title="Olympiad Party (multiplayer)">
              <Users size={13} strokeWidth={1.75} /> Party
            </button>
          )}
          {!playing && stats.streak > 0 && (
            <span className="nav-chip" title="Day streak"><Flame size={13} strokeWidth={1.75} />{stats.streak}</span>
          )}
          {!playing && stats.bestScore > 0 && (
            <span className="nav-chip" title="Best score"><Trophy size={13} strokeWidth={1.75} />{stats.bestScore}</span>
          )}
          {showDepth && (
            <span className="nav-chip depth-chip">{COPY.hudProgressLabel} {formatUnitsShort(depth).replace('M','')}</span>
          )}
          {onReportBug && (
            <button className="icon-btn" onClick={onReportBug} aria-label="Report bug" title="Report bug or missing answer">
              <Bug size={15} strokeWidth={1.75} />
            </button>
          )}
          <button className="icon-btn" onClick={onToggleMute} aria-label="Toggle sound">
            {muted ? <VolumeX size={15} strokeWidth={1.75} /> : <Volume2 size={15} strokeWidth={1.75} />}
          </button>
        </div>
      </div>
    </nav>
  );
}
