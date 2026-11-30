/**
 * Theme configuration for the climb: Mount Olympus, measured in MOHS.
 * ALL theme-specific data lives here.
 */

/** which way the ruler runs as progress increases: +1 = upward (ascent) */
export const DIRECTION: 1 | -1 = 1;

/** label for progress units */
export const UNIT_LABEL = 'MOHS';
/** maximum progress units (700 points * 10 units per point) */
export const MAX_UNITS = 7000;
/** MOHS conversion: 140 internal units per 1 MOHS; max 50 */
export const UNITS_PER_MOHS = 140;
export const MAX_MOHS = 50;

export function toMohs(units: number): number {
  return units / UNITS_PER_MOHS;
}

export function formatProgress(units: number): string {
  return `${toMohs(units).toFixed(1)} ${UNIT_LABEL}`;
}

export function formatUnitsShort(units: number): string {
  return `${toMohs(units).toFixed(1)}M`;
}

/** gain for a single answer, scaled exactly like DivePlay progress */
export function formatGain(points: number, maxScore: number): string {
  if (points <= 0 || maxScore <= 0) return '';
  const units = (points / maxScore) * MAX_UNITS;
  return `+${toMohs(units).toFixed(1)}M`;
}

export interface ZoneStop { minUnits: number; name: string }
export const ZONES: ZoneStop[] = [
  { minUnits: 6300, name: 'Summit of Olympus' },
  { minUnits: 4900, name: 'Among the Stars' },
  { minUnits: 3500, name: 'High Crags' },
  { minUnits: 2100, name: 'Cloud Sea' },
  { minUnits: 700, name: 'The Marble Stair' },
  { minUnits: 0, name: 'Foothills' },
];

export function zoneName(units: number): string {
  for (const z of ZONES) if (units >= z.minUnits) return z.name;
  return ZONES[ZONES.length - 1].name;
}

export interface Landmark { units: number; mohs: number; label: string }
export const LANDMARKS: Landmark[] = [
  { units: 0, mohs: 0, label: 'Sub-IMO' },
  { units: 700, mohs: 5, label: 'Very easy' },
  { units: 1400, mohs: 10, label: 'Easy' },
  { units: 2100, mohs: 15, label: 'Somewhat easy' },
  { units: 2800, mohs: 20, label: 'Medium-easy' },
  { units: 3500, mohs: 25, label: 'Medium' },
  { units: 4200, mohs: 30, label: 'Medium-hard' },
  { units: 4900, mohs: 35, label: 'Tough' },
  { units: 5600, mohs: 40, label: 'Hard' },
  { units: 6300, mohs: 45, label: 'Super hard' },
  { units: 7000, mohs: 50, label: 'Brutal' },
];

/** user-facing journey copy */
export const COPY = {
  startButton: 'Begin Ascent',
  replayButton: 'Replay Today',
  nextButton: 'Climb On',
  finishButton: 'See Results',
  hudProgressLabel: 'MOHS',
  homeTitle: 'How high does your olympiad lore climb?',
  homeSubtitle: 'Seven prompts, 25 seconds each. A Trivial answer barely leaves the foothills. A Special Prize answer climbs 7 MOHS toward the summit.',
  dailyLabel: 'Daily Ascent',
  classicLabel: 'Classic Ascent',
  randomLabel: 'Random Ascent',
} as const;
