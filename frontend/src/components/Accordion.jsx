import { useState } from 'react';
import './Accordion.css';

/**
 * A single accordion section — closed by default, opens on click.
 * Used to collapse the ruling into: exec summary / chair / voting / answers,
 * so the reader opens only what they want to dig into.
 */
export default function Accordion({ title, subtitle, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className={`accordion ${open ? 'open' : ''}`}>
      <button className="accordion-head" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        <span className="accordion-caret">{open ? '–' : '+'}</span>
        <span className="accordion-title">{title}</span>
        {subtitle && <span className="accordion-subtitle">{subtitle}</span>}
      </button>
      {open && <div className="accordion-body">{children}</div>}
    </div>
  );
}
