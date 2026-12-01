import { describe, expect, it } from 'vitest';
import { ASCENT, TRAVEL, ascentWait, carried, isClimbManifest, planMove, playbackRateAt, restUnits, stillIndex, timeOf, unitsOf } from '../climb';

const m = { frames: 1801, fps: 30 };
const MAX = 7000;

describe('climb time mapping', () => {
  it('puts the first and last frame at the ends of the scale', () => {
    expect(timeOf(0, m, MAX)).toBeCloseTo(0.5 / 30, 6);
    expect(timeOf(MAX, m, MAX)).toBeCloseTo(1800.5 / 30, 6);
    expect(timeOf(MAX, m, MAX)).toBeLessThan(m.frames / m.fps);
  });
  it('clamps out-of-range progress', () => {
    expect(timeOf(-50, m, MAX)).toBe(timeOf(0, m, MAX));
    expect(timeOf(MAX * 2, m, MAX)).toBe(timeOf(MAX, m, MAX));
    expect(unitsOf(-1, m, MAX)).toBe(0);
    expect(unitsOf(1e6, m, MAX)).toBe(MAX);
  });
  it('round-trips every score a run can end on', () => {
    for (let score = 0; score <= 700; score += 5) {
      const units = score * 10;
      expect(unitsOf(timeOf(units, m, MAX), m, MAX)).toBeCloseTo(units, 6);
    }
  });
  it('lands each score on its own frame', () => {
    const frameOf = (units: number) => Math.floor(timeOf(units, m, MAX) * m.fps);
    expect(frameOf(0)).toBe(0);
    expect(frameOf(MAX)).toBe(1800);
    expect(frameOf(100)).toBeGreaterThan(frameOf(0));
  });
});

describe('planMove', () => {
  const fps = 30;
  it('stays put within a frame of the target', () => {
    expect(planMove(10, 10.01, fps)).toEqual({ kind: 'stay' });
    expect(planMove(10, 9.99, fps)).toEqual({ kind: 'stay' });
  });
  it('plays short moves at normal speed', () => {
    expect(planMove(0, 0.86, fps)).toEqual({ kind: 'play', rate: 1 });
    expect(planMove(0, TRAVEL.maxSeconds, fps)).toEqual({ kind: 'play', rate: 1 });
  });
  it('speeds up long moves so they take the maximum travel time', () => {
    const mv = planMove(5, 5 + TRAVEL.maxSeconds * 2, fps);
    expect(mv.kind).toBe('play');
    if (mv.kind === 'play') expect(mv.rate).toBeCloseTo(2, 6);
  });
  it('accelerates through the middle of a leg and eases into the landing', () => {
    const start = playbackRateAt(0, 3);
    const mid = playbackRateAt(0.5, 3);
    const end = playbackRateAt(1, 3);
    expect(mid).toBeGreaterThan(start);
    expect(mid).toBeGreaterThan(end);
    expect(mid).toBeLessThanOrEqual(6);
  });
  it('never plays faster than the cap: cuts ahead first', () => {
    const mv = planMove(0, 40, fps);
    expect(mv).toEqual({ kind: 'cut-play', to: 40 - TRAVEL.maxRate * TRAVEL.maxSeconds, rate: TRAVEL.maxRate });
  });
  it('cuts when the target is behind', () => {
    expect(planMove(30, 0.02, fps)).toEqual({ kind: 'cut', to: 0.02 });
  });
  it('covers the biggest single answer of a seven-prompt run without a cut', () => {
    const video = { frames: 1801, fps: 30 };
    const from = timeOf(0, video, MAX);
    const to = timeOf(1000, video, MAX);
    const mv = planMove(from, to, video.fps);
    expect(mv.kind).toBe('play');
    if (mv.kind === 'play') expect(mv.rate).toBeLessThanOrEqual(TRAVEL.maxRate);
  });
});

describe('stills', () => {
  const stills = [0, 1400, 2800, 4200, 5600, 7000].map(units => ({ units, src: `s${units}.jpg` }));
  it('picks the nearest still', () => {
    expect(stillIndex(0, stills)).toBe(0);
    expect(stillIndex(690, stills)).toBe(0);
    expect(stillIndex(710, stills)).toBe(1);
    expect(stillIndex(7000, stills)).toBe(5);
    expect(stillIndex(100, [])).toBe(-1);
  });
});

describe('manifest validation', () => {
  const good = { frames: 1801, fps: 30, width: 1280, height: 720, sources: [{ src: 'a.mp4', type: 'video/mp4' }], stills: [{ units: 0, src: 'a.jpg' }] };
  it('accepts a well-formed manifest', () => {
    expect(isClimbManifest(good)).toBe(true);
    expect(isClimbManifest({ ...good, sources: [], stills: [] })).toBe(true);
  });
  it('rejects malformed ones', () => {
    expect(isClimbManifest(null)).toBe(false);
    expect(isClimbManifest({ ...good, frames: 1 })).toBe(false);
    expect(isClimbManifest({ ...good, fps: 0 })).toBe(false);
    expect(isClimbManifest({ ...good, sources: [{ src: 5, type: 'x' }] })).toBe(false);
    expect(isClimbManifest({ ...good, stills: [{ src: 'a.jpg' }] })).toBe(false);
    expect(isClimbManifest('<!doctype html>')).toBe(false);
  });
});

describe('rest stops', () => {
  it('snaps to the grid and stays in range', () => {
    expect(restUnits(210, 50, MAX)).toBe(200);
    expect(restUnits(225, 50, MAX)).toBe(250);
    expect(restUnits(6990, 50, MAX)).toBe(7000);
    expect(restUnits(-5, 50, MAX)).toBe(0);
    expect(restUnits(9999, 50, MAX)).toBe(MAX);
    expect(restUnits(210, undefined, MAX)).toBe(210);
  });
  it('every score of a seven-prompt run is already a stop', () => {
    for (let score = 0; score <= 700; score += 5) expect(restUnits(score * 10, 50, MAX)).toBe(score * 10);
  });
  it('every stop is a whole video frame when frames - 1 is a multiple of 140', () => {
    const video = { frames: 1541, fps: 30 };
    for (let stop = 0; stop <= MAX; stop += 50) {
      const frame = timeOf(stop, video, MAX) * video.fps - 0.5;
      expect(Math.abs(frame - Math.round(frame))).toBeLessThan(1e-6);
    }
  });
});

describe('ascentWait', () => {
  it('holds the card back while the picture is still travelling, up to the cap', () => {
    expect(ascentWait(0, false, true, false)).toBe(ASCENT.capMs);
    expect(ascentWait(2000, false, true, false)).toBe(ASCENT.capMs - 2000);
    expect(ascentWait(ASCENT.capMs + 500, false, true, false)).toBe(0);
  });
  it('outlasts the longest move the video can make', () => {
    expect(ASCENT.capMs).toBeGreaterThan(TRAVEL.maxSeconds * 1000 + 1000);
  });
  it('keeps the stamp readable after a short move', () => {
    expect(ascentWait(300, true, true, false)).toBe(ASCENT.minMs - 300);
    expect(ascentWait(3000, true, true, false)).toBe(0);
  });
  it('is brief for a pass and briefer with reduced motion', () => {
    expect(ascentWait(0, true, false, false)).toBe(ASCENT.passMs);
    expect(ascentWait(0, true, true, true)).toBe(ASCENT.reducedMs);
    expect(ASCENT.reducedMs).toBeLessThan(ASCENT.passMs);
  });
});

describe('carried progress', () => {
  it('starts at the true start and lands on the true target', () => {
    expect(carried(200, 200, 450, 210, 420)).toBe(210);
    expect(carried(450, 200, 450, 210, 420)).toBe(420);
    expect(carried(325, 200, 450, 210, 420)).toBeCloseTo(315, 6);
  });
  it('never leaves the interval and copes with a zero-length move', () => {
    expect(carried(900, 200, 450, 210, 420)).toBe(420);
    expect(carried(0, 200, 450, 210, 420)).toBe(210);
    expect(carried(200, 200, 200, 210, 230)).toBe(230);
  });
});
