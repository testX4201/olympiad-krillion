import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { ArrowRight, Check, ChevronDown, ChevronUp, ExternalLink, Flag, Search, Timer, X } from 'lucide-react';
import type { OutcomeTier, ProblemLookup, Prompt, Tier } from '../engine/types';
import { TIER_META, TIER_ORDER } from '../engine/types';
import { matchAnswer, type MatchResult } from '../engine/matcher';
import { recordRoundBest } from '../engine/storage';
import { submitBugReport, trackEvent } from '../engine/telemetry';
import MathText from './MathText';
import { COPY, MAX_UNITS, UNIT_LABEL, formatGain, toMohs } from '../theme/world';
import { ASCENT, ascentWait } from '../engine/climb';
import { playDivePlunge, playFakesolve, playReject } from '../engine/sfx';

export interface RoundResult {
  prompt: Prompt;
  tier: OutcomeTier;
  answer?: string;
  detail?: string;
  matchKind?: 'exact' | 'typo';
}

interface Props {
  dive: Prompt[];
  lookup: ProblemLookup | null;
  timed: boolean;
  onFinish: (rounds: RoundResult[], score: number) => void;
  onQuit: () => void;
  onProgress?: (units: number) => void;
  onPlunge?: (points: number) => void;
  onRoundInfo?: (current: number, total: number) => void;
  label?: string;
  /** true while the climb picture is travelling; the result card waits for it */
  climbMoving?: boolean;
  /** height the picture currently shows, in progress units; drives the counter during the ascent */
  shownUnits?: number;
}

const ROUND_SECONDS = 25;
const MAX_MISSES = 3;

function tierSamples(prompt: Prompt): { tier: Tier; samples: string[]; count: number }[] {
  return TIER_ORDER.map(tier => {
    const xs = prompt.answers.filter(a => a.tier === tier);
    const samples = xs.slice(0, 3).map(a => a.canonical);
    return { tier, samples, count: xs.length };
  }).filter(x => x.count > 0);
}

export default function DivePlay({ dive, lookup, timed, onFinish, onQuit, onProgress, onPlunge, onRoundInfo, climbMoving = false, shownUnits }: Props) {
  const [roundIdx, setRoundIdx] = useState(0);
  const [phase, setPhase] = useState<'guessing' | 'ascending' | 'reveal'>('guessing');
  const [input, setInput] = useState('');
  const [hint, setHint] = useState<{ text: string; close: boolean } | null>(null);
  const [misses, setMisses] = useState(0);
  const [shaking, setShaking] = useState(false);
  const [timeLeft, setTimeLeft] = useState(ROUND_SECONDS);
  const [rounds, setRounds] = useState<RoundResult[]>([]);
  const [current, setCurrent] = useState<RoundResult | null>(null);
  const [sandbox, setSandbox] = useState('');
  const [sandboxResult, setSandboxResult] = useState<string | null>(null);
  const [sandboxRejected, setSandboxRejected] = useState<string | null>(null);
  const [sandboxOpen, setSandboxOpen] = useState(false);
  const [rejectedInput, setRejectedInput] = useState<string | null>(null);
  const [pendingTypo, setPendingTypo] = useState<{ input: string; entry: Extract<MatchResult, { status: 'accepted' }>['entry'] } | null>(null);
  const [reportState, setReportState] = useState<{ text: string; status: 'idle' | 'sending' | 'sent' | 'err'; bugId?: string } | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const sandboxRef = useRef<HTMLInputElement>(null);
  const escTimes = useRef<number[]>([]);
  const ascentStart = useRef(0);
  const reducedMotion = useMemo(() => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false, []);

  const prompt = dive[roundIdx];
  const score = rounds.reduce((acc, r) => acc + TIER_META[r.tier].points, 0);
  const maxScore = dive.length * 100;

  const finishRound = useCallback((result: RoundResult) => {
    setCurrent(result);
    ascentStart.current = performance.now();
    setPhase('ascending');
    if (result.tier !== 'no_echo') recordRoundBest(result.prompt.id, result.tier as Tier);
    const pts = TIER_META[result.tier].points;
    if (result.tier === 'no_echo') playFakesolve();
    else playDivePlunge(pts);
    onPlunge?.(pts);
  }, [onPlunge]);

  const advance = useCallback((updated: RoundResult[]) => {
    if (roundIdx + 1 >= dive.length) {
      const sc = updated.reduce((acc, r) => acc + TIER_META[r.tier].points, 0);
      onFinish(updated, sc);
    } else {
      setRoundIdx(roundIdx + 1);
      setPhase('guessing');
      setInput('');
      setHint(null);
      setMisses(0);
      setCurrent(null);
      setSandbox('');
      setSandboxResult(null);
      setSandboxRejected(null);
      setSandboxOpen(false);
      setRejectedInput(null);
      setPendingTypo(null);
      setReportState(null);
      setTimeLeft(ROUND_SECONDS);
    }
  }, [roundIdx, dive.length, onFinish]);

  const next = useCallback(() => {
    if (!current) return;
    const updated = [...rounds, current];
    setRounds(updated);
    advance(updated);
  }, [current, rounds, advance]);

  useEffect(() => {
    if (!timed || phase !== 'guessing') return;
    const t0 = Date.now();
    const iv = setInterval(() => {
      const elapsed = (Date.now() - t0) / 1000;
      const left = Math.max(0, ROUND_SECONDS - elapsed);
      setTimeLeft(left);
      if (left <= 0) {
        clearInterval(iv);
        trackEvent('prompt_answer', {
          promptId: prompt.id,
          promptTitle: prompt.title,
          input: '',
          status: 'timeout',
        });
        finishRound({ prompt, tier: 'no_echo' });
      }
    }, 100);
    return () => clearInterval(iv);
  }, [timed, phase, roundIdx, finishRound, prompt]);

  useEffect(() => {
    if (phase === 'guessing') inputRef.current?.focus();
  }, [phase, roundIdx]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Enter' && !e.repeat && phase === 'ascending' && performance.now() - ascentStart.current > ASCENT.skipAfterMs) {
        e.preventDefault();
        setPhase('reveal');
      } else if (e.key === 'Enter' && !e.repeat && phase === 'reveal' && document.activeElement !== sandboxRef.current) {
        e.preventDefault();
        next();
      }
      if (e.key === 'Escape') {
        const now = Date.now();
        escTimes.current = [...escTimes.current.filter(t => now - t < 900), now];
        if (escTimes.current.length >= 2) {
          if (phase === 'guessing') finishRound({ prompt, tier: 'no_echo' });
          escTimes.current = [];
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [phase, next, finishRound, prompt]);

  const quickReportValid = async (candidate: string) => {
    const clean = candidate.trim();
    if (!clean) return;
    setReportState({ text: clean, status: 'sending' });
    const res = await submitBugReport({
      category: 'Missing Answer / Alias',
      message: `Player submitted "${clean}" as a valid answer for "${prompt.title}" (${prompt.id}).`,
      context: {
        view: phase,
        promptId: prompt.id,
        promptTitle: prompt.title,
        lastInput: clean,
        mode: timed ? 'timed' : 'untimed',
      },
    });
    if (res.blocked || res.error) {
      setReportState({ text: clean, status: 'err' });
    } else {
      setReportState({ text: clean, status: 'sent', bugId: res.bugId });
    }
  };

  const acceptPendingTypo = () => {
    if (!pendingTypo || phase !== 'guessing') return;
    const { input: typed, entry } = pendingTypo;
    setPendingTypo(null);
    trackEvent('prompt_answer', {
      promptId: prompt.id,
      promptTitle: prompt.title,
      input: typed,
      status: 'accepted',
      tier: entry.tier,
      canonical: entry.canonical,
    });
    finishRound({ prompt, tier: entry.tier, answer: entry.canonical, detail: entry.detail, matchKind: 'typo' });
  };

  const dismissPendingTypo = () => {
    if (!pendingTypo) return;
    const typed = pendingTypo.input;
    setPendingTypo(null);
    if (typed) {
      setRejectedInput(typed);
      setReportState(null);
    }
    inputRef.current?.focus();
  };

  const submit = () => {
    if (phase !== 'guessing') return;
    const trimmed = input.trim();
    if (pendingTypo && pendingTypo.input === trimmed) {
      acceptPendingTypo();
      return;
    }
    setPendingTypo(null);
    const res: MatchResult = matchAnswer(prompt, input, lookup ?? undefined);
    if (res.status === 'accepted') {
      if (res.matchKind === 'typo') {
        setPendingTypo({ input: trimmed, entry: res.entry });
        setHint(null);
        setRejectedInput(null);
        return;
      }
      trackEvent('prompt_answer', {
        promptId: prompt.id,
        promptTitle: prompt.title,
        input: trimmed,
        status: 'accepted',
        tier: res.entry.tier,
        canonical: res.entry.canonical,
      });
      finishRound({ prompt, tier: res.entry.tier, answer: res.entry.canonical, detail: res.entry.detail, matchKind: res.matchKind });
    } else if (res.status === 'rejected' && res.miss) {
      trackEvent('prompt_answer', {
        promptId: prompt.id,
        promptTitle: prompt.title,
        input: trimmed,
        status: 'rejected',
      });
      if (trimmed) {
        setRejectedInput(trimmed);
        setReportState(null);
      }
      const nextMisses = misses + 1;
      if (nextMisses >= MAX_MISSES) {
        finishRound({ prompt, tier: 'no_echo' });
      } else {
        setMisses(nextMisses);
        const left = MAX_MISSES - nextMisses;
        setHint({ text: `${res.hint} (${left} ${left === 1 ? 'try' : 'tries'} left)`, close: false });
        playReject();
        setShaking(true);
        setTimeout(() => setShaking(false), 450);
      }
    } else {
      if (trimmed) {
        trackEvent('prompt_answer', {
          promptId: prompt.id,
          promptTitle: prompt.title,
          input: trimmed,
          status: res.status,
        });
        if (res.status === 'rejected') {
          setRejectedInput(trimmed);
          setReportState(null);
        }
      }
      setHint({ text: res.hint, close: res.status === 'close' });
      if (res.status === 'rejected') playReject();
      setShaking(true);
      setTimeout(() => setShaking(false), 450);
    }
  };

  const pass = () => {
    if (phase !== 'guessing') return;
    trackEvent('prompt_answer', {
      promptId: prompt.id,
      promptTitle: prompt.title,
      input: input.trim(),
      status: 'pass',
    });
    finishRound({ prompt, tier: 'no_echo' });
  };

  const sandboxCheck = () => {
    const trimmed = sandbox.trim();
    if (!trimmed) return;
    const res = matchAnswer(prompt, sandbox, lookup ?? undefined);
    if (res.status === 'accepted') {
      const meta = TIER_META[res.entry.tier];
      setSandboxResult(`Accepted: ${res.entry.canonical} — ${meta.label} (+${meta.points})${res.matchKind === 'typo' ? ' (typo match)' : ''}`);
      setSandboxRejected(null);
    } else if (res.status === 'close') {
      setSandboxResult(`Close — ${res.hint}`);
      setSandboxRejected(trimmed);
    } else {
      setSandboxResult(`Rejected — ${res.hint}`);
      setSandboxRejected(trimmed);
    }
  };

  const timerPct = (timeLeft / ROUND_SECONDS) * 100;
  const timerClass = timeLeft < 4 ? 'crit' : timeLeft < 8 ? 'warn' : '';
  const liveScore = score + (current ? TIER_META[current.tier].points : 0);
  const liveUnits = maxScore > 0 ? Math.round((liveScore / maxScore) * MAX_UNITS) : 0;
  const meta = current ? TIER_META[current.tier] : null;

  const shown = shownUnits ?? liveUnits;
  const arrived = !climbMoving && Math.abs(shown - liveUnits) < 0.5;

  useEffect(() => { onProgress?.(liveUnits); }, [liveUnits, onProgress]);
  useEffect(() => {
    if (phase !== 'ascending' || !current) return;
    const wait = ascentWait(performance.now() - ascentStart.current, arrived, TIER_META[current.tier].points > 0, reducedMotion);
    const t = window.setTimeout(() => setPhase('reveal'), wait);
    return () => window.clearTimeout(t);
  }, [phase, arrived, current, reducedMotion]);
  useEffect(() => { onRoundInfo?.(roundIdx, dive.length); }, [roundIdx, dive.length, onRoundInfo]);

  return (
    <div className="page-center"><div className="play-stage">
      {phase !== 'ascending' && <button className="quit-btn" onClick={onQuit}><X size={13} strokeWidth={1.75} /> Quit</button>}
      {phase === 'guessing' && (
        <div className="card prompt-card">
          {timed && (
            <div className="edge-timer">
              <div className={'edge-timer-fill ' + timerClass} style={{ width: timerPct + '%' }} />
            </div>
          )}
          <div className="prompt-meta-row">
            <span className="pack-label">{prompt.pack.replace(/_/g, ' ')}</span>
            {timed ? (
              <span className={'timer-readout ' + timerClass}><Timer size={14} strokeWidth={1.75} />{timeLeft.toFixed(1)}s</span>
            ) : (
              <span className="untimed-pill">Untimed</span>
            )}
          </div>
          <h2 className="prompt-title"><MathText text={prompt.title} /></h2>
          <p className="scope-note"><MathText text={prompt.scopeNote} /></p>
          <div className="answer-bar">
            <input
              ref={inputRef}
              className={'answer-input' + (shaking ? ' shake' : '')}
              value={input}
              onChange={e => {
                setInput(e.target.value);
                if (pendingTypo) setPendingTypo(null);
              }}
              onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); submit(); } }}
              placeholder={prompt.placeholder}
              autoCapitalize="off"
              autoCorrect="off"
              spellCheck={false}
            />
            <button className="btn btn-ink submit-btn" onClick={submit}>Submit</button>
          </div>
          <div className="answer-subrow">
            <span className={'hint-text ' + (hint ? (hint.close ? 'hint-close' : 'hint-rejected') : '')}>{hint?.text ?? ''}</span>
            <button className="pass-btn" onClick={pass}>Pass <span className="keycap">Esc ×2</span></button>
          </div>
          {pendingTypo && (
            <div className="typo-confirm-bar">
              <span className="typo-confirm-text">
                Did you mean <strong><MathText text={pendingTypo.entry.canonical} /></strong>?
              </span>
              <div className="typo-confirm-actions">
                <button type="button" className="typo-confirm-yes" onClick={acceptPendingTypo}>
                  <Check size={13} strokeWidth={2} /> Yes <span className="keycap">Enter</span>
                </button>
                <button type="button" className="typo-confirm-no" onClick={dismissPendingTypo}>
                  No, keep typing
                </button>
              </div>
            </div>
          )}
          {rejectedInput && (
            <div className="inline-report-bar">
              {reportState?.status === 'sent' && reportState.text === rejectedInput ? (
                <span className="inline-report-done"><Check size={13} strokeWidth={2} /> Submitted &ldquo;{rejectedInput}&rdquo; for review ({reportState.bugId})</span>
              ) : (
                <button
                  type="button"
                  className="inline-report-btn"
                  disabled={reportState?.status === 'sending'}
                  onClick={() => void quickReportValid(rejectedInput)}
                >
                  <Flag size={12} strokeWidth={1.75} />
                  {reportState?.status === 'sending' ? 'Submitting…' : `Think "${rejectedInput}" is valid? Report for review`}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {phase === 'ascending' && current && meta && (
        <button className="ascent" onClick={() => setPhase('reveal')} aria-label="Skip to the result">
          <span className="ascent-stamp" style={{
            color: `var(--tier-${current.tier}-fg)`, borderColor: `var(--tier-${current.tier}-bd)`,
            background: `linear-gradient(var(--tier-${current.tier}-bg), var(--tier-${current.tier}-bg)), var(--panel)`,
          }}>
            <span className="ascent-label">{meta.label}</span>
            <span className="ascent-pts">+{meta.points}</span>
          </span>
          {current.answer && <span className="ascent-answer"><MathText text={current.answer} /></span>}
          <span className="ascent-height">
            <span className="ascent-number">{toMohs(shown).toFixed(1)}</span>
            <span className="ascent-unit">{UNIT_LABEL}</span>
          </span>
          <span className="ascent-gain">{formatGain(meta.points, maxScore) || 'No height gained'}</span>
        </button>
      )}

      {phase === 'reveal' && current && meta && (
        <div className="card reveal-card">
          <div className="stamp-banner" data-tier={current.tier}>
            <div className="stamp-top">
              <span className="stamp-label">{meta.label}</span>
              <span className="stamp-pts">+{meta.points}{formatGain(meta.points, maxScore) ? ' · ' + formatGain(meta.points, maxScore) : ''}</span>
            </div>
            <div className="stamp-answer">
              {current.answer ? <MathText text={current.answer} /> : 'No answer — the echo faded.'}
              {current.matchKind === 'typo' && <span className="typo-chip">typo matched</span>}
            </div>
            <div className="stamp-tagline">{meta.tagline}</div>
          </div>

          <RevealDetails prompt={prompt} answerCanon={current.answer} fallbackDetail={current.detail} tier={current.tier} />

          <div className="ladder">
            {tierSamples(prompt).map(row => {
              const m = TIER_META[row.tier];
              const mine = current.answer && row.tier === current.tier;
              const note = prompt.tierNotes?.[row.tier];
              return (
                <div key={row.tier} className={'ladder-row' + (mine ? ' mine' : '')}>
                  <span className="ladder-tier" data-tier={row.tier}>{m.label} +{m.points}</span>
                  <span className="ladder-examples">{note ? `${note} (e.g. ${row.samples.join(', ')})` : row.samples.join(' · ')}</span>
                  {mine && <span className="your-pick">YOUR PICK</span>}
                  <span className="ladder-count">{prompt.matchMode === 'number' ? '∞' : row.count}</span>
                </div>
              );
            })}
          </div>

          {sandboxOpen ? (
            <div className="sandbox-body">
              <button className="sandbox-toggle" onClick={() => setSandboxOpen(false)}>
                <Search size={13} strokeWidth={1.75} /> Test another answer <ChevronUp size={13} strokeWidth={1.75} />
              </button>
              <div className="sandbox-row">
                <input
                  ref={sandboxRef}
                  className="sandbox-input"
                  value={sandbox}
                  onChange={e => setSandbox(e.target.value)}
                  onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); sandboxCheck(); } }}
                  placeholder={prompt.placeholder}
                  autoCapitalize="off"
                  autoCorrect="off"
                  spellCheck={false}
                />
                <button className="btn btn-ghost btn-sm" onClick={sandboxCheck}>Test</button>
              </div>
              {sandboxResult && <div className="sandbox-verdict">{sandboxResult}</div>}
              {sandboxRejected && (
                <div className="inline-report-bar">
                  {reportState?.status === 'sent' && reportState.text === sandboxRejected ? (
                    <span className="inline-report-done"><Check size={13} strokeWidth={2} /> Submitted &ldquo;{sandboxRejected}&rdquo; for review ({reportState.bugId})</span>
                  ) : (
                    <button
                      type="button"
                      className="inline-report-btn"
                      disabled={reportState?.status === 'sending'}
                      onClick={() => void quickReportValid(sandboxRejected)}
                    >
                      <Flag size={12} strokeWidth={1.75} />
                      {reportState?.status === 'sending' ? 'Submitting…' : `Should "${sandboxRejected}" be accepted? Report for review`}
                    </button>
                  )}
                </div>
              )}
            </div>
          ) : (
            <button className="sandbox-toggle" onClick={() => setSandboxOpen(true)}>
              <Search size={13} strokeWidth={1.75} /> Test another answer <ChevronDown size={13} strokeWidth={1.75} />
            </button>
          )}

          <div className="next-row">
            <button className="btn btn-ink" onClick={next}>
              {roundIdx + 1 >= dive.length ? COPY.finishButton : COPY.nextButton} <ArrowRight size={15} strokeWidth={1.75} /> <span className="keycap">↵</span>
            </button>
          </div>
        </div>
      )}
    </div></div>
  );
}

function RevealDetails({ prompt, answerCanon, fallbackDetail, tier }: { prompt: Prompt; answerCanon?: string; fallbackDetail?: string; tier: OutcomeTier }) {
  const entry = useMemo(() => {
    if (!answerCanon) return null;
    return prompt.answers.find(a => a.canonical === answerCanon) ?? null;
  }, [prompt, answerCanon]);

  const detail = entry?.detail ?? fallbackDetail;
  const statement = entry?.statement;
  const aops = entry?.aopsQuery;

  if (!detail && !statement && !aops) return null;
  return (
    <div className="tex-box" style={{ borderLeftColor: `var(--tier-${tier}-fg)` }}>
      {detail && <div className="tex-detail"><MathText text={detail} /></div>}
      {statement && (
        <div className="tex-statement">
          <MathText text={statement} highlightTerm={prompt.highlightTerm} />
        </div>
      )}
      <div className="tex-meta-row">
        {aops ? (
          <a className="aops-link" target="_blank" rel="noreferrer"
             href={`https://artofproblemsolving.com/wiki/index.php?search=${encodeURIComponent(aops)}`}>
            Search AoPS Wiki <ExternalLink size={12} strokeWidth={1.75} />
          </a>
        ) : <span />}
        <span className="source-label">{prompt.sourceLabel}</span>
      </div>
    </div>
  );
}
