import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import type { ProblemLookup, Prompt, Tier } from '../types';
import { matchAnswer } from '../matcher';
import { NUMBER_RULES } from '../numbers';
import { DAILY_SLOT_ORDER } from '../daily';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../../..');
const prompts: Prompt[] = JSON.parse(readFileSync(join(root, 'public/data/prompts.json'), 'utf-8'));
const lookup: ProblemLookup = JSON.parse(readFileSync(join(root, 'public/data/problem_lookup.json'), 'utf-8'));

const TIERS: Tier[] = ['plankton', 'too_clever', 'schooler', 'rare', 'deep_cut', 'krillion'];
const CORE_TIERS: Tier[] = ['plankton', 'schooler', 'rare', 'deep_cut', 'krillion'];
const VALID_SLOTS = new Set<string>(DAILY_SLOT_ORDER);

describe('dataset integrity', () => {
  it('has at least 100 prompts with unique ids', () => {
    expect(prompts.length).toBeGreaterThanOrEqual(100);
    expect(new Set(prompts.map(p => p.id)).size).toBe(prompts.length);
  });
  it('every prompt schema valid with answers, valid dailySlot, and tier coverage', () => {
    for (const p of prompts) {
      expect(p.id).toBeTruthy();
      expect(p.title).toBeTruthy();
      expect(p.scopeNote).toBeTruthy();
      expect(VALID_SLOTS.has(p.dailySlot), `${p.id} has invalid dailySlot ${p.dailySlot}`).toBe(true);
      expect(p.answers.length).toBeGreaterThanOrEqual(10);
      const tiers = new Set(p.answers.map(a => a.tier));
      for (const t of CORE_TIERS) expect(tiers, `${p.id} missing tier ${t}`).toContain(t);
      for (const a of p.answers) {
        expect(a.canonical).toBeTruthy();
        expect(TIERS).toContain(a.tier);
      }
    }
  });
  it('exactly 7 featured classics', () => {
    expect(prompts.filter(p => p.featuredClassic).length).toBe(7);
  });
  it('lookup populated', () => {
    expect(Object.keys(lookup.imosl).length).toBeGreaterThan(400);
    expect(Object.keys(lookup.imo).length).toBeGreaterThan(300);
    expect(Object.keys(lookup.usamo).length).toBeGreaterThan(200);
  });
});

describe('end-to-end matches on real data', () => {
  const byId = (id: string) => prompts.find(p => p.id === id)!;

  it('Pythagorean theorem', () => {
    const r = matchAnswer(byId('geo-theorem'), 'Pythagorean');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.tier).toBe('plankton');
  });
  it('cauchy continuous at 0', () => {
    const r = matchAnswer(byId('cauchy-fe'), 'continuous at 0');
    expect(r.status).toBe('accepted');
  });
  it('Romania 1959', () => {
    const r = matchAnswer(byId('imo-host-year'), 'Romania 1959');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.tier).toBe('plankton');
  });
  it('Terence Tao gold', () => {
    const r = matchAnswer(byId('imo-gold-medalist'), 'Terence Tao');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.tier).toBe('plankton');
  });
  it('real orthocenter IMOSL code', () => {
    const p = byId('imosl-geo-orthocenter');
    const anyAnswer = p.answers[0].canonical;
    const r = matchAnswer(p, anyAnswer, lookup);
    expect(r.status).toBe('accepted');
  });
  it('xooks slang', () => {
    const r = matchAnswer(byId('oly-slang-degen'), 'xooks');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.tier).toBe('too_clever');
  });
  it('proset camp game', () => {
    const r = matchAnswer(byId('camp-games'), 'ProSet');
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.tier).toBe('krillion');
  });
  it('hard problem 1988 P6', () => {
    const r = matchAnswer(byId('imo-hard-problems'), '1988 P6', lookup);
    expect(r.status).toBe('accepted');
    if (r.status === 'accepted') expect(r.entry.statement).toBeTruthy();
  });
  it('easy problem rejection with solve count', () => {
    const r = matchAnswer(byId('imo-hard-problems'), '2024 P1', lookup);
    expect(r.status).toBe('rejected');
    if (r.status === 'rejected') expect(r.hint).toContain('perfect scores');
  });
  it('every computed number prompt sample is accepted with matching tier', () => {
    const numPrompts = prompts.filter(p => p.matchMode === 'number');
    expect(numPrompts.length).toBeGreaterThanOrEqual(25);
    for (const p of numPrompts) {
      for (const a of p.answers) {
        const r = matchAnswer(p, a.canonical);
        expect(r.status, `${p.id}: ${a.canonical}`).toBe('accepted');
        if (r.status === 'accepted') {
          expect(r.entry.tier, `${p.id}: ${a.canonical}`).toBe(a.tier);
        }
      }
    }
  });

  it('every prompt has a valid matchMode and accepts its first canonical answer', () => {
    const validModes = new Set(['text', 'person', 'problem', 'country', 'city', 'host_year', 'number', 'imosl_code', 'imo_code', 'usamo_code']);
    for (const p of prompts) {
      expect(validModes.has(p.matchMode), `${p.id} invalid matchMode ${p.matchMode}`).toBe(true);
      const first = p.answers[0];
      const r = matchAnswer(p, first.canonical, lookup);
      expect(r?.status, `${p.id}: ${first.canonical}`).toBe('accepted');
    }
  });

  it('every non-problem-hunter placeholder example is accepted by matchAnswer', () => {
    const skip = new Set(['num-pythagorean-triple', 'num-twin-primes', 'imo-special-prize']);
    for (const p of prompts) {
      if (p.pack === 'problem_hunter' || skip.has(p.id)) continue;
      const m = (p.placeholder || '').match(/^e\.g\.\s*(.+?)(?:\.{3}|…)?$/i);
      if (!m) continue;
      const parts = m[1].split(/,\s*or\s+|,\s*|\s+or\s+/i).map(s => s.trim()).filter(Boolean);
      for (const ex of parts) {
        const r = matchAnswer(p, ex, lookup);
        expect(r.status, `${p.id} placeholder example "${ex}"`).toBe('accepted');
      }
    }
  });

  it('every number prompt has a live rule in NUMBER_RULES and accepts computed answers', () => {
    for (const p of prompts) {
      if (p.matchMode !== 'number') continue;
      expect(typeof p.rule, `${p.id} missing rule field`).toBe('string');
      expect(p.rule! in NUMBER_RULES, `${p.id} unknown rule ${p.rule}`).toBe(true);
    }
  });
});
