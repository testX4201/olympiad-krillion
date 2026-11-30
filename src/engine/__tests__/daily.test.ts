import { describe, it, expect } from 'vitest';
import { getDailyDive, getFeaturedClassicDive, DAILY_SLOT_ORDER } from '../daily';
import type { Prompt } from '../types';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const prompts: Prompt[] = JSON.parse(readFileSync(join(here, '../../../public/data/prompts.json'), 'utf-8'));

describe('getDailyDive', () => {
  it('returns 7 distinct prompts, one per slot', () => {
    const dive = getDailyDive(prompts, '2026-11-30');
    expect(dive.length).toBe(7);
    const ids = dive.map(p => p.id);
    expect(new Set(ids).size).toBe(7);
    for (let i = 0; i < DAILY_SLOT_ORDER.length; i++) {
      expect(dive[i].dailySlot).toBe(DAILY_SLOT_ORDER[i]);
    }
  });
  it('deterministic for same date', () => {
    const a = getDailyDive(prompts, '2026-11-30').map(p => p.id);
    const b = getDailyDive(prompts, '2026-11-30').map(p => p.id);
    expect(a).toEqual(b);
  });
  it('different dates give different dives', () => {
    const a = getDailyDive(prompts, '2026-11-30').map(p => p.id);
    const b = getDailyDive(prompts, '2026-12-01').map(p => p.id);
    expect(a).not.toEqual(b);
  });
  it('rotates subject theorem across consecutive days', () => {
    const subjects = [];
    for (let d = 1; d <= 4; d++) {
      const dive = getDailyDive(prompts, `2026-01-0${d}`);
      subjects.push(dive[0].id);
    }
    // all four subjects covered in cyclic G->A->C->N rotation order
    expect(new Set(subjects).size).toBe(4);
    const order = ['geo-theorem', 'alg-theorem', 'combo-theorem', 'nt-theorem'];
    for (let i = 0; i < 3; i++) {
      const cur = order.indexOf(subjects[i]);
      const nxt = order.indexOf(subjects[i + 1]);
      expect((cur + 1) % 4).toBe(nxt);
    }
  });
  it('culture slot included by default', () => {
    const dive = getDailyDive(prompts, '2026-11-30');
    expect(dive.some(p => p.dailySlot === 'culture')).toBe(true);
  });
  it('rotates slot 2 evenly across theory, theorems, and numbers packs', () => {
    const counts: Record<string, number> = {};
    for (let d = 1; d <= 30; d++) {
      const dive = getDailyDive(prompts, `2026-12-${String(d).padStart(2, '0')}`);
      const pk = dive[1].pack;
      counts[pk] = (counts[pk] ?? 0) + 1;
    }
    expect(counts['theory']).toBe(10);
    expect(counts['theorems']).toBe(10);
    expect(counts['numbers']).toBe(10);
  });
});

describe('getFeaturedClassicDive', () => {
  it('has exactly the 7 flagship prompts in order', () => {
    const dive = getFeaturedClassicDive(prompts);
    expect(dive.length).toBe(7);
    expect(dive.map(p => p.id)).toEqual([
      'geo-theorem', 'cauchy-fe', 'imo-host-year', 'imo-gold-medalist',
      'imosl-geo-orthocenter', 'imo-hard-problems', 'oly-slang-degen',
    ]);
  });
});
