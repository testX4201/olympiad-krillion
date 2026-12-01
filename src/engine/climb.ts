/**
 * The climb is one pre-rendered video: frame k shows the mountain at progress k / (frames - 1).
 * These helpers map game progress to video time and decide how to get from one place to another.
 * No DOM here, so all of it can be unit-tested.
 */

export interface ClimbSource { src: string; type: string }
export interface ClimbStill { units: number; src: string }
export interface ClimbManifest {
  frames: number;
  fps: number;
  width: number;
  height: number;
  sources: ClimbSource[];
  /**
   * Sharp frames of the same climb, lowest progress first. The video carries motion blur, which is right
   * while it moves and wrong once it stops, so the matching still is laid over it at rest. They are also
   * the whole picture when video cannot play.
   */
  stills: ClimbStill[];
  /** spacing, in progress units, of the places the picture may rest (there is a still for each); absent = anywhere */
  grid?: number;
}

/** the place the picture rests for a given progress: the nearest grid stop */
export function restUnits(units: number, grid: number | undefined, maxUnits: number): number {
  const u = Math.min(maxUnits, Math.max(0, units));
  if (!grid || grid <= 0) return u;
  return Math.min(maxUnits, Math.round(u / grid) * grid);
}

/**
 * Progress to show in the HUD while the picture travels from one rest stop to another. The picture moves
 * between grid stops; the score need not sit exactly on one, so the number is carried linearly alongside
 * and lands exactly on the true value when the picture arrives.
 */
export function carried(pictureNow: number, pictureFrom: number, pictureTo: number, trueFrom: number, trueTo: number): number {
  const span = pictureTo - pictureFrom;
  if (Math.abs(span) < 1e-6) return trueTo;
  const k = Math.min(1, Math.max(0, (pictureNow - pictureFrom) / span));
  return trueFrom + (trueTo - trueFrom) * k;
}

/** longest a single move may take on screen, and the fastest the video may be played to keep to it */
export const TRAVEL = { maxSeconds: 2.2, maxRate: 5 } as const;

/**
 * Smooth ease-in-out acceleration gradient for video playbackRate across a climb leg (`progress` in [0, 1]).
 * Ramps up through the middle of long climbs (Shortlist / Special Prize) and eases gently into the landing still.
 */
export function playbackRateAt(progress: number, baseRate: number): number {
  const p = Math.min(1, Math.max(0, progress));
  const boost = Math.sin(Math.PI * p); // 0 at ends, 1 at midpoint
  const floor = Math.max(0.95, baseRate * 0.62);
  const peak = Math.min(6, Math.max(baseRate * 1.45, baseRate + 0.45));
  return floor + (peak - floor) * boost;
}

/**
 * Staging of a result: after an answer the mountain has the screen while the picture travels, and the result
 * card waits for it. `capMs` is the longest the card can be held back, whatever the picture does.
 */
export const ASCENT = { minMs: 900, passMs: 700, reducedMs: 350, skipAfterMs: 250, capMs: TRAVEL.maxSeconds * 1000 + 1800 } as const;

/** ms from now until the result card may appear, `elapsedMs` after the answer was taken */
export function ascentWait(elapsedMs: number, arrived: boolean, scored: boolean, reducedMotion: boolean): number {
  if (!arrived) return Math.max(0, ASCENT.capMs - elapsedMs);
  const min = reducedMotion ? ASCENT.reducedMs : scored ? ASCENT.minMs : ASCENT.passMs;
  return Math.max(0, min - elapsedMs);
}

/** video time at which the frame for `units` of progress is on screen (the middle of that frame) */
export function timeOf(units: number, m: Pick<ClimbManifest, 'frames' | 'fps'>, maxUnits: number): number {
  const u = Math.min(1, Math.max(0, units / maxUnits));
  return (u * (m.frames - 1) + 0.5) / m.fps;
}

/** inverse of timeOf */
export function unitsOf(time: number, m: Pick<ClimbManifest, 'frames' | 'fps'>, maxUnits: number): number {
  const u = (time * m.fps - 0.5) / (m.frames - 1);
  return Math.min(1, Math.max(0, u)) * maxUnits;
}

export type Move =
  | { kind: 'stay' }
  /** play forward to the target at this rate */
  | { kind: 'play'; rate: number }
  /** fade out, seek to `to`, fade in: the only way to go down, since the video never plays backwards */
  | { kind: 'cut'; to: number }
  /** too far to play in full: cut to `to`, then play the rest */
  | { kind: 'cut-play'; to: number; rate: number };

export function planMove(now: number, target: number, fps: number): Move {
  const dt = target - now;
  if (Math.abs(dt) < 0.75 / fps) return { kind: 'stay' };
  if (dt < 0) return { kind: 'cut', to: target };
  const rate = dt / TRAVEL.maxSeconds;
  if (rate <= 1) return { kind: 'play', rate: 1 };
  if (rate <= TRAVEL.maxRate) return { kind: 'play', rate };
  return { kind: 'cut-play', to: target - TRAVEL.maxRate * TRAVEL.maxSeconds, rate: TRAVEL.maxRate };
}

/** index of the still to show at `units`: the nearest one */
export function stillIndex(units: number, stills: ClimbStill[]): number {
  let best = -1;
  let bestDist = Infinity;
  for (let i = 0; i < stills.length; i++) {
    const d = Math.abs(stills[i].units - units);
    if (d < bestDist) { best = i; bestDist = d; }
  }
  return best;
}

export function isClimbManifest(v: unknown): v is ClimbManifest {
  if (typeof v !== 'object' || v === null) return false;
  const m = v as Record<string, unknown>;
  const num = (k: string) => typeof m[k] === 'number' && Number.isFinite(m[k] as number) && (m[k] as number) > 0;
  if (!num('frames') || !num('fps') || !num('width') || !num('height') || (m.frames as number) < 2) return false;
  const srcOk = (a: unknown, extra: (o: Record<string, unknown>) => boolean) =>
    Array.isArray(a) && a.every(o => typeof o === 'object' && o !== null && typeof (o as Record<string, unknown>).src === 'string' && extra(o as Record<string, unknown>));
  if (m.grid !== undefined && !(typeof m.grid === 'number' && m.grid > 0)) return false;
  return srcOk(m.sources, o => typeof o.type === 'string') && srcOk(m.stills, o => typeof o.units === 'number');
}
