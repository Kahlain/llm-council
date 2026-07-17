import { useState } from 'react';
import './CollapsibleStage.css';

/**
 * Wraps a deliberation stage in a collapse/expand section so a long answer
 * isn't a single wall of text. The header stays visible; the body toggles.
 *
 * Props:
 *   label       – stage name shown in the header (e.g. "Stage 1 · Opinions")
 *   summary     – optional one-line hint shown on the header (e.g. "5 / 5 members")
 *   defaultOpen – whether the section starts expanded
 */
export default function CollapsibleStage({ label, summary, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={`collapse-stage ${open ? 'open' : ''}`}>
      <button
        className="collapse-stage-head"
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <span className="collapse-stage-label">{label}</span>
        {summary && <span className="collapse-stage-summary">{summary}</span>}
        <span className="collapse-stage-caret" aria-hidden>{open ? '−' : '+'}</span>
      </button>
      {open && <div className="collapse-stage-body">{children}</div>}
    </div>
  );
}
