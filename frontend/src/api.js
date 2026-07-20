/**
 * API client for the LLM Council backend.
 */

// Backend base URL. Defaults to the standard local backend port; override with
// VITE_API_BASE (e.g. http://localhost:8002) to point at a non-default port.
const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8001';

export const api = {
  /**
   * Get the currently configured council models and chairman.
   */
  async getModels() {
    const response = await fetch(`${API_BASE}/api/models`);
    if (!response.ok) {
      throw new Error('Failed to fetch model configuration');
    }
    return response.json();
  },

  /**
   * List all conversations.
   */
  async listConversations() {
    const response = await fetch(`${API_BASE}/api/conversations`);
    if (!response.ok) {
      throw new Error('Failed to list conversations');
    }
    return response.json();
  },

  /**
   * Create a new conversation.
   */
  async createConversation() {
    const response = await fetch(`${API_BASE}/api/conversations`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({}),
    });
    if (!response.ok) {
      throw new Error('Failed to create conversation');
    }
    return response.json();
  },

  /**
   * Get a specific conversation.
   */
  async getConversation(conversationId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}`
    );
    if (!response.ok) {
      throw new Error('Failed to get conversation');
    }
    return response.json();
  },

  /**
   * Rename a conversation (update its title).
   */
  async renameConversation(conversationId, title) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title }),
      }
    );

    if (!response.ok) {
      // Try to surface backend error details when possible.
      let detail = '';
      try {
        const data = await response.json();
        detail = data?.detail ? `: ${data.detail}` : '';
      } catch {
        // ignore parse errors
      }
      throw new Error(`Failed to rename conversation${detail}`);
    }

    return response.json();
  },

  /**
   * Delete a conversation.
   */
  async deleteConversation(conversationId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}`,
      { method: 'DELETE' }
    );
    if (!response.ok) {
      throw new Error('Failed to delete conversation');
    }
    return response.json();
  },

  /**
   * Restore a soft-deleted conversation.
   */
  async restoreConversation(conversationId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/restore`,
      { method: 'POST' }
    );
    if (!response.ok) {
      throw new Error('Failed to restore conversation');
    }
    return response.json();
  },

  /**
   * Permanently empty the trash folder (soft-deleted conversations).
   */
  async emptyTrash() {
    const response = await fetch(`${API_BASE}/api/trash/empty`, { method: 'POST' });
    if (!response.ok) {
      throw new Error('Failed to empty trash');
    }
    return response.json();
  },

  /**
   * Send a message in a conversation.
   */
  async sendMessage(conversationId, content) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/message`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ content }),
      }
    );
    if (!response.ok) {
      throw new Error('Failed to send message');
    }
    return response.json();
  },

  // --- The AI Board API (agenda tree + deliberation) -----------------------

  async getBoardPersonas() {
    const r = await fetch(`${API_BASE}/api/board/personas`);
    if (!r.ok) throw new Error('Failed to fetch board personas');
    return r.json();
  },

  async listAgendas() {
    const r = await fetch(`${API_BASE}/api/agendas`);
    if (!r.ok) throw new Error('Failed to list agendas');
    return r.json();
  },

  async createAgenda(title, kind = 'adhoc', owner = 'mo') {
    const r = await fetch(`${API_BASE}/api/agendas`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, kind, owner }),
    });
    if (!r.ok) throw new Error('Failed to create agenda');
    return r.json();
  },

  async getAgenda(agendaId) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}`);
    if (!r.ok) throw new Error('Failed to get agenda');
    return r.json();
  },

  async deleteAgenda(agendaId) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}`, { method: 'DELETE' });
    if (!r.ok) throw new Error('Failed to delete agenda');
    return r.json();
  },

  async addTopic(agendaId, title) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/topics`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    });
    if (!r.ok) throw new Error('Failed to add topic');
    return r.json();
  },

  async addPrompt(agendaId, topicId, text, justification = null) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/topics/${topicId}/prompts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, justification }),
    });
    if (!r.ok) throw new Error('Failed to add prompt');
    return r.json();
  },

  // THE deliberation call (the UI door -- same run_board the CLI hits).
  async runPrompt(agendaId, promptId, strict = false) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/prompts/${promptId}/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ strict }),
    });
    if (!r.ok) throw new Error('Failed to run the board');
    return r.json();
  },

  async setAction(agendaId, promptId, actionTaken) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/prompts/${promptId}/action`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action_taken: actionTaken }),
    });
    if (!r.ok) throw new Error('Failed to set action');
    return r.json();
  },

  // Per-ruling executive summary (cheap prompt, on-demand).
  async summarizePrompt(agendaId, promptId) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/prompts/${promptId}/summarize`, {
      method: 'POST',
    });
    if (!r.ok) throw new Error('Failed to summarize ruling');
    return r.json();
  },

  // Agenda-wide executive summary (reads all rulings, on-demand).
  async summarizeAgenda(agendaId) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/summarize`, { method: 'POST' });
    if (!r.ok) throw new Error('Failed to summarize agenda');
    return r.json();
  },

  // Tier-2 logging: stage the decision as an Atlas record candidate (operator absorbs).
  async stageToAtlas(agendaId, promptId) {
    const r = await fetch(`${API_BASE}/api/agendas/${agendaId}/prompts/${promptId}/stage-to-atlas`, {
      method: 'POST',
    });
    if (!r.ok) throw new Error('Failed to stage to Atlas');
    return r.json();
  },

  /**
   * Send a message and receive streaming updates.
   * @param {string} conversationId - The conversation ID
   * @param {string} content - The message content
   * @param {function} onEvent - Callback function for each event: (eventType, data) => void
   * @returns {Promise<void>}
   */
  async sendMessageStream(conversationId, content, onEvent, options = {}) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/message/stream`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ content, ...options }),
      }
    );

    if (!response.ok) {
      throw new Error('Failed to send message');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          try {
            const event = JSON.parse(data);
            onEvent(event.type, event);
          } catch (e) {
            console.error('Failed to parse SSE event:', e);
          }
        }
      }
    }
  },
};
