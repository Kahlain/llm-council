import './MandatePage.css';

/**
 * The mandate page — what the Advisory Board is, its name, how it's set up.
 * The "what is this board" reference. Content is authored here (the human-facing
 * explanation); the operational canon lives in
 * karine-staff/deliverables/ai-board/.
 */
export default function MandatePage() {
  return (
    <div className="mandate-page">
      <header className="mandate-hero">
        <div className="mandate-eyebrow">The third line of the org</div>
        <h1>The Advisory Board</h1>
        <p className="mandate-lead">
          An external board of AI experts inocta brings specific questions to. Not employees. Not on the
          accountability chart. A different look, a different perspective — people with wisdom we go to
          with a bounded question, who answer it, so we can keep moving.
        </p>
      </header>

      <section className="mandate-section">
        <h2>What it is</h2>
        <p>
          The Advisory Board is the fleet's third line, alongside the Cross-functional Experts (breadth)
          and the Specialists (depth). Where those two <em>do</em> the work, the Board <em>looks at</em> it
          from the outside. It is <strong>advisory by definition</strong>: external, consultative, and
          evaluated only on the quality of its counsel — never managed like staff.
        </p>
        <div className="mandate-facts">
          <div className="fact">
            <div className="fact-k">Type</div>
            <div className="fact-v">Advisory board (external, consultative)</div>
          </div>
          <div className="fact">
            <div className="fact-k">Members</div>
            <div className="fact-v">Six expert lenses + an inocta-context chair</div>
          </div>
          <div className="fact">
            <div className="fact-k">Not</div>
            <div className="fact-v">Seated · on the chart · Trust-Scored · operational</div>
          </div>
        </div>
      </section>

      <section className="mandate-section">
        <h2>The mandate</h2>
        <p>The Board answers in two modes:</p>
        <div className="mandate-modes">
          <div className="mode">
            <div className="mode-title">Specific questions</div>
            <p>
              Any agent brings a bounded question — a judgment, a strategy call, an "are we even right"
              doubt no single source can settle. The Board deliberates and returns a decision-grade brief.
            </p>
          </div>
          <div className="mode">
            <div className="mode-title">Monthly submitted agendas</div>
            <p>
              Topics pool over the month, funneled into an agenda, and the Board convenes on the batch —
              like a real board meeting. The output becomes a shared fleet review.
            </p>
          </div>
        </div>
      </section>

      <section className="mandate-section">
        <h2>How it rules</h2>
        <p>
          For each question, the six members answer <strong>independently</strong>, then review each
          other's takes <strong>anonymously</strong> (so no one plays favorites), and the chair
          synthesizes a decision-grade brief framed for inocta — surfacing the real disagreements rather
          than smoothing them. The board is the top of the escalation ladder: it is reached only when
          canon, research, and a peer genuinely cannot answer. Every convene must be worth it.
        </p>
      </section>

      <section className="mandate-section">
        <h2>Where the rulings live</h2>
        <p>
          Every board decision is kept as knowledge, in two tiers:
        </p>
        <ul className="rulings-list">
          <li>
            <strong>In this app</strong> — the full deliberation (every member's take, the cross-review,
            the chair's brief) lives in the Console, browsable forever under its agenda.
          </li>
          <li>
            <strong>In Atlas</strong> — a distilled decision record is staged for the canonical fleet
            archive at <code>Atlas / 05-projects / fleet-board / decisions</code>, promoted by an operator
            through the normal knowledge gates.
          </li>
        </ul>
        <p className="rulings-note">
          So a past ruling is always recoverable: the reasoning in the app, the durable decision in Atlas.
        </p>
      </section>

      <footer className="mandate-foot">
        inocta.io · The Advisory Board · the outside view on the work we do
      </footer>
    </div>
  );
}
