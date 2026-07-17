import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { getIconForModel, getModelShortName } from '../utils/modelUi';
import './Stage3.css';

export default function Stage3({ finalResponse }) {
  const [copyStatus, setCopyStatus] = useState('idle'); // 'idle' | 'copied' | 'error'

  if (!finalResponse) {
    return null;
  }

  const chairmanName = getModelShortName(finalResponse.model);

  const buildMarkdownToCopy = () => {
    // The chairman's Stage 3 response already includes the final answer + note.
    // We wrap it with a simple header so you can paste it into Markdown anywhere.
    const body = (finalResponse.response || '').trim();
    return `## Chairman: ${chairmanName}\n\n${body}\n`;
  };

  const handleCopyMarkdown = async () => {
    try {
      await navigator.clipboard.writeText(buildMarkdownToCopy());
      setCopyStatus('copied');
      window.setTimeout(() => setCopyStatus('idle'), 1500);
    } catch (e) {
      console.error('Failed to copy:', e);
      setCopyStatus('error');
      window.setTimeout(() => setCopyStatus('idle'), 2000);
    }
  };

  return (
    <div className="stage stage3">
      <div className="stage3-topline">
        <div>
          <div className="stage-eyebrow">Stage 3 · Resolution</div>
          <h3 className="stage-title">The Chair's final answer</h3>
        </div>
        <button className="copy-btn" type="button" onClick={handleCopyMarkdown}>
          {copyStatus === 'copied'
            ? 'Copied'
            : copyStatus === 'error'
              ? 'Copy failed'
              : 'Copy Markdown'}
        </button>
      </div>
      <div className="final-response">
        <div className="chairman-label">
          {getIconForModel(finalResponse.model) && (
            <img
              className="model-icon"
              src={getIconForModel(finalResponse.model)}
              alt=""
            />
          )}
          Chair · {chairmanName}
        </div>
        <div className="final-text markdown-content">
          <ReactMarkdown>{finalResponse.response}</ReactMarkdown>
        </div>
      </div>
    </div>
  );
}
