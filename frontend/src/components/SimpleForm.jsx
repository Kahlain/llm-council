import { useState } from 'react';
import Modal from './Modal';

/**
 * A small single-field modal form. Used for the short inputs (agenda title,
 * topic title, the addressed-action). `multiline` gives a textarea (for the
 * addressed note, which can be a paragraph). `kindSelector` adds the
 * monthly/adhoc segmented control (for a new agenda).
 */
export default function SimpleForm({
  title,
  label,
  hint,
  placeholder,
  multiline = false,
  kindSelector = false,
  submitLabel = 'Save',
  onSubmit,
  onClose,
}) {
  const [value, setValue] = useState('');
  const [kind, setKind] = useState('adhoc');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async () => {
    if (!value.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit(kindSelector ? { value: value.trim(), kind } : value.trim());
      onClose();
    } catch (e) {
      setSubmitting(false);
    }
  };

  return (
    <Modal title={title} onClose={onClose}>
      {kindSelector && (
        <div className="field">
          <label>Type</label>
          <div className="segmented">
            <button className={kind === 'monthly' ? 'on' : ''} onClick={() => setKind('monthly')}>
              Monthly review
            </button>
            <button className={kind === 'adhoc' ? 'on' : ''} onClick={() => setKind('adhoc')}>
              Ad-hoc question
            </button>
          </div>
        </div>
      )}
      <div className="field">
        <label>{label} {hint && <span className="hint">{hint}</span>}</label>
        {multiline ? (
          <textarea
            className="small"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder={placeholder}
            autoFocus
          />
        ) : (
          <input
            type="text"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder={placeholder}
            autoFocus
            onKeyDown={(e) => { if (e.key === 'Enter') handleSubmit(); }}
          />
        )}
      </div>
      <div className="modal-actions">
        <button className="btn-ghost" onClick={onClose} disabled={submitting}>Cancel</button>
        <button className="btn-primary" onClick={handleSubmit} disabled={!value.trim() || submitting}>
          {submitting ? 'Saving…' : submitLabel}
        </button>
      </div>
    </Modal>
  );
}
