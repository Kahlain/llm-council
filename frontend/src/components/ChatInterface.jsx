import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import Stage1 from './Stage1';
import Stage2 from './Stage2';
import Stage3 from './Stage3';
import CollapsibleStage from './CollapsibleStage';
import {
  buildConversationMarkdown,
  downloadMarkdown,
  buildConversationJson,
  downloadJson,
} from '../utils/export';
import './ChatInterface.css';

export default function ChatInterface({
  conversation,
  onSendMessage,
  isLoading,
  onRenameConversation,
  onDeleteConversation,
  strictMode,
  onToggleStrictMode,
}) {
  const [input, setInput] = useState('');
  const [isRenaming, setIsRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');
  const [isExportMenuOpen, setIsExportMenuOpen] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [conversation]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (input.trim() && !isLoading) {
      onSendMessage(input);
      setInput('');
    }
  };

  const handleKeyDown = (e) => {
    // Submit on Enter (without Shift)
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  if (!conversation) {
    return (
      <div className="chat-interface">
        <div className="empty-state">
          <h2>Welcome to the inocta.io LLM Council</h2>
          <p>Create a new conversation to get started</p>
        </div>
      </div>
    );
  }

  const openRename = () => {
    setIsRenaming(true);
    setRenameDraft(conversation.title || 'New Conversation');
  };

  const cancelRename = () => {
    setIsRenaming(false);
    setRenameDraft('');
  };

  const submitRename = async () => {
    const next = (renameDraft || '').trim();
    if (!next) return;
    await onRenameConversation(conversation.id, next);
    cancelRename();
  };

  const makeFilename = () =>
    (conversation.title || 'conversation')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 60);

  const handleExportMarkdown = () => {
    const md = buildConversationMarkdown(conversation);
    downloadMarkdown(makeFilename(), md);
    setIsExportMenuOpen(false);
  };

  const handleExportJson = () => {
    const data = buildConversationJson(conversation);
    downloadJson(makeFilename(), data);
    setIsExportMenuOpen(false);
  };

  return (
    <div className="chat-interface">
      {/* Main-panel controls (requested): rename + delete for the selected conversation */}
      <div className="conversation-toolbar">
        <div className="conversation-toolbar-left">
          <div className="conversation-toolbar-title">
            {conversation.title || 'New Conversation'}
          </div>
        </div>
        <div className="conversation-toolbar-right">
          <div className="export-menu">
            <button
              className="toolbar-btn"
              type="button"
              onClick={() => setIsExportMenuOpen((v) => !v)}
              aria-expanded={isExportMenuOpen}
              aria-haspopup="menu"
            >
              Export ▾
            </button>
            {isExportMenuOpen && (
              <div className="export-dropdown" role="menu">
                <button className="export-item" type="button" onClick={handleExportMarkdown}>
                  Export Markdown (.md)
                </button>
                <button className="export-item" type="button" onClick={handleExportJson}>
                  Export JSON (.json)
                </button>
              </div>
            )}
          </div>
          <label
            className="strict-toggle"
            title="Clean mode removes links/citations and tries to enforce clean, copy-friendly formatting."
          >
            <input
              type="checkbox"
              checked={Boolean(strictMode)}
              onChange={onToggleStrictMode}
            />
            <span>Clean</span>
          </label>
          {isRenaming ? (
            <>
              <input
                className="toolbar-input"
                value={renameDraft}
                onChange={(e) => setRenameDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') submitRename();
                  if (e.key === 'Escape') cancelRename();
                }}
                aria-label="Rename conversation"
              />
              <button
                className="toolbar-btn"
                type="button"
                onClick={submitRename}
                disabled={!renameDraft.trim()}
              >
                Save
              </button>
              <button className="toolbar-btn" type="button" onClick={cancelRename}>
                Cancel
              </button>
            </>
          ) : (
            <>
              <button className="toolbar-btn" type="button" onClick={openRename}>
                Rename
              </button>
              <button
                className="toolbar-btn danger"
                type="button"
                onClick={() => onDeleteConversation(conversation.id)}
              >
                Delete
              </button>
            </>
          )}
        </div>
      </div>

      <div className="messages-container">
        {conversation.messages.length === 0 ? (
          <div className="empty-state">
            <h2>Start a conversation</h2>
            <p>Ask a question to consult the LLM Council</p>
          </div>
        ) : (
          conversation.messages.map((msg, index) => (
            <div key={index} className="message-group">
              {msg.role === 'user' ? (
                <div className="user-message">
                  <div className="message-label">You</div>
                  <div className="message-content">
                    <div className="markdown-content">
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="assistant-message">
                  <div className="message-label">LLM Council</div>

                  {/* Stage 1 — collapsed by default (supporting detail). */}
                  {msg.loading?.stage1 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Stage 1: Gathering first opinions from each model...</span>
                    </div>
                  )}
                  {(msg.stage1_expected_models || msg.stage1) && (
                    <CollapsibleStage
                      label="Stage 1 · Opinions"
                      summary={`${(msg.stage1 || []).length} member response${(msg.stage1 || []).length === 1 ? '' : 's'}`}
                      defaultOpen={false}
                    >
                      <Stage1
                        responses={msg.stage1 || []}
                        expectedModels={msg.stage1_expected_models || null}
                        errorsByModel={msg.stage1_errors || null}
                      />
                    </CollapsibleStage>
                  )}

                  {/* Stage 2 — collapsed by default (supporting detail). */}
                  {msg.loading?.stage2 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Stage 2: Models are reviewing and ranking each other...</span>
                    </div>
                  )}
                  {msg.stage2 && (
                    <CollapsibleStage
                      label="Stage 2 · Peer review"
                      summary="rankings + evaluations"
                      defaultOpen={false}
                    >
                      <Stage2
                        rankings={msg.stage2}
                        labelToModel={msg.metadata?.label_to_model}
                        aggregateRankings={msg.metadata?.aggregate_rankings}
                      />
                    </CollapsibleStage>
                  )}

                  {/* Stage 3 — the Chair's answer, open by default (the thing to read). */}
                  {msg.loading?.stage3 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Stage 3: Chairman is writing the final answer...</span>
                    </div>
                  )}
                  {msg.stage3 && (
                    <CollapsibleStage
                      label="Stage 3 · Final answer"
                      defaultOpen={true}
                    >
                      <Stage3 finalResponse={msg.stage3} />
                    </CollapsibleStage>
                  )}
                </div>
              )}
            </div>
          ))
        )}

        {isLoading && (
          <div className="loading-indicator">
            <div className="spinner"></div>
            <span>Consulting the council...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Important: keep the input visible even after the first message.
          The previous code only rendered the input when there were 0 messages,
          which made the app unusable after you sent the first prompt. */}
      <form className="input-form" onSubmit={handleSubmit}>
        <textarea
          className="message-input"
          placeholder="Ask your question... (Shift+Enter for new line, Enter to send)"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
          rows={3}
        />
        <button
          type="submit"
          className="send-button"
          disabled={!input.trim() || isLoading}
        >
          Send
        </button>
      </form>
    </div>
  );
}
