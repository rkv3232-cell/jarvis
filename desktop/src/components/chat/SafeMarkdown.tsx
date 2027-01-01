import React, { useState } from 'react';

interface SafeMarkdownProps {
  text: string;
}

const SAFE_URL_RE = /^(https?:\/\/|mailto:)/i;
const INLINE_TOKEN_RE = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[[^\]]+\]\([^)]+\))/g;
const CODE_TOKEN_RE = /(#[^\n]*|\/\/[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:def|class|return|import|from|if|elif|else|for|while|in|is|not|and|or|try|except|finally|with|as|True|False|None|const|let|var|function|async|await|export|interface|type|new)\b|\b\d+(?:\.\d+)?\b)/g;

export function sanitizeLinkUrl(raw: string): string | null {
  const trimmed = (raw || '').trim();
  if (!SAFE_URL_RE.test(trimmed)) return null;
  return trimmed;
}

function renderHighlightedCode(code: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  let last = 0;
  CODE_TOKEN_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  let k = 0;
  while ((m = CODE_TOKEN_RE.exec(code)) !== null) {
    if (m.index > last) parts.push(code.slice(last, m.index));
    const tok = m[0];
    let cls = 'tok-kw';
    if (tok.startsWith('#') || tok.startsWith('//')) cls = 'tok-cm';
    else if (tok.startsWith('"') || tok.startsWith("'")) cls = 'tok-str';
    else if (/^\d/.test(tok)) cls = 'tok-num';
    parts.push(<span key={k++} className={cls}>{tok}</span>);
    last = m.index + tok.length;
  }
  if (last < code.length) parts.push(code.slice(last));
  return parts;
}

const CodeBlock: React.FC<{ lang: string; code: string }> = ({ lang, code }) => {
  const [copied, setCopied] = useState(false);
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    } catch {
      // clipboard blocked
    }
  };
  return (
    <div className="md-code-block" data-testid="md-code-block">
      <div className="md-code-header">
        <span className="mono">{lang || 'code'}</span>
        <button type="button" className="btn btn-xs" data-testid="md-copy-code-btn" onClick={() => void handleCopy()}>
          {copied ? 'Copied' : 'Copy Code'}
        </button>
      </div>
      <pre className="md-pre"><code>{renderHighlightedCode(code)}</code></pre>
    </div>
  );
};

function renderInline(line: string, keyPrefix: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let last = 0;
  let idx = 0;
  INLINE_TOKEN_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = INLINE_TOKEN_RE.exec(line)) !== null) {
    if (m.index > last) nodes.push(line.slice(last, m.index));
    const tok = m[0];
    const key = `${keyPrefix}-${idx++}`;
    if (tok.startsWith('**') && tok.endsWith('**')) {
      nodes.push(<strong key={key}>{tok.slice(2, -2)}</strong>);
    } else if (tok.startsWith('*') && tok.endsWith('*')) {
      nodes.push(<em key={key}>{tok.slice(1, -1)}</em>);
    } else if (tok.startsWith('`') && tok.endsWith('`')) {
      nodes.push(<code key={key} className="md-inline-code">{tok.slice(1, -1)}</code>);
    } else if (tok.startsWith('[')) {
      const sep = tok.indexOf('](');
      if (sep > 0) {
        const label = tok.slice(1, sep);
        const url = tok.slice(sep + 2, -1);
        const safe = sanitizeLinkUrl(url);
        if (safe) {
          nodes.push(
            <a key={key} href={safe} target="_blank" rel="noopener noreferrer" className="md-link" data-testid="md-safe-link">
              {label}
            </a>,
          );
        } else {
          // Block unsafe schemes (javascript:, data:, file:) — render plain label only!
          nodes.push(<span key={key} className="md-blocked-link" title="Unsafe link blocked">{label}</span>);
        }
      } else {
        nodes.push(tok);
      }
    }
    last = m.index + tok.length;
  }
  if (last < line.length) nodes.push(line.slice(last));
  return nodes;
}

/**
 * Zero-dependency, XSS-proof React Markdown renderer (v0.9.0).
 * - NEVER uses dangerouslySetInnerHTML or executes raw HTML tags.
 * - Handles partial/unclosed fenced code blocks cleanly during live SSE streaming.
 */
export const SafeMarkdown: React.FC<SafeMarkdownProps> = ({ text }) => {
  const lines = (text || '').replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // 1. Fenced code block (gracefully handles unclosed fence while streaming!)
    if (line.trim().startsWith('```')) {
      const lang = line.trim().slice(3).trim().split(/\s+/)[0] || '';
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length && lines[i].trim().startsWith('```')) i += 1;
      blocks.push(<CodeBlock key={`code-${i}`} lang={lang} code={codeLines.join('\n')} />);
      continue;
    }

    // 2. Empty line
    if (!line.trim()) {
      i += 1;
      continue;
    }

    // 3. Heading
    const hm = line.match(/^(#{1,3})\s+(.*)$/);
    if (hm) {
      const lvl = hm[1].length;
      const cls = `md-h md-h${lvl}`;
      blocks.push(<div key={`h-${i}`} className={cls}>{renderInline(hm[2], `h${i}`)}</div>);
      i += 1;
      continue;
    }

    // 4. Markdown Table (header | sep | rows)
    if (line.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:\-|]+\|[\s:\-|]*$/.test(lines[i + 1])) {
      const splitRow = (r: string) => r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());
      const headers = splitRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(splitRow(lines[i]));
        i += 1;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="md-table-wrap">
          <table className="md-table">
            <thead>
              <tr>{headers.map((h, ci) => <th key={ci}>{renderInline(h, `th${i}-${ci}`)}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={ri}>{r.map((cell, ci) => <td key={ci}>{renderInline(cell, `td${i}-${ri}-${ci}`)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }

    // 5. Bullet list
    if (/^\s*[-*•]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*•]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="md-list">
          {items.map((it, li) => <li key={li}>{renderInline(it, `ul${i}-${li}`)}</li>)}
        </ul>,
      );
      continue;
    }

    // 6. Numbered list
    if (/^\s*\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="md-list md-ol">
          {items.map((it, li) => <li key={li}>{renderInline(it, `ol${i}-${li}`)}</li>)}
        </ol>,
      );
      continue;
    }

    // 7. Paragraph
    const para: string[] = [line];
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('```') &&
      !/^(#{1,3})\s+/.test(lines[i]) &&
      !/^\s*[-*•]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i])
    ) {
      para.push(lines[i]);
      i += 1;
    }
    blocks.push(
      <p key={`p-${i}`} className="md-p">
        {para.map((pl, pi) => (
          <React.Fragment key={pi}>
            {pi > 0 && <br />}
            {renderInline(pl, `p${i}-${pi}`)}
          </React.Fragment>
        ))}
      </p>,
    );
  }

  return <div className="md-body">{blocks}</div>;
};
