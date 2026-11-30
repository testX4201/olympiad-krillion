let ctx: AudioContext | null = null;
let muted = false;
try { muted = localStorage.getItem('krillion_muted') === '1'; } catch { /* noop */ }

export function isMuted() { return muted; }
export function setMuted(v: boolean) {
  muted = v;
  try { localStorage.setItem('krillion_muted', v ? '1' : '0'); } catch { /* noop */ }
}

function ac(): AudioContext | null {
  if (muted) return null;
  try {
    if (!ctx) ctx = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
    if (ctx.state === 'suspended') void ctx.resume();
    return ctx;
  } catch {
    return null;
  }
}

function tone(freq: number, start: number, dur: number, type: OscillatorType, gain: number, freqEnd?: number) {
  const c = ac();
  if (!c) return;
  const t0 = c.currentTime + start;
  const osc = c.createOscillator();
  const g = c.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t0);
  if (freqEnd) osc.frequency.exponentialRampToValueAtTime(freqEnd, t0 + dur);
  g.gain.setValueAtTime(0.0001, t0);
  g.gain.exponentialRampToValueAtTime(gain, t0 + 0.02);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
  osc.connect(g).connect(c.destination);
  osc.start(t0);
  osc.stop(t0 + dur + 0.05);
}

function noiseWhoosh(dur: number, gain: number) {
  const c = ac();
  if (!c) return;
  const t0 = c.currentTime;
  const len = Math.floor(c.sampleRate * dur);
  const buf = c.createBuffer(1, len, c.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / len);
  const src = c.createBufferSource();
  src.buffer = buf;
  const filter = c.createBiquadFilter();
  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(900, t0);
  filter.frequency.exponentialRampToValueAtTime(140, t0 + dur);
  const g = c.createGain();
  g.gain.setValueAtTime(gain, t0);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
  src.connect(filter).connect(g).connect(c.destination);
  src.start(t0);
}

/** soft bubble whoosh + harmonic chime; richer for high tiers, golden chord for Special Prize */
export function playDivePlunge(points: number) {
  noiseWhoosh(0.7 + points / 200, 0.05 + Math.min(0.1, points / 1500));
  if (points >= 100) {
    // golden chord
    [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => tone(f, 0.05 + i * 0.07, 1.1, 'sine', 0.045));
    tone(261.63, 0.02, 1.3, 'triangle', 0.05);
  } else if (points >= 60) {
    [440, 554.37, 659.25].forEach((f, i) => tone(f, 0.04 + i * 0.06, 0.9, 'sine', 0.04));
  } else if (points >= 30) {
    tone(392, 0.04, 0.7, 'sine', 0.04);
    tone(523.25, 0.12, 0.7, 'sine', 0.035);
  } else if (points > 0) {
    tone(440, 0.04, 0.5, 'sine', 0.035);
  }
}

export function playReject() {
  tone(110, 0, 0.22, 'sine', 0.06, 70);
}

export function playFakesolve() {
  tone(330, 0, 0.25, 'sine', 0.04, 300);
  tone(247, 0.22, 0.35, 'sine', 0.04, 220);
}

export function playClose() {
  tone(520, 0, 0.15, 'sine', 0.025, 500);
}
