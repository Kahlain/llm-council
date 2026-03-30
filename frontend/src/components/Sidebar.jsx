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
          <img
            className="brand-logo"
            src="https://inocta.io/wp-content/uploads/2024/06/inocta-icon-secondary-full-color-rgb-4090px-w-72ppi.png"
            alt="Inocta"
          />
          <div className="brand-text">
            <div className="brand-name">Inocta</div>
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
            + New Conversation
          </button>
        </div>
      </div>

      <div className="conversation-list">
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
    </div>
  );
}
