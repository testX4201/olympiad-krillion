import { describe, expect, it } from 'vitest';
import type { Prompt } from '../types';
import {
  buildDiscordPartySummary,
  computePartyAwards,
  generateRoomCode,
  normalizeRoomCode,
  pickBotAnswer,
  pickPartyPrompts,
  resolvePartyRound,
  type PartyPlayer,
  type PartyState,
  type RawSubmit,
} from '../party';

const samplePrompt: Prompt = {
  id: 'geo-theorem',
  title: 'Name a Geometry theorem',
  scopeNote: 'Euclidean geometry theorems',
  sourceLabel: '',
  placeholder: 'Type a theorem…',
  pack: 'theorems',
  dailySlot: 'subject_theorem',
  matchMode: 'text',
  stripSuffixes: ['theorem'],
  answers: [
    { id: '1', canonical: 'Pythagorean Theorem', tier: 'plankton', detail: 'a^2 + b^2 = c^2', aliases: ['Pythagoras'] },
    { id: '2', canonical: "Ceva's Theorem", tier: 'schooler', detail: 'Concurrency criterion' },
    { id: '3', canonical: "Poncelet's Porism", tier: 'rare', detail: 'Conic closure' },
    { id: '4', canonical: 'Forgotten Coaxiality Lemma', tier: 'deep_cut', detail: 'Radical axis' },
  ],
};

const mkPlayers = (): PartyPlayer[] => [
  { id: 'p1', name: 'Alice', color: '#38bdf8', badge: 'MOP', isHost: true, score: 0, connected: true, locked: true },
  { id: 'p2', name: 'Bob', color: '#f472b6', badge: 'GEO', isHost: false, score: 0, connected: true, locked: true },
  { id: 'p3', name: 'Carol', color: '#34d399', badge: 'OTIS', isHost: false, score: 0, connected: true, locked: true },
];

describe('Olympiad Party engine', () => {
  it('generates clean 4-char room codes and normalizes input', () => {
    const code = generateRoomCode(4);
    expect(code).toMatch(/^[A-Z2-9]{4}$/);
    expect(normalizeRoomCode(' ab-9!z ')).toBe('AB9Z');
  });

  it('applies duplicate-answer clash halving in half mode', () => {
    const players = mkPlayers();
    const submits = new Map<string, RawSubmit>([
      ['p1', { playerId: 'p1', rawInput: "Poncelet's Porism", elapsedMs: 4000 }],
      ['p2', { playerId: 'p2', rawInput: 'Poncelet Porism', elapsedMs: 6000 }],
      ['p3', { playerId: 'p3', rawInput: 'Forgotten Coaxiality Lemma', elapsedMs: 9000 }],
    ]);
    const { record, updatedPlayers } = resolvePartyRound(players, submits, samplePrompt, null, 0, 'half');
    const r1 = record.results.find(r => r.playerId === 'p1')!;
    const r2 = record.results.find(r => r.playerId === 'p2')!;
    const r3 = record.results.find(r => r.playerId === 'p3')!;

    expect(r1.clashedWith).toEqual(['Bob']);
    expect(r2.clashedWith).toEqual(['Alice']);
    expect(r1.points).toBe(30); // half of 60
    expect(r2.points).toBe(30);
    expect(r3.clashedWith).toEqual([]);
    expect(r3.points).toBe(85);
    expect(updatedPlayers.find(p => p.id === 'p3')!.score).toBe(85);
  });

  it('zeros out clashed answers in strict zero mode', () => {
    const players = mkPlayers();
    const submits = new Map<string, RawSubmit>([
      ['p1', { playerId: 'p1', rawInput: 'Pythagoras', elapsedMs: 2000 }],
      ['p2', { playerId: 'p2', rawInput: 'Pythagorean Theorem', elapsedMs: 3000 }],
      ['p3', { playerId: 'p3', rawInput: "Ceva's Theorem", elapsedMs: 5000 }],
    ]);
    const { record } = resolvePartyRound(players, submits, samplePrompt, null, 0, 'zero');
    expect(record.results.find(r => r.playerId === 'p1')!.points).toBe(0);
    expect(record.results.find(r => r.playerId === 'p2')!.points).toBe(0);
    expect(record.results.find(r => r.playerId === 'p3')!.points).toBe(30);
  });

  it('computes awards, bot answers, prompt picks, and discord summary', () => {
    const players = mkPlayers();
    const submits = new Map<string, RawSubmit>([
      ['p1', { playerId: 'p1', rawInput: "Poncelet's Porism", elapsedMs: 3000 }],
      ['p2', { playerId: 'p2', rawInput: "Poncelet's Porism", elapsedMs: 4000 }],
      ['p3', { playerId: 'p3', rawInput: 'Forgotten Coaxiality Lemma', elapsedMs: 7000 }],
    ]);
    const { record, updatedPlayers } = resolvePartyRound(players, submits, samplePrompt, null, 0, 'half');
    const awards = computePartyAwards(updatedPlayers, [record]);
    expect(awards.some(a => a.title === 'Deepest Cut' && a.winner === 'Carol')).toBe(true);
    expect(awards.some(a => a.title === 'Hivemind Magnet')).toBe(true);

    const state: PartyState = {
      roomCode: 'MOPS',
      phase: 'podium',
      settings: { pack: 'mix', rounds: 1, seconds: 25, clashMode: 'half' },
      players: updatedPlayers,
      roundIdx: 0,
      totalRounds: 1,
      promptIds: ['geo-theorem'],
      roundEndsAt: null,
      remainingMs: null,
      history: [record],
      latestRound: record,
    };
    expect(buildDiscordPartySummary(state)).toContain('Olympiad Party (MOPS)');
    expect(pickPartyPrompts([samplePrompt], 'mix', 1)).toHaveLength(1);
    expect(typeof pickBotAnswer(samplePrompt, 'cracked')).toBe('string');
  });
});
