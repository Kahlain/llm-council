import { useState } from 'react';
import Modal from './Modal';

/**
 * The prompt form — the real one. Big textarea for the prompt (board prompts are
 * large context blocks) + the 3 worth-it gate fields. Replaces the native
 * window.prompt popup chain.
 */
export default function PromptForm({ onSubmit, onClose }) {
  const [text, setText] = useState('');
  const [question, setQuestion] = useState('');
  const [ruledOut, setRuledOut] = useState('');
  const [willDo, setWillDo] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const canSubmit = text.trim() && question.trim() && ruledOut.trim() && willDo.trim();

  const handleSubmit = async () => {
    if (!canSubmit) {
      setError('The prompt and all three worth-it gate fields are required. The board is the top of the escalation ladder — every convene must be justified.');
      return;
    }
    setSubmitting(true);
    try {
      await onSubmit({
        text: text.trim(),
        justification: {
          question: question.trim(),
          cheaper_rung_ruled_out: ruledOut.trim(),
          what_ill_do: willDo.trim(),
        },
      });
      onClose();
    } catch (e) {
      setError(e.message || 'Failed to add prompt');
      setSubmitting(false);
    }
  };

  return (
    <Modal title="New board prompt" onClose={onClose} wide>
      <div className="field">
        <label>
          The prompt <span className="hint">the full question + context for the board (paste as much as you need)</span>
        </label>
        <textarea
          className="big"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="What do you want the board to weigh in on? Include the context they need — background, the decision at stake, constraints, links. This can be long."
          autoFocus
        />
      </div>

      <div className="field">
        <label>
          1 · The bounded question <span className="hint">worth-it gate — the specific, answerable question</span>
        </label>
        <textarea
          className="small"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Not 'thoughts on X' — a specific question the board can actually answer."
        />
      </div>

      <div className="field">
        <label>
          2 · Cheaper rung ruled out <span className="hint">why canon / NotebookLM / a peer can't answer this</span>
        </label>
        <textarea
          className="small"
          value={ruledOut}
          onChange={(e) => setRuledOut(e.target.value)}
          placeholder="The board is expensive. What cheaper source did you check, and why didn't it answer?"
        />
      </div>

      <div className="field">
        <label>
          3 · What you'll do with the answer <span className="hint">the action the advice will inform</span>
        </label>
        <textarea
          className="small"
          value={willDo}
          onChange={(e) => setWillDo(e.target.value)}
          placeholder="If you can't name the action, it isn't worth the board."
        />
      </div>

      {error && <div className="field-error">{error}</div>}

      <div className="modal-actions">
        <button className="btn-ghost" onClick={onClose} disabled={submitting}>Cancel</button>
        <button className="btn-primary" onClick={handleSubmit} disabled={!canSubmit || submitting}>
          {submitting ? 'Adding…' : 'Add prompt'}
        </button>
      </div>
    </Modal>
  );
}
