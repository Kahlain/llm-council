import { useMemo, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { getIconForModel, getModelShortName } from '../utils/modelUi';
import './Stage1.css';

export default function Stage1({ responses, expectedModels, errorsByModel }) {
  const [activeTab, setActiveTab] = useState(0);

  const models = expectedModels && expectedModels.length > 0
    ? expectedModels
    : (responses || []).map((r) => r.model);

  const responseByModel = useMemo(() => {
    const map = new Map();
    (responses || []).forEach((r) => map.set(r.model, r.response));
    return map;
  }, [responses]);

  const completedCount = models.filter((m) => responseByModel.has(m)).length;

  if (!models || models.length === 0) {
    return null;
  }

  return (
    <div className="stage stage1">
      <div className="stage-eyebrow">Stage 1 · Opinions</div>
      <h3 className="stage-title">Each member answered independently</h3>
      <div className="stage-subtitle">
        Collected: <strong>{completedCount}</strong> / <strong>{models.length}</strong> members
      </div>

      <div className="tabs">
        {models.map((model, index) => {
          const hasResponse = responseByModel.has(model);
          const hasError = Boolean(errorsByModel && errorsByModel[model]);
          return (
          <button
            key={model}
            className={`tab ${activeTab === index ? 'active' : ''} ${hasError ? 'error' : ''}`}
            onClick={() => hasResponse && setActiveTab(index)}
            disabled={!hasResponse}
            title={
              hasError
                ? `Failed: ${errorsByModel[model]}`
                : hasResponse
                  ? 'View response'
                  : 'Waiting for response...'
            }
          >
            {getIconForModel(model) && (
              <img
                className="model-icon"
                src={getIconForModel(model)}
                alt=""
              />
            )}
            <span className="tab-text">{getModelShortName(model)}</span>
            <span className={`tab-status ${hasResponse ? 'done' : hasError ? 'error' : 'pending'}`}>
              {hasResponse ? '✓' : hasError ? '!' : '…'}
            </span>
          </button>
        )})}
      </div>

      {models[activeTab] && responseByModel.has(models[activeTab]) && (
      <div className="tab-content">
        <div className="model-name">
          {getIconForModel(models[activeTab]) && (
            <img
              className="model-icon"
              src={getIconForModel(models[activeTab])}
              alt=""
            />
          )}
          <span>{models[activeTab]}</span>
        </div>
        <div className="response-text markdown-content">
          {(() => {
            const text = responseByModel.get(models[activeTab]);
            return text && String(text).trim() ? (
              <ReactMarkdown>{text}</ReactMarkdown>
            ) : (
              <em className="empty-response">This model returned an empty response.</em>
            );
          })()}
        </div>
      </div>
      )}
    </div>
  );
}
