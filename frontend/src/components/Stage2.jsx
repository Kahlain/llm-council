import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { getIconForModel, getModelShortName } from '../utils/modelUi';
import './Stage2.css';

// Escape any regex metacharacters in a literal string so it can be used safely
// inside a RegExp.
function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function deAnonymizeText(text, labelToModel) {
  if (!labelToModel || typeof text !== 'string') return text || '';

  // Replace longer labels first so "Response A" can't partially match inside a
  // hypothetical "Response AB" (future-proofing past 9 responses). Escape the
  // label and anchor with a word boundary so we only rename the exact label,
  // never a coincidental "Response A" inside the model's own prose mid-word.
  const entries = Object.entries(labelToModel).sort(
    (a, b) => b[0].length - a[0].length
  );

  let result = text;
  entries.forEach(([label, model]) => {
    const modelShortName = model.split('/')[1] || model;
    const pattern = new RegExp(`${escapeRegExp(label)}\\b`, 'g');
    result = result.replace(pattern, `**${modelShortName}**`);
  });
  return result;
}

function labelToName(label, labelToModel) {
  const m = labelToModel && labelToModel[label];
  return m ? getModelShortName(m) : label;
}

export default function Stage2({ rankings, labelToModel, aggregateRankings }) {
  // Which member evaluations are expanded (progressive disclosure). Collapsed
  // by default: the board's DECISION (the table) is visible; the REASONING is
  // one click away.
  const [openIdx, setOpenIdx] = useState(null);

  if (!rankings || rankings.length === 0) {
    return null;
  }

  const toggle = (i) => setOpenIdx((prev) => (prev === i ? null : i));

  // Worst avg rank sets the bar scale so the teal rank bar is proportional.
  const maxAvg = aggregateRankings && aggregateRankings.length
    ? Math.max(...aggregateRankings.map((a) => a.average_rank))
    : 1;

  return (
    <div className="stage stage2">
      <div className="stage-eyebrow">Stage 2 · Peer review</div>
      <h3 className="stage-title">The council ranked each other</h3>

      {/* VOTES — the board result, as a readiness table (the decision first). */}
      {aggregateRankings && aggregateRankings.length > 0 && (
        <div className="vote-table" role="table" aria-label="Aggregate rankings">
          <div className="vote-row vote-head" role="row">
            <span className="vote-rank">#</span>
            <span className="vote-member">Member</span>
            <span className="vote-bar-col">Standing</span>
            <span className="vote-score">Avg</span>
            <span className="vote-votes">Votes</span>
          </div>
          {aggregateRankings.map((agg, index) => {
            // Lower avg rank = better = fuller bar.
            const fill = maxAvg > 0 ? (1 - (agg.average_rank - 1) / (maxAvg || 1)) : 1;
            const width = Math.max(6, Math.min(100, fill * 100));
            return (
              <div className="vote-row" role="row" key={agg.model}>
                <span className="vote-rank">{index + 1}</span>
                <span className="vote-member">
                  {getIconForModel(agg.model) && (
                    <img className="model-icon" src={getIconForModel(agg.model)} alt="" />
                  )}
                  <span className="vote-member-name">{getModelShortName(agg.model)}</span>
                </span>
                <span className="vote-bar-col">
                  <span className="vote-bar-track">
                    <span className="vote-bar-fill" style={{ width: `${width}%` }} />
                  </span>
                </span>
                <span className="vote-score">{agg.average_rank.toFixed(2)}</span>
                <span className="vote-votes">{agg.rankings_count}</span>
              </div>
            );
          })}
        </div>
      )}

      {/* REASONING — collapsible member cards (the tab-wall, replaced). */}
      <div className="eval-label">Individual evaluations</div>
      <p className="stage-description">
        Each member reviewed the responses anonymized (Response A, B, C). Names are
        de-anonymized below for readability. Click a member to read their full review.
      </p>

      <div className="eval-list">
        {rankings.map((rank, index) => {
          const isOpen = openIdx === index;
          const parsed = rank.parsed_ranking || [];
          return (
            <div className={`eval-card ${isOpen ? 'open' : ''}`} key={rank.model}>
              <button
                className="eval-head"
                type="button"
                onClick={() => toggle(index)}
                aria-expanded={isOpen}
              >
                <span className="eval-head-member">
                  {getIconForModel(rank.model) && (
                    <img className="model-icon" src={getIconForModel(rank.model)} alt="" />
                  )}
                  <span className="eval-member-name">{getModelShortName(rank.model)}</span>
                </span>
                {parsed.length > 0 ? (
                  <span className="eval-chips">
                    {parsed.map((label, i) => (
                      <span className="eval-chip" key={i}>
                        <span className="eval-chip-pos">{i + 1}</span>
                        {labelToName(label, labelToModel)}
                      </span>
                    ))}
                  </span>
                ) : (
                  <span className="eval-chips eval-chips-empty">ranking unparsed</span>
                )}
                <span className="eval-caret" aria-hidden>{isOpen ? '−' : '+'}</span>
              </button>

              {isOpen && (
                <div className="eval-body markdown-content">
                  <ReactMarkdown>
                    {deAnonymizeText(rank.ranking, labelToModel)}
                  </ReactMarkdown>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
