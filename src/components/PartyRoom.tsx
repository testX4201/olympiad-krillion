import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight, Bot, Check, Copy, Crown, Link2, LogOut, Play,
  RotateCcw, Sparkles, Timer, Trophy, Users, Zap,
} from 'lucide-react';
import type { ProblemLookup, Prompt } from '../engine/types';
import { TIER_META } from '../engine/types';
import { MAX_UNITS } from '../theme/world';
import { playClose, playDivePlunge, playFakesolve } from '../engine/sfx';
import MathText from './MathText';
import {
  BOT_ROSTER,
  buildDiscordPartySummary,
  computePartyAwards,
  DEFAULT_PARTY_SETTINGS,
  generateRoomCode,
  normalizeRoomCode,
  PARTY_BADGES,
  PARTY_COLORS,
  PARTY_PACKS,
  PARTY_REACTIONS,
  pickBotAnswer,
  pickPartyPrompts,
  resolvePartyRound,
  type ClashMode,
  type PartyPlayer,
  type PartyReaction,
  type PartySettings,
  type PartyState,
  type RawSubmit,
} from '../engine/party';
import { PartyClientNet, PartyHostNet, type ClientToHostMsg } from '../engine/partyNet';

interface Props {
  prompts: Prompt[];
  lookup: ProblemLookup | null;
  initialRoomCode?: string | null;
  onExit: () => void;
  onProgress: (units: number) => void;
  onRoundInfo: (current: number, total: number) => void;
}

const NAME_STORAGE_KEY = 'oly-krillion-party-name';

function makePlayerId(): string {
  return 'p-' + Math.random().toString(36).slice(2, 10);
}

export default function PartyRoom({
  prompts, lookup, initialRoomCode, onExit, onProgress, onRoundInfo,
}: Props) {
  const promptById = useMemo(() => new Map(prompts.map(p => [p.id, p])), [prompts]);

  const [myId] = useState<string>(() => makePlayerId());
  const [name, setName] = useState<string>(() => {
    try { return localStorage.getItem(NAME_STORAGE_KEY) || ''; } catch { return ''; }
  });
  const [color, setColor] = useState<string>(() => PARTY_COLORS[Math.floor(Math.random() * PARTY_COLORS.length)]);
  const [badge, setBadge] = useState<string>('MOP');
  const [joinCode, setJoinCode] = useState<string>(() => normalizeRoomCode(initialRoomCode || ''));

  const [role, setRole] = useState<'none' | 'host' | 'client'>('none');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [state, setState] = useState<PartyState | null>(null);
  const [reactions, setReactions] = useState<PartyReaction[]>([]);

  const [answerInput, setAnswerInput] = useState('');
  const [localLocked, setLocalLocked] = useState(false);
  const [displayMs, setDisplayMs] = useState(0);
  const [copiedCode, setCopiedCode] = useState(false);
  const [copiedRawCode, setCopiedRawCode] = useState(false);
  const [copiedSummary, setCopiedSummary] = useState(false);

  const hostNetRef = useRef<PartyHostNet | null>(null);
  const clientNetRef = useRef<PartyClientNet | null>(null);
  const peerToPlayerRef = useRef<Map<string, string>>(new Map());
  const stateRef = useRef<PartyState | null>(null);
  const roundSubmitsRef = useRef<Map<string, RawSubmit>>(new Map());
  const roundStartRef = useRef<number>(0);
  const botTimersRef = useRef<number[]>([]);
  const roundTimerRef = useRef<number | null>(null);
  const lastTickSecRef = useRef<number>(-1);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  // Persist nickname
  useEffect(() => {
    if (name.trim()) {
      try { localStorage.setItem(NAME_STORAGE_KEY, name.trim()); } catch { /* ignore */ }
    }
  }, [name]);

  const clearHostTimers = useCallback(() => {
    if (roundTimerRef.current !== null) {
      window.clearTimeout(roundTimerRef.current);
      roundTimerRef.current = null;
    }
    for (const t of botTimersRef.current) window.clearTimeout(t);
    botTimersRef.current = [];
  }, []);

  const cleanupNet = useCallback(() => {
    clearHostTimers();
    hostNetRef.current?.destroy();
    hostNetRef.current = null;
    clientNetRef.current?.destroy();
    clientNetRef.current = null;
    peerToPlayerRef.current.clear();
  }, [clearHostTimers]);

  useEffect(() => () => cleanupNet(), [cleanupNet]);

  const pushReactionLocal = useCallback((r: PartyReaction) => {
    setReactions(prev => [...prev.slice(-10), r]);
    window.setTimeout(() => {
      setReactions(prev => prev.filter(x => x.id !== r.id));
    }, 3200);
  }, []);

  const broadcastState = useCallback((next: PartyState) => {
    const now = Date.now();
    const withRemaining: PartyState = {
      ...next,
      remainingMs: next.phase === 'playing' && next.roundEndsAt ? Math.max(0, next.roundEndsAt - now) : null,
    };
    stateRef.current = withRemaining;
    setState(withRemaining);
    hostNetRef.current?.broadcast({ type: 'state', state: withRemaining });
  }, []);

  // Host: finish current round and transition to reveal
  const hostFinishRound = useCallback(() => {
    clearHostTimers();
    const cur = stateRef.current;
    if (!cur || cur.phase !== 'playing') return;
    const pid = cur.promptIds[cur.roundIdx];
    const prompt = promptById.get(pid);
    if (!prompt) return;

    const { record, updatedPlayers } = resolvePartyRound(
      cur.players,
      roundSubmitsRef.current,
      prompt,
      lookup,
      cur.roundIdx,
      cur.settings.clashMode,
    );
    const nextHistory = [...cur.history, record];
    const nextState: PartyState = {
      ...cur,
      phase: 'reveal',
      players: updatedPlayers,
      roundEndsAt: null,
      remainingMs: null,
      history: nextHistory,
      latestRound: record,
    };
    broadcastState(nextState);
  }, [broadcastState, clearHostTimers, lookup, promptById]);

  // Host: start a given round index
  const hostStartRound = useCallback((baseState: PartyState, idx: number) => {
    clearHostTimers();
    roundSubmitsRef.current.clear();
    const pid = baseState.promptIds[idx];
    const prompt = promptById.get(pid);
    if (!prompt) return;

    const now = Date.now();
    const durationMs = baseState.settings.seconds * 1000;
    roundStartRef.current = now;

    const nextPlayers = baseState.players.map(p => ({ ...p, locked: false, joinedMidGame: false }));
    const nextState: PartyState = {
      ...baseState,
      phase: 'playing',
      roundIdx: idx,
      players: nextPlayers,
      roundEndsAt: now + durationMs,
      remainingMs: durationMs,
      latestRound: null,
    };
    broadcastState(nextState);

    // Schedule bot submissions
    const bots = nextPlayers.filter(p => p.isBot);
    for (const bot of bots) {
      const roster = BOT_ROSTER.find(b => b.name === bot.name);
      const skill = roster?.skill ?? 'strong';
      const delayMs = Math.min(durationMs - 2500, 2800 + Math.floor(Math.random() * Math.max(4000, durationMs - 6500)));
      const tid = window.setTimeout(() => {
        const cur = stateRef.current;
        if (!cur || cur.phase !== 'playing' || cur.roundIdx !== idx) return;
        const ans = pickBotAnswer(prompt, skill);
        roundSubmitsRef.current.set(bot.id, { playerId: bot.id, rawInput: ans, elapsedMs: delayMs });
        const upd = cur.players.map(p => p.id === bot.id ? { ...p, locked: true } : p);
        const allLocked = upd.filter(p => p.connected && !p.joinedMidGame).every(p => p.locked);
        broadcastState({ ...cur, players: upd });
        if (allLocked) {
          window.setTimeout(() => hostFinishRound(), 550);
        }
      }, delayMs);
      botTimersRef.current.push(tid);
    }

    roundTimerRef.current = window.setTimeout(() => {
      hostFinishRound();
    }, durationMs + 150);
  }, [broadcastState, clearHostTimers, hostFinishRound, promptById]);

  const handleHostIncoming = useCallback((peerId: string, msg: ClientToHostMsg) => {
    const cur = stateRef.current;
    if (!cur) return;

    if (msg.type === 'join') {
      peerToPlayerRef.current.set(peerId, msg.playerId);
      const exists = cur.players.find(p => p.id === msg.playerId);
      let nextPlayers: PartyPlayer[];
      if (exists) {
        nextPlayers = cur.players.map(p => p.id === msg.playerId ? { ...p, connected: true, name: msg.name, color: msg.color, badge: msg.badge } : p);
      } else {
        const newP: PartyPlayer = {
          id: msg.playerId,
          name: msg.name.slice(0, 18) || 'Player',
          color: msg.color,
          badge: msg.badge,
          isHost: false,
          score: 0,
          connected: true,
          locked: false,
          joinedMidGame: cur.phase === 'playing',
        };
        nextPlayers = [...cur.players, newP];
      }
      broadcastState({ ...cur, players: nextPlayers });
    } else if (msg.type === 'submit' && cur.phase === 'playing') {
      if (roundSubmitsRef.current.has(msg.playerId)) return;
      roundSubmitsRef.current.set(msg.playerId, {
        playerId: msg.playerId,
        rawInput: msg.rawInput,
        elapsedMs: msg.elapsedMs,
      });
      const nextPlayers = cur.players.map(p => p.id === msg.playerId ? { ...p, locked: true } : p);
      broadcastState({ ...cur, players: nextPlayers });
      const active = nextPlayers.filter(p => p.connected && !p.joinedMidGame);
      if (active.length > 0 && active.every(p => p.locked)) {
        window.setTimeout(() => hostFinishRound(), 550);
      }
    } else if (msg.type === 'react') {
      const sender = cur.players.find(p => p.id === msg.playerId);
      if (!sender) return;
      const reaction: PartyReaction = {
        id: 'rx-' + Math.random().toString(36).slice(2, 9),
        playerId: sender.id,
        playerName: sender.name,
        label: msg.label,
        color: sender.color,
        ts: Date.now(),
      };
      pushReactionLocal(reaction);
      hostNetRef.current?.broadcast({ type: 'reaction', reaction });
    } else if (msg.type === 'leave') {
      const nextPlayers = cur.players.filter(p => p.id !== msg.playerId);
      broadcastState({ ...cur, players: nextPlayers });
    }
  }, [broadcastState, hostFinishRound, pushReactionLocal]);

  // Start hosting a new room
  const startHosting = () => {
    const cleanName = name.trim() || 'Host';
    setName(cleanName);
    setErrorMsg(null);
    setStatusMsg('Opening live WebRTC party room…');
    cleanupNet();

    const code = generateRoomCode(4);
    const hostPlayer: PartyPlayer = {
      id: myId,
      name: cleanName.slice(0, 18),
      color,
      badge,
      isHost: true,
      score: 0,
      connected: true,
      locked: false,
    };
    const initial: PartyState = {
      roomCode: code,
      phase: 'lobby',
      settings: { ...DEFAULT_PARTY_SETTINGS },
      players: [hostPlayer],
      roundIdx: 0,
      totalRounds: DEFAULT_PARTY_SETTINGS.rounds,
      promptIds: [],
      roundEndsAt: null,
      remainingMs: null,
      history: [],
      latestRound: null,
    };

    setRole('host');
    stateRef.current = initial;
    setState(initial);

    hostNetRef.current = new PartyHostNet(code, {
      onReady: (readyCode) => {
        setStatusMsg(null);
        // Update URL with ?party=CODE cleanly without reload
        const u = new URL(window.location.href);
        u.searchParams.set('party', readyCode);
        window.history.replaceState({}, '', u.toString());
      },
      onError: (msg) => {
        setErrorMsg(msg);
        setStatusMsg(null);
      },
      onClientMessage: (conn, msg) => handleHostIncoming(conn.peer, msg),
      onClientDisconnect: (peerId) => {
        const pid = peerToPlayerRef.current.get(peerId);
        const cur = stateRef.current;
        if (!pid || !cur) return;
        const nextPlayers = cur.players.map(p => p.id === pid ? { ...p, connected: false } : p);
        broadcastState({ ...cur, players: nextPlayers });
      },
    });
  };

  // Join an existing room
  const startJoining = () => {
    const code = normalizeRoomCode(joinCode);
    if (code.length < 4) {
      setErrorMsg('Enter a 4-letter room code first.');
      return;
    }
    const cleanName = name.trim() || `Player${Math.floor(10 + Math.random() * 89)}`;
    setName(cleanName);
    setErrorMsg(null);
    setStatusMsg(`Connecting to room ${code}…`);
    cleanupNet();
    setRole('client');

    clientNetRef.current = new PartyClientNet(
      code,
      { playerId: myId, name: cleanName.slice(0, 18), color, badge },
      {
        onConnected: () => setStatusMsg(null),
        onState: (next) => {
          setState(next);
          if (next.phase === 'playing' && next.remainingMs !== null) {
            setDisplayMs(next.remainingMs);
          }
        },
        onReaction: (rx) => pushReactionLocal(rx),
        onError: (msg) => {
          setErrorMsg(msg);
          setStatusMsg(null);
          setRole('none');
          setState(null);
        },
        onDisconnect: () => {
          setErrorMsg('Disconnected from host (room closed).');
          setRole('none');
          setState(null);
        },
      },
    );
  };

  // Sync local countdown bar & SFX + reset input on round change
  useEffect(() => {
    if (!state) return;
    if (state.phase === 'playing') {
      setAnswerInput('');
      setLocalLocked(false);
      lastTickSecRef.current = -1;
      onRoundInfo(state.roundIdx, state.totalRounds);
      window.setTimeout(() => inputRef.current?.focus(), 60);
    } else if (state.phase === 'reveal' && state.latestRound) {
      const mine = state.latestRound.results.find(r => r.playerId === myId);
      if (mine) {
        if (mine.points > 0) playDivePlunge(mine.points);
        else playFakesolve();
      }
      const leaderScore = Math.max(...state.players.map(p => p.score), 0);
      const maxScore = Math.max(1, state.totalRounds * 100);
      onProgress(Math.round((leaderScore / maxScore) * MAX_UNITS));
    } else if (state.phase === 'podium') {
      const leaderScore = Math.max(...state.players.map(p => p.score), 0);
      const maxScore = Math.max(1, state.totalRounds * 100);
      onProgress(Math.round((leaderScore / maxScore) * MAX_UNITS));
    }
  }, [state?.phase, state?.roundIdx]);

  // Smooth countdown timer while playing
  useEffect(() => {
    if (!state || state.phase !== 'playing') return;
    const baseRemaining = state.remainingMs ?? state.settings.seconds * 1000;
    const startedAt = Date.now();
    setDisplayMs(baseRemaining);

    const iv = window.setInterval(() => {
      const rem = Math.max(0, baseRemaining - (Date.now() - startedAt));
      setDisplayMs(rem);
      const sec = Math.ceil(rem / 1000);
      if (sec <= 5 && sec > 0 && sec !== lastTickSecRef.current) {
        lastTickSecRef.current = sec;
        playClose();
      }
    }, 100);
    return () => window.clearInterval(iv);
  }, [state?.phase, state?.roundIdx, state?.remainingMs]);

  const submitMyAnswer = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!state || state.phase !== 'playing' || localLocked) return;
    const me = state.players.find(p => p.id === myId);
    if (me?.joinedMidGame) return;

    const elapsedMs = Math.max(200, state.settings.seconds * 1000 - displayMs);
    setLocalLocked(true);

    if (role === 'host') {
      handleHostIncoming('host', { type: 'submit', playerId: myId, rawInput: answerInput, elapsedMs });
    } else {
      clientNetRef.current?.send({ type: 'submit', playerId: myId, rawInput: answerInput, elapsedMs });
    }
  };

  const sendReaction = (label: string) => {
    if (!state) return;
    if (role === 'host') {
      handleHostIncoming('host', { type: 'react', playerId: myId, label });
    } else {
      clientNetRef.current?.send({ type: 'react', playerId: myId, label });
    }
  };

  // Host lobby controls
  const updateSettings = (patch: Partial<PartySettings>) => {
    if (role !== 'host' || !state) return;
    const nextSettings = { ...state.settings, ...patch };
    broadcastState({ ...state, settings: nextSettings, totalRounds: nextSettings.rounds });
  };

  const addBot = () => {
    if (role !== 'host' || !state) return;
    const existingNames = new Set(state.players.map(p => p.name));
    const nextBot = BOT_ROSTER.find(b => !existingNames.has(b.name));
    if (!nextBot) return;
    const botPlayer: PartyPlayer = {
      id: 'bot-' + nextBot.name.toLowerCase(),
      name: nextBot.name,
      color: nextBot.color,
      badge: nextBot.badge,
      isHost: false,
      isBot: true,
      score: 0,
      connected: true,
      locked: false,
    };
    broadcastState({ ...state, players: [...state.players, botPlayer] });
  };

  const removeBots = () => {
    if (role !== 'host' || !state) return;
    broadcastState({ ...state, players: state.players.filter(p => !p.isBot) });
  };

  const hostStartGame = () => {
    if (role !== 'host' || !state) return;
    const picked = pickPartyPrompts(prompts, state.settings.pack, state.settings.rounds);
    const freshPlayers = state.players.map(p => ({ ...p, score: 0, locked: false, joinedMidGame: false }));
    const next: PartyState = {
      ...state,
      players: freshPlayers,
      promptIds: picked.map(p => p.id),
      totalRounds: picked.length,
      roundIdx: 0,
      history: [],
      latestRound: null,
    };
    hostStartRound(next, 0);
  };

  const hostNextStep = () => {
    if (role !== 'host' || !state) return;
    if (state.roundIdx + 1 >= state.totalRounds) {
      broadcastState({ ...state, phase: 'podium', roundEndsAt: null, remainingMs: null });
    } else {
      hostStartRound(state, state.roundIdx + 1);
    }
  };

  const hostPlayAgain = () => {
    if (role !== 'host' || !state) return;
    clearHostTimers();
    const resetPlayers = state.players.map(p => ({ ...p, score: 0, locked: false, joinedMidGame: false }));
    broadcastState({
      ...state,
      phase: 'lobby',
      players: resetPlayers,
      roundIdx: 0,
      promptIds: [],
      history: [],
      latestRound: null,
      roundEndsAt: null,
      remainingMs: null,
    });
  };

  const copyRoomCode = () => {
    if (!state) return;
    navigator.clipboard?.writeText(state.roomCode).catch(() => {});
    setCopiedRawCode(true);
    window.setTimeout(() => setCopiedRawCode(false), 1800);
  };

  const copyInviteLink = () => {
    if (!state) return;
    const u = new URL(window.location.href);
    u.searchParams.set('party', state.roomCode);
    navigator.clipboard?.writeText(u.toString()).catch(() => {});
    setCopiedCode(true);
    window.setTimeout(() => setCopiedCode(false), 1800);
  };

  const copySummary = () => {
    if (!state) return;
    navigator.clipboard?.writeText(buildDiscordPartySummary(state)).catch(() => {});
    setCopiedSummary(true);
    window.setTimeout(() => setCopiedSummary(false), 1800);
  };

  const leaveParty = () => {
    if (role === 'client') {
      clientNetRef.current?.send({ type: 'leave', playerId: myId });
    }
    cleanupNet();
    const u = new URL(window.location.href);
    u.searchParams.delete('party');
    window.history.replaceState({}, '', u.toString());
    onExit();
  };

  // ---------------- RENDER: ENTRY (HOST / JOIN) ----------------
  if (role === 'none' || !state) {
    const previewName = name.trim() || 'Euler';
    return (
      <div className="page party-page">
        <div className="card party-card">
          <div className="party-header-row party-entry-top">
            <div className="hero-eyebrow"><Zap size={12} strokeWidth={2} /> REAL-TIME MULTIPLAYER · PUFFER PARTY MODE</div>
            <button className="btn btn-ghost btn-sm party-back-btn" onClick={leaveParty}><LogOut size={14} /> Back</button>
          </div>
          <div className="party-entry-intro">
            <h2 className="party-title">Olympiad Party</h2>
            <p className="party-sub">
              Race friends live on the same prompts. Duplicate answers <strong>clash</strong>—go for Slick, Shortlist, and Special Prize picks to climb Mount Olympus first.
            </p>
          </div>

          <div className="party-profile-box">
            <div className="party-profile-head">
              <label className="party-label" htmlFor="party-name-input">Your Display Name</label>
              <div
                className="party-player-chip party-identity-preview"
                style={{ borderColor: `${color}66`, boxShadow: `0 0 14px ${color}28` }}
                aria-label="Live player badge preview"
              >
                <span className="party-avatar" style={{ background: color }}>{badge}</span>
                <span className="party-player-name">{previewName}</span>
              </div>
            </div>
            <input
              id="party-name-input"
              className="answer-input party-name-input"
              value={name}
              onChange={e => setName(e.target.value)}
              placeholder="e.g. Euler, Gauss, Emmy…"
              maxLength={18}
            />
            <div className="party-custom-row">
              <div className="party-custom-group">
                <span className="party-micro-label">Color</span>
                <div className="party-swatches">
                  {PARTY_COLORS.map(c => (
                    <button
                      key={c}
                      type="button"
                      className={'party-swatch' + (color === c ? ' active' : '')}
                      style={{ background: c }}
                      onClick={() => setColor(c)}
                      aria-label={`Color ${c}`}
                    />
                  ))}
                </div>
              </div>
              <div className="party-custom-group">
                <span className="party-micro-label">Badge</span>
                <div className="party-badges">
                  {PARTY_BADGES.map(b => (
                    <button
                      key={b}
                      type="button"
                      className={'party-badge-pick' + (badge === b ? ' active' : '')}
                      onClick={() => setBadge(b)}
                    >
                      {b}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {errorMsg && <div className="party-alert error">{errorMsg}</div>}
          {statusMsg && <div className="party-alert info">{statusMsg}</div>}

          <div className="party-entry-grid">
            <div className="party-entry-pane host-pane">
              <h3><Crown size={15} className="party-crown" /> Host a Room</h3>
              <p>Create a live room code &amp; shareable Discord invite link. You can also add bots to test solo.</p>
              <button className="btn btn-cyan" onClick={startHosting} disabled={Boolean(statusMsg)}>
                Host Party <ArrowRight size={15} />
              </button>
            </div>
            <div className="party-entry-pane join-pane">
              <h3><Users size={15} /> Join a Room</h3>
              <p>Paste a 4-letter room code from your host to jump right in.</p>
              <div className="party-join-row">
                <input
                  className="answer-input party-code-input"
                  value={joinCode}
                  onChange={e => setJoinCode(normalizeRoomCode(e.target.value))}
                  onKeyDown={e => { if (e.key === 'Enter') startJoining(); }}
                  placeholder="CODE"
                  maxLength={6}
                />
                <button
                  className={'btn party-join-btn ' + (joinCode.length >= 4 ? 'btn-cyan' : 'btn-outline')}
                  onClick={startJoining}
                  disabled={Boolean(statusMsg) || joinCode.length < 4}
                >
                  Join
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const currentPrompt: Prompt | undefined = state.promptIds[state.roundIdx] ? promptById.get(state.promptIds[state.roundIdx]) : undefined;
  const me = state.players.find(p => p.id === myId);
  const playerById = new Map(state.players.map(p => [p.id, p]));
  const rankedPlayers = [...state.players].sort((a, b) => b.score - a.score);
  const maxPossible = Math.max(1, state.totalRounds * 100);

  // ---------------- RENDER: LOBBY ----------------
  if (state.phase === 'lobby') {
    const botCount = state.players.filter(p => p.isBot).length;
    const connectedCount = state.players.filter(p => p.connected).length;
    const clashHint =
      state.settings.clashMode === 'half'
        ? 'Matching answers split points 50%'
        : state.settings.clashMode === 'zero'
          ? 'Matching answers score 0 pts'
          : 'No penalty for matching answers';

    return (
      <div className="page party-page">
        <div className="card party-card">
          <div className="party-header-row party-lobby-top">
            <div className="hero-eyebrow"><span className="party-live-dot" /> LIVE WEBRTC LOBBY</div>
            <button className="btn btn-ghost btn-sm party-back-btn" onClick={leaveParty}><LogOut size={14} /> Leave</button>
          </div>

          <div className="party-room-hero">
            <div className="party-room-hero-left">
              <span className="party-micro-label">Room Code</span>
              <div className="party-code-tiles" aria-label={`Room code ${state.roomCode}`}>
                {state.roomCode.split('').map((ch, i) => (
                  <span key={i} className="party-code-tile">{ch}</span>
                ))}
              </div>
            </div>
            <div className="party-room-hero-actions">
              <button className={'btn btn-ghost btn-sm' + (copiedRawCode ? ' party-copied-btn' : '')} onClick={copyRoomCode}>
                {copiedRawCode ? <><Check size={14} /> Copied</> : <><Copy size={14} /> Copy Code</>}
              </button>
              <button className={'btn btn-outline btn-sm' + (copiedCode ? ' party-copied-btn' : '')} onClick={copyInviteLink}>
                {copiedCode ? <><Check size={14} /> Link Copied</> : <><Link2 size={14} /> Copy Invite Link</>}
              </button>
            </div>
          </div>

          {errorMsg && <div className="party-alert error">{errorMsg}</div>}
          {statusMsg && <div className="party-alert info">{statusMsg}</div>}

          <div className="party-section">
            <div className="party-section-head">
              <span><Users size={14} /> Players ({connectedCount})</span>
              {role === 'host' && (
                <div className="party-bot-actions">
                  <button className="btn btn-ghost btn-sm" onClick={addBot} disabled={botCount >= BOT_ROSTER.length}>
                    <Bot size={13} /> + Add Bot
                  </button>
                  {botCount > 0 && (
                    <button className="btn btn-ghost btn-sm" onClick={removeBots}>Clear Bots</button>
                  )}
                </div>
              )}
            </div>
            <div className="party-roster-wrap">
              <div className="party-roster">
                {state.players.map(p => (
                  <div
                    key={p.id}
                    className={'party-player-chip' + (!p.connected ? ' offline' : '') + (p.isHost ? ' is-host' : '')}
                    style={{ borderColor: p.isHost ? 'rgba(232, 195, 106, 0.55)' : `${p.color}50` }}
                  >
                    <span className="party-avatar" style={{ background: p.color }}>{p.badge}</span>
                    <span className="party-player-name">{p.name}</span>
                    {p.id === myId && <span className="party-you-tag">YOU</span>}
                    {p.isHost && <Crown size={12} className="party-crown" />}
                    {p.isBot && <span className="party-tag">BOT</span>}
                  </div>
                ))}
              </div>
              {role === 'host' && state.players.length === 1 && (
                <div className="party-roster-hint">Share the room code with friends, or click + Add Bot to play solo.</div>
              )}
            </div>
          </div>

          <div className="party-settings-grid">
            <div className="party-setting">
              <label htmlFor="party-pack-select">Prompt Pack</label>
              {role === 'host' ? (
                <select
                  id="party-pack-select"
                  className="party-select"
                  value={state.settings.pack}
                  onChange={e => updateSettings({ pack: e.target.value })}
                >
                  {PARTY_PACKS.map(pk => <option key={pk.id} value={pk.id}>{pk.label}</option>)}
                </select>
              ) : (
                <div className="party-setting-val">{PARTY_PACKS.find(x => x.id === state.settings.pack)?.label}</div>
              )}
            </div>
            <div className="party-setting">
              <label>Rounds</label>
              {role === 'host' ? (
                <div className="party-pill-group">
                  {[5, 7, 10].map(n => (
                    <button key={n} className={'party-pill' + (state.settings.rounds === n ? ' active' : '')} onClick={() => updateSettings({ rounds: n })}>{n}</button>
                  ))}
                </div>
              ) : (
                <div className="party-setting-val">{state.settings.rounds} rounds</div>
              )}
            </div>
            <div className="party-setting">
              <label>Timer</label>
              {role === 'host' ? (
                <div className="party-pill-group">
                  {[20, 25, 35].map(s => (
                    <button key={s} className={'party-pill' + (state.settings.seconds === s ? ' active' : '')} onClick={() => updateSettings({ seconds: s })}>{s}s</button>
                  ))}
                </div>
              ) : (
                <div className="party-setting-val">{state.settings.seconds}s / round</div>
              )}
            </div>
            <div className="party-setting">
              <label>Duplicate Clash</label>
              {role === 'host' ? (
                <div className="party-pill-group">
                  {(['half', 'zero', 'off'] as ClashMode[]).map(m => (
                    <button key={m} className={'party-pill' + (state.settings.clashMode === m ? ' active' : '')} onClick={() => updateSettings({ clashMode: m })}>
                      {m === 'half' ? 'Half Pts' : m === 'zero' ? '0 Pts' : 'Off'}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="party-setting-val">{state.settings.clashMode === 'half' ? 'Half Pts' : state.settings.clashMode === 'zero' ? '0 Pts' : 'Off'}</div>
              )}
              <div className="party-setting-hint">{clashHint}</div>
            </div>
          </div>

          <div className="party-footer">
            <div className="party-footer-meta">
              {connectedCount} {connectedCount === 1 ? 'player' : 'players'} ready · {state.settings.rounds} rounds · {state.settings.seconds}s
            </div>
            {role === 'host' ? (
              <button className="btn btn-cyan party-start-btn" onClick={hostStartGame}>
                <Play size={16} /> Start Olympiad Party
              </button>
            ) : (
              <div className="party-waiting-note">Waiting for host to start the party…</div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // ---------------- RENDER: PLAYING ----------------
  if (state.phase === 'playing' && currentPrompt) {
    const totalMs = state.settings.seconds * 1000;
    const pct = Math.max(0, Math.min(100, (displayMs / totalMs) * 100));
    const secLeft = Math.ceil(displayMs / 1000);
    const urgent = secLeft <= 5;
    const isSpectating = Boolean(me?.joinedMidGame);
    const activePlayers = state.players.filter(p => p.connected && !p.joinedMidGame);
    const lockedCount = activePlayers.filter(p => p.locked).length;
    const remainingPlayers = Math.max(0, activePlayers.length - lockedCount);

    return (
      <div className="page party-page">
        <div className={'card prompt-card party-play-card' + (urgent ? ' urgent-frame' : '')}>
          <div className="party-play-top">
            <span className="hero-eyebrow">ROUND {state.roundIdx + 1} / {state.totalRounds} · ROOM {state.roomCode}</span>
            <div className="party-play-badges">
              <span className="party-locked-count">{lockedCount}/{activePlayers.length} locked</span>
              <span className={'party-timer-chip' + (urgent ? ' urgent' : '')}>
                <Timer size={13} /> {secLeft}s
              </span>
            </div>
          </div>
          <div className="party-timer-track">
            <div className={'party-timer-fill' + (urgent ? ' urgent' : '')} style={{ width: `${pct}%` }} />
          </div>

          <div className="party-lock-strip">
            {activePlayers.map(p => (
              <span key={p.id} className={'party-lock-pill' + (p.locked ? ' locked' : '')}>
                <span className="party-dot" style={{ background: p.color }} />
                {p.name}
                {p.locked && <Check size={11} strokeWidth={2.5} />}
              </span>
            ))}
          </div>

          <h2 className="prompt-title"><MathText text={currentPrompt.title} /></h2>
          {currentPrompt.scopeNote && <p className="prompt-scope"><MathText text={currentPrompt.scopeNote} /></p>}

          {isSpectating ? (
            <div className="party-alert info">You joined mid-round — you&apos;ll jump right into Round {state.roundIdx + 2}!</div>
          ) : localLocked ? (
            <div className="party-locked-box">
              <div className="party-locked-title">
                <span className="party-locked-check"><Check size={14} strokeWidth={2.5} /></span>
                <span>Locked in</span>
                <span className="party-locked-ans">{answerInput.trim() || '(pass)'}</span>
              </div>
              <div className="party-locked-sub">
                {remainingPlayers > 0
                  ? `Waiting on ${remainingPlayers} ${remainingPlayers === 1 ? 'player' : 'players'}…`
                  : 'All players locked in — revealing…'}
              </div>
              <div className="party-micro-label party-react-label">Send a reaction</div>
              <div className="party-react-bar">
                {PARTY_REACTIONS.map(lbl => (
                  <button key={lbl} className="party-react-btn" onClick={() => sendReaction(lbl)}>{lbl}</button>
                ))}
              </div>
            </div>
          ) : (
            <form className="answer-bar" onSubmit={submitMyAnswer}>
              <input
                ref={inputRef}
                className="answer-input"
                value={answerInput}
                onChange={e => setAnswerInput(e.target.value)}
                placeholder={currentPrompt.placeholder}
                autoCapitalize="off"
                autoCorrect="off"
                spellCheck={false}
              />
              <button type="submit" className="btn btn-cyan submit-btn">Lock In</button>
            </form>
          )}
        </div>
        {reactions.length > 0 && (
          <div className="party-floating-reactions" aria-live="polite">
            {reactions.map(r => (
              <span key={r.id} className="party-rx-toast" style={{ borderColor: r.color }}>
                <strong style={{ color: r.color }}>{r.playerName}:</strong> {r.label}
              </span>
            ))}
          </div>
        )}
      </div>
    );
  }

  // ---------------- RENDER: REVEAL ----------------
  if (state.phase === 'reveal' && state.latestRound) {
    const rec = state.latestRound;
    const roundPointsByPlayer = new Map(rec.results.map(r => [r.playerId, r.points]));
    const topRoundPts = Math.max(0, ...rec.results.map(r => r.points));
    const raceScale = Math.max(100, rankedPlayers[0]?.score ?? 0);

    return (
      <div className="page party-page">
        <div className="card reveal-card party-reveal-card">
          <div className="party-play-top">
            <span className="hero-eyebrow">ROUND {rec.roundIdx + 1} / {state.totalRounds} REVEAL</span>
            <span className="party-clash-mode-pill">CLASH: {state.settings.clashMode.toUpperCase()}</span>
          </div>
          <h3 className="party-reveal-prompt"><MathText text={rec.promptTitle} /></h3>

          <div className="party-results-list">
            {rec.results.map((r, idx) => {
              const tm = TIER_META[r.tier];
              const isMe = r.playerId === myId;
              const isTop = topRoundPts > 0 && r.points === topRoundPts;
              const playerMeta = playerById.get(r.playerId);
              const hasPenalty = r.clashedWith.length > 0 && r.basePoints > r.points;
              return (
                <div
                  key={r.playerId}
                  className={
                    'party-result-row' +
                    (isMe ? ' mine' : '') +
                    (r.clashedWith.length ? ' clashed' : '') +
                    (isTop ? ' round-leader' : '')
                  }
                  style={{ animationDelay: `${idx * 60}ms` }}
                >
                  <div className="party-res-left">
                    <span className="party-avatar sm" style={{ background: r.playerColor }}>
                      {playerMeta?.badge ?? 'PLY'}
                    </span>
                    <span className="party-res-name">{r.playerName}</span>
                    {isMe && <span className="party-you-tag">YOU</span>}
                    {isTop && <Crown size={12} className="party-crown" aria-label="Round leader" />}
                  </div>
                  <div className="party-res-mid">
                    <span className={'party-res-ans' + (!r.canonical ? ' is-miss' : '')}>
                      {r.canonical ? <MathText text={r.canonical} /> : (r.rawInput ? `${r.rawInput} (miss)` : 'No answer')}
                    </span>
                    {r.clashedWith.length > 0 && (
                      <span className="party-clash-chip">
                        <Zap size={10} /> CLASHED · {r.clashedWith.join(', ')}
                      </span>
                    )}
                  </div>
                  <div className="party-res-right">
                    <span className="ladder-tier" data-tier={r.tier}>{tm.label}</span>
                    <div className="party-res-pts-wrap">
                      {hasPenalty && <span className="party-pts-struck">+{r.basePoints}</span>}
                      <span className={'party-res-pts' + (r.clashedWith.length ? ' clashed' : '') + (r.points > 0 ? ' positive' : '')}>
                        +{r.points}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="party-leaderboard">
            <div className="party-section-head"><span><Trophy size={13} /> Live Standings</span></div>
            {rankedPlayers.map((p, idx) => {
              const delta = roundPointsByPlayer.get(p.id) ?? 0;
              return (
                <div key={p.id} className={'party-lb-row' + (p.id === myId ? ' mine' : '')}>
                  <span className="party-lb-rank">#{idx + 1}</span>
                  <span className="party-avatar sm" style={{ background: p.color }}>{p.badge}</span>
                  <span className="party-lb-name">{p.name}</span>
                  <div className="party-lb-bar-wrap">
                    <div
                      className="party-lb-bar"
                      style={{
                        width: p.score > 0 ? `${Math.max(6, (p.score / raceScale) * 100)}%` : '0%',
                        background: p.color,
                        boxShadow: p.score > 0 ? `0 0 10px ${p.color}66` : 'none',
                      }}
                    />
                  </div>
                  <span className="party-lb-score-wrap">
                    {delta > 0 && <span className="party-lb-delta">+{delta}</span>}
                    <span className="party-lb-score">{p.score}</span>
                  </span>
                </div>
              );
            })}
          </div>

          <div className="party-reveal-footer">
            <div className="party-react-bar">
              {PARTY_REACTIONS.map(lbl => (
                <button key={lbl} className="party-react-btn" onClick={() => sendReaction(lbl)}>{lbl}</button>
              ))}
            </div>

            <div className="next-row">
              {role === 'host' ? (
                <button className="btn btn-cyan" onClick={hostNextStep}>
                  {state.roundIdx + 1 >= state.totalRounds ? 'Final Podium' : 'Next Round'} <ArrowRight size={15} />
                </button>
              ) : (
                <div className="party-waiting-note">Waiting for host to advance…</div>
              )}
            </div>
          </div>
        </div>
        {reactions.length > 0 && (
          <div className="party-floating-reactions" aria-live="polite">
            {reactions.map(r => (
              <span key={r.id} className="party-rx-toast" style={{ borderColor: r.color }}>
                <strong style={{ color: r.color }}>{r.playerName}:</strong> {r.label}
              </span>
            ))}
          </div>
        )}
      </div>
    );
  }

  // ---------------- RENDER: PODIUM ----------------
  const awards = computePartyAwards(state.players, state.history);
  const topThree = rankedPlayers.slice(0, 3);
  const restPlayers = rankedPlayers.slice(3);
  const playerByName = new Map(state.players.map(p => [p.name, p]));

  return (
    <div className="page party-page">
      <div className="card scorecard-hero party-podium-card">
        <div className="hero-eyebrow"><Trophy size={12} /> OLYMPUS PARTY COMPLETE · ROOM {state.roomCode}</div>
        <h2 className="party-title">Final Standings</h2>

        <div className="party-podium-stage">
          {topThree.map((p, idx) => {
            const rank = idx + 1;
            const medalLabel = rank === 1 ? 'GOLD' : rank === 2 ? 'SILVER' : 'BRONZE';
            return (
              <div key={p.id} className={`party-podium-pedestal podium-place-${rank}`}>
                {rank === 1 && <Crown size={20} className="party-podium-crown" />}
                <span className={`party-podium-medal medal-${rank}`}>{medalLabel}</span>
                <span className="party-avatar" style={{ background: p.color }}>{p.badge}</span>
                <div className="party-podium-pedestal-name">
                  <span className="party-podium-name-text">{p.name}</span>
                  {p.id === myId && <span className="party-you-tag">YOU</span>}
                </div>
                <div className="party-podium-score">
                  {p.score} <small>/ {maxPossible}</small>
                </div>
              </div>
            );
          })}
        </div>

        {restPlayers.length > 0 && (
          <div className="party-podium-rest">
            {restPlayers.map((p, idx) => (
              <div key={p.id} className="party-podium-row">
                <span className="party-podium-rank-num">#{idx + 4}</span>
                <span className="party-avatar sm" style={{ background: p.color }}>{p.badge}</span>
                <span className="party-podium-name">
                  <span className="party-podium-name-text">{p.name}</span>
                  {p.id === myId && <span className="party-you-tag">YOU</span>}
                </span>
                <span className="party-podium-score">{p.score} <small>/ {maxPossible}</small></span>
              </div>
            ))}
          </div>
        )}

        {awards.length > 0 && (
          <div className="party-awards-grid">
            {awards.map(a => {
              const winnerMeta = playerByName.get(a.winner);
              return (
                <div key={a.title} className="party-award-card">
                  <div className="party-award-title"><Sparkles size={12} /> {a.title}</div>
                  <div className="party-award-winner">
                    {winnerMeta && <span className="party-dot" style={{ background: winnerMeta.color }} />}
                    <span>{a.winner}</span>
                  </div>
                  <div className="party-award-detail">{a.detail}</div>
                </div>
              );
            })}
          </div>
        )}

        <div className="summary-actions party-podium-actions">
          {role === 'host' && (
            <button className="btn btn-cyan" onClick={hostPlayAgain}>
              <RotateCcw size={14} /> Play Again (Same Room)
            </button>
          )}
          <button className="btn btn-outline" onClick={copySummary}>
            {copiedSummary ? <><Check size={14} /> Copied</> : <><Copy size={14} /> Copy Discord Results</>}
          </button>
          <button className="btn btn-ghost" onClick={leaveParty}><LogOut size={14} /> Leave Room</button>
        </div>
      </div>
    </div>
  );
}
