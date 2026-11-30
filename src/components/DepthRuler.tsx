import { medalBand } from '../engine/types';
import { DIRECTION, LANDMARKS, MAX_UNITS, formatProgress, formatUnitsShort, zoneName } from '../theme/world';

interface Props {
  depth: number;
}

export default function DepthRuler({ depth }: Props) {
  const span = 2200;
  const half = span / 2;
  const lo = Math.max(-100, Math.min(MAX_UNITS - span, depth - half));
  const hi = lo + span;

  const majors: number[] = [];
  for (let m = 0; m <= MAX_UNITS; m += 700) if (m >= lo && m <= hi) majors.push(m);
  const minors: number[] = [];
  for (let m = 0; m <= MAX_UNITS; m += 140) if (m >= lo && m <= hi && m % 700 !== 0) minors.push(m);
  const landmarks = LANDMARKS.filter(l => l.units >= lo - 50 && l.units <= hi + 50);
  // with DIRECTION=+1 (ascent), higher units sit higher on screen
  const pct = (m: number) => {
    const frac = (m - lo) / span;
    return DIRECTION > 0 ? frac * 100 : (1 - frac) * 100;
  };
  const zone = zoneName(depth);
  const medal = medalBand(Math.round((depth / MAX_UNITS) * 700));

  return (
    <>
      <div className="depth-ruler" aria-hidden="true">
        <div className="ruler-track" />
        {minors.map(m => (
          <div key={m} className="ruler-tick minor" style={{ top: pct(m) + '%' }} />
        ))}
        {majors.map(m => (
          <div key={m} className="ruler-tick major" style={{ top: pct(m) + '%' }}>
            <span className="ruler-tick-label">{m / 140}M</span>
          </div>
        ))}
        {landmarks.map(l => (
          <div key={l.units} className="ruler-landmark" style={{ top: pct(l.units) + '%' }}>
            {l.mohs}M · {l.label}
          </div>
        ))}
        <div className="ruler-cursor" style={{ top: pct(Math.min(MAX_UNITS, Math.max(0, depth))) + '%' }}>
          <span className="ruler-cursor-depth">{formatUnitsShort(depth)}</span>
        </div>
      </div>
      <div className="zone-indicator" aria-hidden="true">
        <span className="zone-name">{zone}</span>
        <span className="zone-depth">{formatProgress(depth)} · {medal}</span>
      </div>
    </>
  );
}
