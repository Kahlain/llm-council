/**
 * Conversation export utilities (Markdown + JSON).
 *
 * We intentionally keep exports lightweight and dependency-free.
 */

function safeText(v) {
  return (v ?? '').toString().trim();
}

function section(title) {
  return `\n\n## ${title}\n\n`;
}

function codeBlock(text) {
  // Use fenced code to preserve formatting, especially for JSON-ish / ranking text.
  return `\n\n\`\`\`\n${safeText(text)}\n\`\`\`\n`;
}

export function buildConversationMarkdown(conversation) {
  if (!conversation) return '';

  let md = `# ${safeText(conversation.title || 'Conversation')}\n\n`;
  if (conversation.created_at) {
    md += `Created: ${safeText(conversation.created_at)}\n\n`;
  }

  for (const msg of conversation.messages || []) {
    if (msg.role === 'user') {
      md += section('You');
      md += `${safeText(msg.content)}\n`;
      continue;
    }

    if (msg.role === 'assistant') {
      md += section('LLM Council');

      // Stage 1
      if (Array.isArray(msg.stage1) && msg.stage1.length > 0) {
        md += `### Stage 1: Individual Responses\n`;
        for (const r of msg.stage1) {
          md += `\n#### ${safeText(r.model)}\n`;
          md += `${safeText(r.response)}\n`;
        }
        md += `\n`;
      }

      // Stage 2
      if (Array.isArray(msg.stage2) && msg.stage2.length > 0) {
        md += `### Stage 2: Peer Rankings\n`;
        for (const r of msg.stage2) {
          md += `\n#### ${safeText(r.model)}\n`;
          md += codeBlock(r.ranking);
        }
      }

      // Stage 3
      if (msg.stage3) {
        md += `### Stage 3: Chairman Final Answer\n`;
        md += `Chairman: ${safeText(msg.stage3.model)}\n\n`;
        md += `${safeText(msg.stage3.response)}\n`;
      }
    }
  }

  return md.trim() + '\n';
}

export function downloadMarkdown(filenameBase, markdownText) {
  const blob = new Blob([markdownText], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);

  const a = document.createElement('a');
  a.href = url;
  a.download = `${filenameBase || 'conversation'}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();

  URL.revokeObjectURL(url);
}

export function buildConversationJson(conversation) {
  if (!conversation) return null;

  // A stable, explicit schema is nicer than dumping raw objects.
  return {
    schema_version: '1.0',
    exported_at: new Date().toISOString(),
    conversation: {
      id: conversation.id,
      created_at: conversation.created_at,
      title: conversation.title,
      messages: (conversation.messages || []).map((m) => {
        if (m.role === 'user') {
          return {
            role: 'user',
            content: m.content ?? '',
          };
        }

        // assistant message
        return {
          role: 'assistant',
          stage1: m.stage1 ?? null,
          stage2: m.stage2 ?? null,
          stage3: m.stage3 ?? null,
          metadata: m.metadata ?? null,
        };
      }),
    },
  };
}

export function downloadJson(filenameBase, data) {
  const jsonText = JSON.stringify(data, null, 2) + '\n';
  const blob = new Blob([jsonText], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);

  const a = document.createElement('a');
  a.href = url;
  a.download = `${filenameBase || 'conversation'}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();

  URL.revokeObjectURL(url);
}

