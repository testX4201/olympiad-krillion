import { useState } from 'react';
import { Bug, Check, Copy, Send, X } from 'lucide-react';
import {
  buildBugClipboardText,
  getOrCreateUserId,
  submitBugReport,
  type TelemetryContext,
} from '../engine/telemetry';

interface Props {
  context: TelemetryContext;
  onClose: () => void;
}

const CATEGORIES = [
  'Missing Answer / Alias',
  'Wrong Tier',
  'Autocorrect / Matcher',
  'Olympiad Party',
  'UI / Other',
];

export default function BugReportModal({ context, onClose }: Props) {
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState<{ bugId: string; savedRemotely: boolean; error?: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const uid = getOrCreateUserId();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim() || submitting) return;
    setSubmitting(true);
    const res = await submitBugReport({ category, message, context });
    setSubmitting(false);
    setDone(res);
  };

  const handleCopy = () => {
    if (!done) return;
    const text = buildBugClipboardText(done.bugId, category, message, context);
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="bug-backdrop" onClick={onClose}>
      <div className="card bug-modal" onClick={e => e.stopPropagation()} role="dialog" aria-label="Report a bug">
        <div className="bug-head">
          <div className="bug-title-row">
            <Bug size={16} />
            <h3>Report Bug / Missing Answer</h3>
          </div>
          <button className="btn-icon" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </div>

        <div className="bug-meta-strip">
          <span className="bug-id-chip">User ID: <strong>{uid}</strong></span>
          {context.promptId && <span className="bug-id-chip">Prompt: <strong>{context.promptId}</strong></span>}
        </div>

        {done ? (
          <div className="bug-done">
            <div className="bug-done-id">Tracking ID: <strong>{done.bugId}</strong></div>
            {done.savedRemotely ? (
              <p className="bug-done-msg">Saved to the Olympiad Krillion bug pipeline. Quote <strong>{done.bugId}</strong> in Discord if you want to follow up.</p>
            ) : (
              <p className="bug-done-msg">
                {done.error ? `${done.error} ` : 'Telemetry endpoint not configured yet — '}
                copy your stamped report below and paste it in Discord!
              </p>
            )}
            <div className="bug-actions">
              <button className="btn btn-outline btn-sm" onClick={handleCopy}>
                {copied ? <><Check size={13} /> Copied Report</> : <><Copy size={13} /> Copy Stamped Report</>}
              </button>
              <button className="btn btn-cyan btn-sm" onClick={onClose}>Done</button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <div className="bug-cats">
              {CATEGORIES.map(c => (
                <button
                  key={c}
                  type="button"
                  className={'bug-cat-pill' + (category === c ? ' active' : '')}
                  onClick={() => setCategory(c)}
                >
                  {c}
                </button>
              ))}
            </div>
            <textarea
              className="bug-textarea"
              rows={4}
              value={message}
              onChange={e => setMessage(e.target.value)}
              placeholder="What happened? (e.g. 'Typed Forgotten Coaxiality Lemma and it wasn't accepted' or 'UI broke on mobile')"
              maxLength={2000}
              required
            />
            <div className="bug-actions">
              <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Cancel</button>
              <button type="submit" className="btn btn-cyan btn-sm" disabled={submitting || !message.trim()}>
                <Send size={13} /> {submitting ? 'Sending…' : 'Submit Report'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
