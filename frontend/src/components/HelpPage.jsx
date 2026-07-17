import { useEffect, useState } from 'react';
import './HelpPage.css';
import { api } from '../api';
import { getIconForModel, getModelShortName } from '../utils/modelUi';

/**
 * HelpPage
 * A simple, beginner-friendly explanation of what "LLM Council" does.
 *
 * We keep this as a normal component (no router dependency) so the project stays lightweight.
 */
export default function HelpPage() {
  const [modelsInfo, setModelsInfo] = useState(null);
  const [modelsError, setModelsError] = useState('');
  const [trashStatus, setTrashStatus] = useState('');

  useEffect(() => {
    let mounted = true;
    api
      .getModels()
      .then((data) => {
        if (mounted) setModelsInfo(data);
      })
      .catch((err) => {
        if (mounted) setModelsError(err?.message || 'Failed to load model list');
      });
    return () => {
      mounted = false;
    };
  }, []);

  const councilModels = modelsInfo?.council_models || [];
  const chairmanModel = modelsInfo?.chairman_model || '';

  return (
    <div className="help-page">
      <div className="help-card">
        <h2>Help: How the inocta.io LLM Council Works</h2>
        <p>
          LLM Council asks multiple AI models the same question, then has them
          review each other, and finally produces a single “best” final answer.
        </p>

        <h3>Your Council Members</h3>
        <p>
          These are the models currently configured on your backend. Each one
          answers your question in Stage 1, then critiques and ranks in Stage 2.
        </p>
        {modelsError ? (
          <p className="help-warn">
            Couldn’t load the live model list ({modelsError}). The app will still
            work, but this section may be empty.
          </p>
        ) : null}

        {chairmanModel ? (
          <div className="help-chairman">
            <div className="help-label">Chairman</div>
            <div className="help-model-row">
              {getIconForModel(chairmanModel) ? (
                <img className="help-model-icon" src={getIconForModel(chairmanModel)} alt="" />
              ) : null}
              <div className="help-model-text">
                <div className="help-model-name">
                  {getModelShortName(chairmanModel)}
                </div>
                <div className="help-model-id">{chairmanModel}</div>
              </div>
            </div>
            <p className="help-small">
              The Chairman writes the final synthesis in <strong>Stage 3</strong>.
            </p>
          </div>
        ) : null}

        {councilModels.length > 0 ? (
          <div className="help-model-list">
            {councilModels.map((m) => (
              <div className="help-model-row" key={m}>
                {getIconForModel(m) ? (
                  <img className="help-model-icon" src={getIconForModel(m)} alt="" />
                ) : null}
                <div className="help-model-text">
                  <div className="help-model-name">{getModelShortName(m)}</div>
                  <div className="help-model-id">{m}</div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="help-small">Loading model list…</p>
        )}

        <h3>Stage 1: Individual Responses</h3>
        <p>
          Your question is sent to each model separately. You can click the tabs
          to see each model’s raw answer.
        </p>

        <h3>Stage 2: Peer Rankings</h3>
        <p>
          Each model reads the other models’ answers (anonymized as Response A,
          B, C…). It then explains what is good/bad and provides a final ranking.
        </p>

        <h3>Stage 3: Chairman Final Answer</h3>
        <p>
          A designated “Chairman” model reads Stage 1 and Stage 2, then writes a
          single final response. This is the answer you typically want to copy
          and share.
        </p>

        <h3>Useful features</h3>
        <ul>
          <li>
            <strong>Rename / Delete conversations</strong>: Open a conversation,
            then use <strong>Rename</strong> / <strong>Delete</strong> in the top
            toolbar.
          </li>
          <li>
            <strong>Copy Markdown</strong>: In Stage 3, click <strong>Copy
            Markdown</strong> to copy the Chairman response (final answer + note)
            in Markdown format.
          </li>
          <li>
            <strong>Export conversation</strong>: Use <strong>Export</strong> to
            download the full conversation as <strong>Markdown (.md)</strong> or
            <strong> JSON (.json)</strong>.
          </li>
          <li>
            <strong>Clean mode</strong>: Turn on <strong>Clean</strong> in the top
            toolbar when you want a copy-friendly answer. Clean mode tries to:
            <ul>
              <li>Remove links/URLs and “Sources” sections</li>
              <li>Avoid citations</li>
              <li>Follow formatting instructions more strictly</li>
            </ul>
          </li>
          <li>
            <strong>Delete + Trash (Undo)</strong>: Deleting a conversation is now a
            <strong> soft delete</strong>. The conversation file is moved to
            <code>data/conversations/.trash/</code> so it can be restored.
            <ul>
              <li>
                After you click <strong>Delete</strong>, you’ll see an <strong>Undo</strong>{' '}
                button for ~10 seconds.
              </li>
              <li>
                To permanently purge trash, click <strong>Empty Trash</strong> below
                (or delete files inside <code>data/conversations/.trash/</code>).
              </li>
            </ul>
            <div className="help-trash-actions">
              <button
                className="help-trash-btn"
                type="button"
                onClick={async () => {
                  const ok = window.confirm(
                    'Empty trash? This permanently deletes all trashed conversations.'
                  );
                  if (!ok) return;
                  try {
                    const res = await api.emptyTrash();
                    setTrashStatus(`Trash emptied (${res.deleted_count} deleted).`);
                    setTimeout(() => setTrashStatus(''), 6000);
                  } catch (e) {
                    setTrashStatus(e?.message || 'Failed to empty trash');
                    setTimeout(() => setTrashStatus(''), 6000);
                  }
                }}
              >
                Empty Trash
              </button>
              {trashStatus ? <span className="help-trash-status">{trashStatus}</span> : null}
            </div>
          </li>
        </ul>

        <h3>Troubleshooting</h3>
        <ul>
          <li>
            If the app doesn’t start, ensure you’re using Node.js 20+ and your
            OpenRouter API key is set in the project’s <code>.env</code>.
          </li>
          <li>
            If responses are slow, that is normal: multiple models are being
            called, and Stage 2/3 depend on Stage 1 results.
          </li>
          <li>
            If you see “waiting” in Stage 1, the app is still collecting answers
            from each model. You can watch progress model-by-model.
          </li>
        </ul>
      </div>
    </div>
  );
}

