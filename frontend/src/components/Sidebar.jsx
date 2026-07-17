import { useState, useEffect } from 'react';
import './Sidebar.css';

export default function Sidebar({
  conversations,
  currentConversationId,
  onSelectConversation,
  onNewConversation,
  onShowHelp,
  activeView,
}) {
  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-brand">
          <div className="brand-lockup-chip">
            <span className="brand-octa" role="img" aria-label="inocta.io" />
          </div>
          <div className="brand-text">
            <div className="brand-name">inocta.io</div>
            <div className="brand-subtitle">LLM Council</div>
          </div>
        </div>
        <div className="sidebar-actions">
          <button
            className={`help-btn ${activeView === 'help' ? 'active' : ''}`}
            onClick={onShowHelp}
            type="button"
          >
            Help
          </button>
          <button className="new-conversation-btn" onClick={onNewConversation} type="button">
            + New
          </button>
        </div>
      </div>

      <div className="conversation-list">
        <div className="conversation-list-label">Sessions</div>
        {conversations.length === 0 ? (
          <div className="no-conversations">No conversations yet</div>
        ) : (
          conversations.map((conv) => (
            <div
              key={conv.id}
              className={`conversation-item ${
                conv.id === currentConversationId ? 'active' : ''
              }`}
            >
              <button
                className="conversation-main"
                type="button"
                onClick={() => onSelectConversation(conv.id)}
              >
                <div className="conversation-title">
                  {conv.title || 'New Conversation'}
                </div>
                <div className="conversation-meta">
                  {conv.message_count} messages
                </div>
              </button>
            </div>
          ))
        )}
      </div>

      <div className="sidebar-foot">
        <div className="sidebar-foot-name">LLM Council</div>
        <div className="sidebar-foot-meta">Structure It · deliberation console</div>
      </div>
    </div>
  );
}
