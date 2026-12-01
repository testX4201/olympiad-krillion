import { useEffect, useRef, useState } from 'react';
import { MAX_UNITS } from '../theme/world';
import { carried, isClimbManifest, planMove, playbackRateAt, restUnits, stillIndex, timeOf, unitsOf, type ClimbManifest, type Move } from '../engine/climb';

interface Props {
  /** progress the climb should be at, in units (0..MAX_UNITS) */
  target: number;
  /** called with the progress that is on screen right now, while it changes */
  onProgress: (units: number) => void;
  plungePulse: number;
  plungePoints: number;
  celebration: boolean;
  /** true while the picture is travelling along the path, false once it has settled */
  onMoving?: (moving: boolean) => void;
}

const MANIFEST_URL = 'climb/climb.json';
const VEIL_MS = 260;
/** how long a rest still takes to fade in over the paused video; must match .climb-still in app.css */
const STILL_FADE_MS = 700;
/** give up on video (and fall back to stills) if it sits without new frames for this long while it should be moving */
const STALL_MS = 6000;

interface Spark { x: number; y: number; vx: number; vy: number; g: number; life: number; ttl: number; size: number; hue: number }

/**
 * Full-screen backdrop: the pre-rendered climb up Olympus.
 *
 * With a playable video it plays forward to each new target and holds there, then lays the sharp still for
 * that spot over the (motion-blurred) paused frame. Going down (a new run, or home) is a cut through black,
 * because the video only runs one way. Without video (no manifest, unsupported codec, autoplay refused,
 * reduced motion, data saver, a stalled connection) it cross-fades between the stills alone. With neither,
 * a plain sky gradient. Progress is reported back from what is actually on screen, so the HUD and the
 * picture never disagree.
 */
export default function ClimbScene({ target, onProgress, plungePulse, plungePoints, celebration, onMoving }: Props) {
  const [manifest, setManifest] = useState<ClimbManifest | null>(null);
  const [videoOn, setVideoOn] = useState(false);
  const [moving, setMoving] = useState(false);
  const [still, setStill] = useState<{ a: number; b: number; showB: boolean }>({ a: -1, b: -1, showB: false });
  const videoRef = useRef<HTMLVideoElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const veilRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const live = useRef({
    target, onProgress, manifest: null as ClimbManifest | null, mode: 'stills' as 'video' | 'stills',
    shown: target, reduced: false, celebration, retarget: () => {}, burst: (_big: boolean) => {},
  });
  live.current.target = target;
  live.current.onProgress = onProgress;
  live.current.celebration = celebration;

  useEffect(() => { onMoving?.(videoOn && moving); }, [onMoving, videoOn, moving]);

  // ---- manifest
  useEffect(() => {
    let alive = true;
    fetch(MANIFEST_URL)
      .then(r => (r.ok ? r.json() : null))
      .then(j => { if (alive && isClimbManifest(j)) { live.current.manifest = j; setManifest(j); } })
      .catch(() => { /* no climb assets: the gradient stays */ });
    return () => { alive = false; };
  }, []);

  // ---- the player
  useEffect(() => {
    const L = live.current;
    const video = videoRef.current;
    const veil = veilRef.current;
    const m = manifest;
    L.reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;
    let raf = 0;
    let disposed = false;
    let playing = false;
    let cutting = false;
    let settling = false;                     // stopped, with the last fraction of a frame still to be corrected
    let stopTimer = 0;
    let restTarget = restUnits(L.target, m?.grid, MAX_UNITS);   // where the picture is going
    let targetTime = m ? timeOf(restTarget, m, MAX_UNITS) : 0;
    let leg = { pictureFrom: restTarget, trueFrom: L.shown };   // where the current move started
    let lastAdvance = performance.now();
    let lastTime = -1;
    const timers: number[] = [];
    const later = (fn: () => void, ms: number) => { timers.push(window.setTimeout(() => { if (!disposed) fn(); }, ms)); };

    const report = (units: number) => {
      const u = Math.min(MAX_UNITS, Math.max(0, units));
      if (u === L.shown) return;
      L.shown = u;
      L.onProgress(u);
    };

    /** put the still for a rest stop into the hidden slot and cross-fade to it */
    const showStill = (units: number) => {
      if (!m || m.stills.length === 0) return;
      const idx = stillIndex(units, m.stills);
      setStill(s => {
        const current = s.showB ? s.b : s.a;
        if (idx === current) return s;
        return s.showB ? { a: idx, b: s.b, showB: false } : { a: s.a, b: idx, showB: true };
      });
    };

    // -- stills mode: the number eases, the picture dissolves straight to the target's still
    const easeStep = (dt: number) => {
      const diff = L.target - L.shown;
      if (Math.abs(diff) < 0.05 || L.reduced) { report(L.target); return false; }
      report(L.shown + diff * Math.min(1, dt * Math.max(2.2, Math.abs(diff) / 260)));
      return true;
    };

    const toStills = () => {
      if (L.mode === 'stills') return;
      L.mode = 'stills';
      playing = false;
      cutting = false;
      settling = false;
      window.clearTimeout(stopTimer);
      video?.pause();
      if (veil) veil.style.opacity = '0';
      setVideoOn(false);
      setMoving(false);
      showStill(restTarget);
      kick();
    };

    // -- video mode
    const pictureNow = () => (video && m ? unitsOf(video.currentTime, m, MAX_UNITS) : restTarget);
    const restStill = () => sceneRef.current?.querySelector<HTMLImageElement>('.climb-still.on') ?? null;
    const arrive = () => {
      playing = false;
      report(L.target);
      setMoving(false);                       // lets the sharp still for this stop fade in over the paused frame
    };

    /** the paused frame is rarely the exact one: land on it, out of sight under the rest still when there is one */
    const settle = () => {
      if (!video || !settling || playing || cutting) return;
      settling = false;
      if (Math.abs(video.currentTime - targetTime) > 1e-3) video.currentTime = targetTime;
    };

    const stopAt = () => {
      if (!video || !playing) return;
      window.clearTimeout(stopTimer);
      video.pause();
      video.playbackRate = 1;
      arrive();
      settling = true;
      const cover = restStill();
      if (cover && cover.complete && cover.naturalWidth > 0) later(settle, STILL_FADE_MS + 60);
      else settle();
    };

    let playFromTime = 0;
    let playBaseRate = 1;

    const startPlay = (rate: number) => {
      if (!video) return;
      playing = true;
      settling = false;
      lastAdvance = performance.now();
      playFromTime = video.currentTime;
      playBaseRate = rate;
      video.playbackRate = playbackRateAt(0, rate);
      // Animation frames stop the video to the frame. Where the browser is rationing them (a window that is
      // covered, a throttled tab) this timer still stops it close, and settle() hides the difference.
      window.clearTimeout(stopTimer);
      stopTimer = window.setTimeout(() => { if (!disposed && playing && video.currentTime >= targetTime - 0.05) stopAt(); },
        Math.max(0, ((targetTime - video.currentTime) / rate) * 1000 + 200));
      const p = video.play();
      if (p && typeof p.catch === 'function') {
        p.catch(() => {                       // autoplay refused: this browser gets cuts instead of motion
          if (disposed || !playing) return;
          playing = false;
          cut(targetTime, null);
        });
      }
    };

    const cut = (to: number, thenRate: number | null) => {
      if (!video || !m) return;
      cutting = true;
      playing = false;
      settling = false;
      window.clearTimeout(stopTimer);
      video.pause();
      if (veil) veil.style.opacity = '1';
      later(() => {
        if (L.mode !== 'video') return;
        let landed = false;
        const done = () => {
          video.removeEventListener('seeked', done);
          if (disposed || landed || !cutting) return;
          landed = true;
          cutting = false;
          if (veil) veil.style.opacity = '0';
          if (thenRate !== null) {
            leg = { pictureFrom: unitsOf(to, m, MAX_UNITS), trueFrom: carried(unitsOf(to, m, MAX_UNITS), leg.pictureFrom, restTarget, leg.trueFrom, L.target) };
            report(leg.trueFrom);
            startPlay(thenRate);
          } else if (Math.abs(to - targetTime) < 0.5 / m.fps) {
            arrive();
          }                                   // else the target moved during the cut: the frame loop re-plans
        };
        video.addEventListener('seeked', done);
        video.currentTime = to;
        later(done, 2500);                    // a seek that never reports back must not leave the veil up
      }, VEIL_MS);
    };

    const go = (mv: Move) => {
      if (mv.kind === 'stay') { arrive(); return; }
      setMoving(true);
      if (mv.kind === 'play') startPlay(mv.rate);
      else if (mv.kind === 'cut') cut(mv.to, null);
      else cut(mv.to, mv.rate);
    };

    const retarget = () => {
      restTarget = restUnits(L.target, m?.grid, MAX_UNITS);
      showStill(restTarget);                  // preloads it; in video mode it stays hidden until the picture arrives
      if (L.mode !== 'video' || !video || !m) { kick(); return; }
      targetTime = timeOf(restTarget, m, MAX_UNITS);
      leg = { pictureFrom: pictureNow(), trueFrom: L.shown };
      if (cutting) { kick(); return; }        // the cut in progress re-plans when it lands
      settling = false;
      const mv = planMove(video.currentTime, targetTime, m.fps);
      if (playing && mv.kind === 'play') { video.playbackRate = Math.max(video.playbackRate, mv.rate); kick(); return; }
      go(mv);
      kick();
    };
    L.retarget = retarget;

    let prev = performance.now();
    const frame = (now: number) => {
      raf = 0;
      if (disposed) return;
      const dt = Math.min((now - prev) / 1000, 0.05);
      prev = now;
      let busy = sparks.length > 0 || L.celebration;
      if (L.mode === 'stills') {
        busy = easeStep(dt) || busy;
      } else if (video && m) {
        if (playing) {
          const t = video.currentTime;
          if (t !== lastTime) { lastTime = t; lastAdvance = now; }
          const span = Math.max(0.001, targetTime - playFromTime);
          const legProgress = (t - playFromTime) / span;
          video.playbackRate = playbackRateAt(legProgress, playBaseRate);
          const lead = (video.playbackRate * 1.2) / 60;          // stop a frame of screen time early, then land exactly
          if (t >= targetTime - lead) stopAt();
          else {
            report(carried(unitsOf(t, m, MAX_UNITS), leg.pictureFrom, restTarget, leg.trueFrom, L.target));
            if (now - lastAdvance > STALL_MS) toStills();
          }
        } else if (!cutting && !settling) {
          const mv = planMove(video.currentTime, targetTime, m.fps);   // a target that moved during a cut
          if (mv.kind !== 'stay') go(mv);
        }
        busy = busy || playing || cutting;
      }
      drawSparks(dt);
      if (busy) kick();
    };
    const kick = () => { if (!raf && !disposed) { prev = performance.now(); raf = requestAnimationFrame(frame); } };

    // -- gold sparks on a correct answer, drifting motes on the results screen
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d') ?? null;
    const sparks: Spark[] = [];
    let moteClock = 0;
    const fit = () => {
      if (!canvas) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(window.innerWidth * dpr);
      canvas.height = Math.round(window.innerHeight * dpr);
    };
    fit();
    window.addEventListener('resize', fit);
    const burst = (big: boolean) => {
      if (!canvas || L.reduced) return;
      const n = big ? 120 : 42;
      for (let i = 0; i < n; i++) {
        const a = -Math.PI / 2 + (Math.random() - 0.5) * (big ? 2.6 : 1.7);
        const v = (big ? 520 : 330) * (0.35 + Math.random() * 0.75);
        sparks.push({
          x: canvas.width * (0.5 + (Math.random() - 0.5) * 0.3), y: canvas.height * 0.86,
          vx: Math.cos(a) * v, vy: Math.sin(a) * v, g: 420, life: 0, ttl: 0.9 + Math.random() * (big ? 1.5 : 0.9),
          size: 1.2 + Math.random() * (big ? 2.6 : 1.8), hue: 38 + Math.random() * 14,
        });
      }
      kick();
    };
    L.burst = burst;
    const drawSparks = (dt: number) => {
      if (!canvas || !ctx) return;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (L.celebration && !L.reduced) {
        moteClock += dt;
        while (moteClock > 0.09 && sparks.length < 160) {
          moteClock -= 0.09;
          sparks.push({
            x: Math.random() * canvas.width, y: canvas.height * (0.55 + Math.random() * 0.5),
            vx: (Math.random() - 0.5) * 16, vy: -(22 + Math.random() * 46), g: 0, life: 0, ttl: 3 + Math.random() * 3,
            size: 0.9 + Math.random() * 1.6, hue: 40 + Math.random() * 12,
          });
        }
      }
      if (sparks.length === 0) return;
      const scale = canvas.width / Math.max(1, window.innerWidth);
      ctx.globalCompositeOperation = 'lighter';
      for (let i = sparks.length - 1; i >= 0; i--) {
        const s = sparks[i];
        s.life += dt;
        if (s.life >= s.ttl) { sparks.splice(i, 1); continue; }
        s.vy += s.g * dt;                                         // sparks fall back; motes keep rising
        s.vx *= 1 - 0.9 * dt;
        s.x += s.vx * dt * scale;
        s.y += s.vy * dt * scale;
        const k = 1 - s.life / s.ttl;
        ctx.fillStyle = `hsla(${s.hue}, 92%, ${58 + 22 * k}%, ${Math.min(1, k * 1.6) * 0.9})`;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.size * scale * (0.6 + 0.4 * k), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalCompositeOperation = 'source-over';
    };

    // -- bring the video up, or settle for stills
    const cleanup: (() => void)[] = [];
    L.mode = 'stills';
    setVideoOn(false);
    setMoving(false);
    showStill(restTarget);
    if (video && m && m.sources.length > 0 && !L.reduced && !saveData) {
      let primed = false;
      const onReady = () => {
        if (disposed || primed || L.mode === 'video') return;
        primed = true;
        const first = () => {
          video.removeEventListener('seeked', first);
          if (disposed || L.mode === 'video') return;
          L.mode = 'video';
          setVideoOn(true);
          retarget();                          // plays up from wherever the stills had got to
        };
        video.addEventListener('seeked', first);
        video.currentTime = timeOf(restUnits(L.shown, m.grid, MAX_UNITS), m, MAX_UNITS);
      };
      const onError = () => toStills();
      const onVisible = () => { if (!document.hidden) kick(); };
      // a background tab gets no animation frames, so nothing there would stop the video
      const onTime = () => { if (playing && video.currentTime >= targetTime) stopAt(); };
      video.addEventListener('loadedmetadata', onReady);     // enough to seek; some phones never report canplay unprompted
      video.addEventListener('canplay', onReady);
      video.addEventListener('error', onError);
      video.addEventListener('timeupdate', onTime);
      document.addEventListener('visibilitychange', onVisible);
      const lastSource = video.querySelector('source:last-of-type');
      lastSource?.addEventListener('error', onError);
      cleanup.push(() => {
        video.removeEventListener('loadedmetadata', onReady);
        video.removeEventListener('canplay', onReady);
        video.removeEventListener('error', onError);
        video.removeEventListener('timeupdate', onTime);
        document.removeEventListener('visibilitychange', onVisible);
        lastSource?.removeEventListener('error', onError);
      });
      video.load();
    }
    kick();

    return () => {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      timers.forEach(clearTimeout);
      window.clearTimeout(stopTimer);
      window.removeEventListener('resize', fit);
      cleanup.forEach(fn => fn());
      video?.pause();
      L.retarget = () => {};
      L.burst = () => {};
    };
  }, [manifest]);

  useEffect(() => { live.current.retarget(); }, [target, celebration]);

  const lastPulse = useRef(plungePulse);
  useEffect(() => {
    if (plungePulse === lastPulse.current) return;
    lastPulse.current = plungePulse;
    if (plungePoints > 0) live.current.burst(plungePoints >= 60);
  }, [plungePulse, plungePoints]);

  const stills = manifest?.stills ?? [];
  const cls = 'climb-scene' + (celebration ? ' celebrating' : '') + (videoOn && moving ? ' in-motion' : '');
  return (
    <div ref={sceneRef} className={cls} aria-hidden="true">
      <video ref={videoRef} className={'climb-video' + (videoOn ? ' on' : '')} muted playsInline preload="auto" disablePictureInPicture tabIndex={-1}>
        {manifest?.sources.map(s => <source key={s.src} src={s.src} type={s.type} />)}
      </video>
      {stills[still.a] && <img className={'climb-still' + (still.showB ? '' : ' on')} src={stills[still.a].src} alt="" draggable={false} />}
      {stills[still.b] && <img className={'climb-still' + (still.showB ? ' on' : '')} src={stills[still.b].src} alt="" draggable={false} />}
      <div ref={veilRef} className="climb-veil" />
      <div className="climb-grade" />
      <div key={plungePulse} className={'climb-flash' + (plungePoints >= 100 ? ' flash-gold' : '')} />
      <canvas ref={canvasRef} className="climb-sparks" />
    </div>
  );
}
