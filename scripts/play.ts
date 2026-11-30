/**
 * Command-line version of the game, using the real matcher. For play-testing by agents.
 *
 *   play.ts list                                  every prompt: id, title, scope note
 *   play.ts try <prompt-id> "<answer>" [--as who]  submit one answer; prints accepted / close / rejected
 *
 * Every attempt is appended to data/bank/playtests/<who>.jsonl.
 */
import { appendFileSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { matchAnswer } from '../src/engine/matcher';
import { TIER_META } from '../src/engine/types';
import type { ProblemLookup, Prompt } from '../src/engine/types';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const prompts: Prompt[] = JSON.parse(readFileSync(join(root, 'public/data/prompts.json'), 'utf-8'));
const lookup: ProblemLookup = JSON.parse(readFileSync(join(root, 'public/data/problem_lookup.json'), 'utf-8'));

const args = process.argv.slice(2);
const asAt = args.indexOf('--as');
const who = asAt >= 0 ? (args[asAt + 1] ?? 'anon').replace(/[^a-zA-Z0-9_-]/g, '') || 'anon' : 'anon';
if (asAt >= 0) args.splice(asAt, 2);
const [cmd, pid, ...rest] = args;

if (cmd === 'list') {
  for (const p of prompts) console.log(`${p.id}\n    ${p.title}\n    ${p.scopeNote}  (${p.placeholder})`);
} else if (cmd === 'try' && pid && rest.length) {
  const prompt = prompts.find(p => p.id === pid);
  if (!prompt) {
    console.log(`No prompt with id "${pid}". Run: list`);
    process.exit(2);
  }
  const input = rest.join(' ');
  const r = matchAnswer(prompt, input, lookup);
  const rec: Record<string, unknown> = { ts: new Date().toISOString(), who, prompt: pid, input, status: r.status };
  if (r.status === 'accepted') {
    const m = TIER_META[r.entry.tier];
    rec.canonical = r.entry.canonical;
    rec.tier = r.entry.tier;
    rec.kind = r.matchKind;
    console.log(`ACCEPTED: ${r.entry.canonical}  [${m.label}, +${m.points}]${r.matchKind === 'typo' ? '  (spelling corrected)' : ''}`);
    if (r.entry.detail) console.log(`    ${r.entry.detail}`);
  } else {
    rec.hint = r.hint;
    console.log(`${r.status === 'close' ? 'CLOSE' : 'REJECTED'}: ${r.hint}`);
  }
  mkdirSync(join(root, 'data/bank/playtests'), { recursive: true });
  appendFileSync(join(root, `data/bank/playtests/${who}.jsonl`), JSON.stringify(rec) + '\n');
} else {
  console.log('usage: play.ts list | play.ts try <prompt-id> "<answer>" [--as <name>]');
  process.exit(2);
}
