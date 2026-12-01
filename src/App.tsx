import { useCallback, useEffect, useRef, useState } from 'react';
declare const __BUILD_TS__: string | undefined;
import type { Meta, ProblemLookup, Prompt } from './engine/types';
import { diveNumber, getDailyDive, getFeaturedClassicDive, getPackDive, getRandomDive, localToday } from './engine/daily';
import { loadStats, recordDailyCompletion, recordDivePlayed, type KrillionStats } from './engine/storage';
import { medalBand } from './engine/types';
import { COPY, MAX_UNITS } from './theme/world';
import { isMuted, setMuted } from './engine/sfx';
import Navbar from './components/Navbar';
import ClimbScene from './components/ClimbScene';
import DepthRuler from './components/DepthRuler';
import HomeDeck from './components/HomeDeck';
import DivePlay, { type RoundResult } from './components/DivePlay';
import DiveSummary from './components/DiveSummary';
import PackBrowser from './components/PackBrowser';
import PartyRoom from './components/PartyRoom';
import BugReportModal from './components/BugReportModal';
import { trackEvent, type TelemetryContext } from './engine/telemetry';

type View =
  | { kind: 'home' }
  | { kind: 'browse'; pack: string | null }
  | { kind: 'party'; initialCode?: string | null }
  | { kind: 'play'; sessionId: number; dive: Prompt[]; timed: boolean; daily: boolean; label: string }
  | { kind: 'summary'; rounds: RoundResult[]; score: number; daily: boolean; label: string; depth: number };

export default function App() {
  const [prompts, setPrompts] = useState<Prompt[] | null>(null);
  const [lookup, setLookup] = useState<ProblemLookup | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [stats, setStats] = useState<KrillionStats>(() => loadStats());
  const [view, setView] = useState<View>({ kind: 'home' });
  const [randomTimed, setRandomTimed] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [muted, setMutedState] = useState(isMuted());
  const [bugOpen, setBugOpen] = useState(false);
  const sessionCounter = useRef(0);

  // progress plumbing: where the climb should be, and where the backdrop reports it actually is
  const [targetDepth, setTargetDepth] = useState(0);
  const [displayDepth, setDisplayDepth] = useState(0);
  const [plungePulse, setPlungePulse] = useState(0);
  const [plungePoints, setPlungePoints] = useState(0);
  const [climbMoving, setClimbMoving] = useState(false);
  const [roundInfo, setRoundInfo] = useState<{ current: number; total: number } | null>(null);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      document.documentElement.style.setProperty('--mx', `${(e.clientX / window.innerWidth) * 100}%`);
      document.documentElement.style.setProperty('--my', `${(e.clientY / window.innerHeight) * 100}%`);
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const u = params.get('u');
    if (u !== null) {
      setTargetDepth(Math.max(0, Math.min(MAX_UNITS, Number(u) || 0)));
    }
    const partyCode = params.get('party');
    if (partyCode) {
      setView({ kind: 'party', initialCode: partyCode });
    }
    trackEvent('session_start', { hasPartyParam: Boolean(partyCode) });
    const bust = `v=${typeof __BUILD_TS__ !== 'undefined' ? __BUILD_TS__ : ''}`;
    Promise.all([
      fetch(`data/prompts.json?${bust}`, { cache: 'no-cache' }).then(r => r.json()),
      fetch(`data/problem_lookup.json?${bust}`, { cache: 'no-cache' }).then(r => r.json()),
      fetch(`data/meta.json?${bust}`, { cache: 'no-cache' }).then(r => r.json()),
    ]).then(([p, l, m]) => {
      setPrompts(p);
      setLookup(l);
      setMeta(m);
    }).catch(e => setError(String(e)));
  }, []);

  const refreshStats = () => setStats(loadStats());

  const startDive = (dive: Prompt[], timed: boolean, daily: boolean, label: string) => {
    if (dive.length === 0) return;
    sessionCounter.current += 1;
    setTargetDepth(0);
    trackEvent('game_start', { label, daily, timed, rounds: dive.length, prompts: dive.map(p => p.id) });
    setView({ kind: 'play', sessionId: sessionCounter.current, dive, timed, daily, label });
  };

  const finishDive = (rounds: RoundResult[], score: number, daily: boolean, label: string) => {
    const maxScore = rounds.length * 100;
    if (daily) {
      recordDailyCompletion({
        date: localToday(),
        score,
        medal: medalBand(score),
        rounds: rounds.map(r => ({ promptId: r.prompt.id, tier: r.tier, answer: r.answer })),
      });
    } else {
      recordDivePlayed(score, maxScore);
    }
    refreshStats();
    trackEvent('game_complete', {
      label,
      daily,
      score,
      maxScore,
      rounds: rounds.length,
      results: rounds.map(r => ({ id: r.prompt.id, ans: r.answer || '', tier: r.tier })),
    });
    const finalDepth = Math.round((score / Math.max(1, maxScore)) * MAX_UNITS);
    setTargetDepth(finalDepth);
    setView({ kind: 'summary', rounds, score, daily, label, depth: finalDepth });
  };

  const goHome = () => {
    refreshStats();
    setTargetDepth(0);
    setRoundInfo(null);
    setView({ kind: 'home' });
  };

  // These go into effect dependencies inside DivePlay, so they must keep their identity between renders:
  // with fresh functions on every render each effect re-ran, set state here, and caused the next render.
  const handlePlunge = useCallback((points: number) => {
    setPlungePoints(points);
    setPlungePulse(p => p + 1);
  }, []);
  const handleProgress = useCallback((units: number) => setTargetDepth(units), []);
  const handleRoundInfo = useCallback((current: number, total: number) => {
    setRoundInfo(prev => (prev && prev.current === current && prev.total === total ? prev : { current, total }));
  }, []);

  const toggleMute = () => {
    const next = !muted;
    setMuted(next);
    setMutedState(next);
  };

  let content;
  if (error) {
    content = <div className="page"><div className="loading-screen">Failed to load dataset: {error}</div></div>;
  } else if (!prompts) {
    content = <div className="loading-screen">Shuffling the shortlist…</div>;
  } else if (view.kind === 'home') {
    content = (
      <HomeDeck
        prompts={prompts}
        meta={meta}
        stats={stats}
        randomTimed={randomTimed}
        setRandomTimed={setRandomTimed}
        onPlayDaily={() => startDive(getDailyDive(prompts), true, true, `${COPY.dailyLabel} #${diveNumber(localToday())}`)}
        onPlayFeatured={() => startDive(getFeaturedClassicDive(prompts), true, false, COPY.classicLabel)}
        onPlayRandom={(timed) => startDive(getRandomDive(prompts, 7), timed, false, COPY.randomLabel)}
        onBrowsePack={(pack) => setView({ kind: 'browse', pack })}
        onOpenParty={() => setView({ kind: 'party', initialCode: null })}
      />
    );
  } else if (view.kind === 'party') {
    content = (
      <PartyRoom
        prompts={prompts}
        lookup={lookup}
        initialRoomCode={view.initialCode}
        onExit={goHome}
        onProgress={handleProgress}
        onRoundInfo={handleRoundInfo}
      />
    );
  } else if (view.kind === 'browse') {
    content = (
      <PackBrowser
        prompts={prompts}
        stats={stats}
        initialPack={view.pack}
        timed={randomTimed}
        setTimed={setRandomTimed}
        onBack={goHome}
        onPlaySingle={(p) => startDive([p], randomTimed, false, `Drill: ${p.title}`)}
        onPlayPack={(pack, label) => startDive(getRandomDive(getPackDive(prompts, pack), 7), randomTimed, false, label)}
      />
    );
  } else if (view.kind === 'play') {
    content = (
      <DivePlay
        key={view.sessionId}
        dive={view.dive}
        lookup={lookup}
        timed={view.timed}
        onProgress={handleProgress}
        onPlunge={handlePlunge}
        climbMoving={climbMoving}
        shownUnits={displayDepth}
        onRoundInfo={handleRoundInfo}
        onFinish={(rounds, score) => finishDive(rounds, score, view.daily, view.label)}
        onQuit={goHome}
      />
    );
  } else {
    content = (
      <DiveSummary
        rounds={view.rounds}
        score={view.score}
        daily={view.daily}
        label={view.label}
        depth={view.depth}
        onPlayAgain={() => startDive(getRandomDive(prompts, 7), randomTimed, false, COPY.randomLabel)}
        onHome={goHome}
      />
    );
  }

  const playing = (view.kind === 'play' || view.kind === 'party') ? roundInfo : null;
  const showDepth = view.kind === 'play' || view.kind === 'summary' || view.kind === 'party';
  const activePrompt = view.kind === 'play' && roundInfo ? view.dive[roundInfo.current] : undefined;
  const bugContext: TelemetryContext = {
    view: view.kind,
    mode: view.kind === 'play' ? view.label : view.kind,
    promptId: activePrompt?.id,
    promptTitle: activePrompt?.title,
  };
  return (
    <div className={'app-shell' + (view.kind === 'play' && climbMoving ? ' travelling' : '')}>
      <ClimbScene target={targetDepth} onProgress={setDisplayDepth} plungePulse={plungePulse} plungePoints={plungePoints} celebration={view.kind === 'summary'} onMoving={setClimbMoving} />
      <Navbar
        stats={stats}
        depth={displayDepth}
        muted={muted}
        onToggleMute={toggleMute}
        onHome={goHome}
        onOpenParty={() => setView({ kind: 'party', initialCode: null })}
        onReportBug={() => setBugOpen(true)}
        playing={playing}
        showDepth={showDepth}
      />
      {view.kind === 'play' && <DepthRuler depth={displayDepth} />}
      {content}
      {bugOpen && <BugReportModal context={bugContext} onClose={() => setBugOpen(false)} />}
    </div>
  );
}
