import { useState, useEffect, useRef } from 'react';
import Sidebar from './components/Sidebar';
import ChatInterface from './components/ChatInterface';
import HelpPage from './components/HelpPage';
import { api } from './api';
import './App.css';

function App() {
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [currentConversation, setCurrentConversation] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [activeView, setActiveView] = useState('chat'); // 'chat' | 'help'
  const [strictMode, setStrictMode] = useState(false);
  const [deletedToast, setDeletedToast] = useState(null); // { id, title }

  // Tracks the most recent conversation the user asked to view. A load response
  // is only applied if it still matches this — so a slow fetch for an
  // earlier-clicked conversation can never overwrite a newer selection (the
  // fetch/render race that made the panel show the wrong or stale conversation).
  const activeLoadId = useRef(null);

  // Load conversations on mount
  useEffect(() => {
    loadConversations();
  }, []);

  // Load conversation details when selected
  useEffect(() => {
    if (currentConversationId) {
      loadConversation(currentConversationId);
    } else {
      // No selection → clear the panel (e.g. after deleting the open one).
      activeLoadId.current = null;
      setCurrentConversation(null);
    }
  }, [currentConversationId]);

  const loadConversations = async () => {
    try {
      const convs = await api.listConversations();
      setConversations(convs);
    } catch (error) {
      console.error('Failed to load conversations:', error);
    }
  };

  const loadConversation = async (id) => {
    // Mark this as the active request and clear any stale panel content, so the
    // user immediately sees the panel change even before the fetch resolves.
    activeLoadId.current = id;
    setCurrentConversation(null);
    try {
      const conv = await api.getConversation(id);
      // Only apply if the user hasn't moved on to a different conversation.
      if (activeLoadId.current === id) {
        setCurrentConversation(conv);
      }
    } catch (error) {
      console.error('Failed to load conversation:', error);
      if (activeLoadId.current === id) {
        // Surface the failure instead of silently leaving a blank panel.
        setCurrentConversation(null);
      }
    }
  };

  const handleNewConversation = async () => {
    try {
      const newConv = await api.createConversation();
      setConversations([
        { id: newConv.id, created_at: newConv.created_at, message_count: 0 },
        ...conversations,
      ]);
      setCurrentConversationId(newConv.id);
    } catch (error) {
      console.error('Failed to create conversation:', error);
    }
  };

  const handleSelectConversation = (id) => {
    setActiveView('chat');
    if (id === currentConversationId) {
      // Same id → the id-keyed effect won't re-fire, so trigger the load
      // directly. Makes re-clicking the active conversation reload it.
      loadConversation(id);
    } else {
      setCurrentConversationId(id);
    }
  };

  const handleRenameConversation = async (id, title) => {
    try {
      const updated = await api.renameConversation(id, title);

      // Update the sidebar list immediately (best UX)
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title: updated.title } : c))
      );

      // If the renamed conversation is currently open, update it too
      if (currentConversationId === id) {
        setCurrentConversation(updated);
      }
    } catch (error) {
      console.error('Failed to rename conversation:', error);
      alert(error.message || 'Failed to rename conversation');
    }
  };

  const handleDeleteConversation = async (id) => {
    const confirmed = window.confirm(
      'Delete this conversation? You can undo for a short time.'
    );
    if (!confirmed) return;

    try {
      const deletedConv = conversations.find((c) => c.id === id);
      await api.deleteConversation(id);

      // Remove from sidebar list
      setConversations((prev) => prev.filter((c) => c.id !== id));

      // If we deleted the currently open conversation, clear the main panel
      if (currentConversationId === id) {
        setCurrentConversationId(null);
        setCurrentConversation(null);
      }

      // Show undo toast
      const title = deletedConv?.title || 'Conversation';
      setDeletedToast({ id, title });
      window.clearTimeout(window.__inoctaUndoTimer);
      window.__inoctaUndoTimer = window.setTimeout(() => {
        setDeletedToast(null);
      }, 10000);
    } catch (error) {
      console.error('Failed to delete conversation:', error);
      alert('Failed to delete conversation');
    }
  };

  const handleUndoDelete = async () => {
    if (!deletedToast?.id) return;
    const id = deletedToast.id;
    try {
      await api.restoreConversation(id);
      setDeletedToast(null);
      await loadConversations();
      setCurrentConversationId(id);
      setActiveView('chat');
    } catch (error) {
      console.error('Failed to restore conversation:', error);
      alert('Failed to restore conversation');
    }
  };

  const handleShowHelp = () => {
    setActiveView((prev) => (prev === 'help' ? 'chat' : 'help'));
  };

  const handleSendMessage = async (content) => {
    if (!currentConversationId) return;

    setIsLoading(true);
    try {
      // Optimistically add user message to UI
      const userMessage = { role: 'user', content };
      setCurrentConversation((prev) => ({
        ...prev,
        messages: [...prev.messages, userMessage],
      }));

      // Create a partial assistant message that will be updated progressively
      const assistantMessage = {
        role: 'assistant',
        stage1: null,
        stage1_expected_models: null,
        stage1_errors: null,
        stage2: null,
        stage3: null,
        metadata: null,
        loading: {
          stage1: false,
          stage2: false,
          stage3: false,
        },
      };

      // Add the partial assistant message
      setCurrentConversation((prev) => ({
        ...prev,
        messages: [...prev.messages, assistantMessage],
      }));

      // Send message with streaming
      await api.sendMessageStream(
        currentConversationId,
        content,
        (eventType, event) => {
        switch (eventType) {
          case 'stage1_start':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.loading.stage1 = true;
              lastMsg.stage1 = []; // start with empty list, fill as models complete
              lastMsg.stage1_expected_models = event.models || null;
              lastMsg.stage1_errors = {};
              return { ...prev, messages };
            });
            break;

          case 'stage1_model_complete':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              const existing = Array.isArray(lastMsg.stage1) ? lastMsg.stage1 : [];
              // Replace existing entry for the model if present, else append
              const next = existing.filter((r) => r.model !== event.model);
              next.push({ model: event.model, response: event.response });
              lastMsg.stage1 = next;
              return { ...prev, messages };
            });
            break;

          case 'stage1_model_error':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.stage1_errors = {
                ...(lastMsg.stage1_errors || {}),
                [event.model]: event.message || 'Model failed',
              };
              return { ...prev, messages };
            });
            break;

          case 'stage1_complete':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.stage1 = event.data;
              lastMsg.stage1_errors = event.errors || lastMsg.stage1_errors || {};
              lastMsg.loading.stage1 = false;
              return { ...prev, messages };
            });
            break;

          case 'stage2_start':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.loading.stage2 = true;
              return { ...prev, messages };
            });
            break;

          case 'stage2_complete':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.stage2 = event.data;
              lastMsg.metadata = event.metadata;
              lastMsg.loading.stage2 = false;
              return { ...prev, messages };
            });
            break;

          case 'stage3_start':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.loading.stage3 = true;
              return { ...prev, messages };
            });
            break;

          case 'stage3_complete':
            setCurrentConversation((prev) => {
              if (!prev) return prev; // user navigated away mid-stream
              const messages = [...prev.messages];
              const lastMsg = messages[messages.length - 1];
              lastMsg.stage3 = event.data;
              lastMsg.loading.stage3 = false;
              return { ...prev, messages };
            });
            break;

          case 'title_complete':
            // Reload conversations to get updated title
            loadConversations();
            break;

          case 'complete':
            // Stream complete, reload conversations list
            loadConversations();
            setIsLoading(false);
            break;

          case 'error':
            console.error('Stream error:', event.message);
            setIsLoading(false);
            break;

          default:
            console.log('Unknown event type:', eventType);
        }
      },
      { strict: strictMode }
      );
    } catch (error) {
      console.error('Failed to send message:', error);
      // Remove optimistic messages on error
      setCurrentConversation((prev) => ({
        ...prev,
        messages: prev.messages.slice(0, -2),
      }));
      setIsLoading(false);
    }
  };

  return (
    <div className="app">
      <Sidebar
        conversations={conversations}
        currentConversationId={currentConversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
        onShowHelp={handleShowHelp}
        activeView={activeView}
      />
      {activeView === 'help' ? (
        <HelpPage />
      ) : (
        <ChatInterface
          conversation={currentConversation}
          onSendMessage={handleSendMessage}
          isLoading={isLoading}
          onRenameConversation={handleRenameConversation}
          onDeleteConversation={handleDeleteConversation}
          strictMode={strictMode}
          onToggleStrictMode={() => setStrictMode((v) => !v)}
        />
      )}

      {deletedToast && (
        <div className="undo-toast" role="status" aria-live="polite">
          <div className="undo-toast-text">
            Deleted <strong>{deletedToast.title}</strong>
          </div>
          <button className="undo-toast-btn" type="button" onClick={handleUndoDelete}>
            Undo
          </button>
        </div>
      )}
    </div>
  );
}

export default App;
