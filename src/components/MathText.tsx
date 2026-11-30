import { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

interface Props {
  text: string;
  highlightTerm?: string;
  className?: string;
}

function renderKatex(tex: string, display: boolean): string {
  try {
    return katex.renderToString(tex, { throwOnError: false, displayMode: display });
  } catch {
    return tex;
  }
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

/**
 * Renders mixed text+LaTeX: $...$ inline, $$...$$ display, \(...\) inline, \[...\] display.
 * Highlights occurrences of highlightTerm (regex source) in plain-text segments only.
 */
export default function MathText({ text, highlightTerm, className }: Props) {
  const html = useMemo(() => {
    if (!text) return '';
    // tokenize into math vs plain segments
    const segments: { math: boolean; display: boolean; content: string }[] = [];
    const re = /(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\$[^$]+?\$|\\\([\s\S]+?\\\))/g;
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) segments.push({ math: false, display: false, content: text.slice(last, m.index) });
      const tok = m[0];
      let inner = tok;
      let display = false;
      if (tok.startsWith('$$')) { inner = tok.slice(2, -2); display = true; }
      else if (tok.startsWith('\\[')) { inner = tok.slice(2, -2); display = true; }
      else if (tok.startsWith('\\(')) { inner = tok.slice(2, -2); display = false; }
      else if (tok.startsWith('$')) { inner = tok.slice(1, -1); display = false; }
      segments.push({ math: true, display, content: inner });
      last = m.index + tok.length;
    }
    if (last < text.length) segments.push({ math: false, display: false, content: text.slice(last) });

    let hlRe: RegExp | null = null;
    if (highlightTerm) {
      try { hlRe = new RegExp('(' + highlightTerm + ')', 'gi'); } catch { hlRe = null; }
    }
    return segments.map(seg => {
      if (seg.math) return renderKatex(seg.content, seg.display);
      let esc = escapeHtml(seg.content);
      if (hlRe) esc = esc.replace(hlRe, '<mark>$1</mark>');
      return esc;
    }).join('');
  }, [text, highlightTerm]);

  return <span className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
