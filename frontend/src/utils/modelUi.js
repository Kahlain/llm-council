// Small UI helpers to display model/provider names consistently across the app.
// We intentionally keep this logic in one file so changes (like icons) are easy.

import openaiIcon from '../assets/model-icons/openai.svg?url';
import claudeIcon from '../assets/model-icons/claude.svg?url';
import deepseekIcon from '../assets/model-icons/deepseek.svg?url';
import geminiIcon from '../assets/model-icons/gemini.svg?url';
import xaiIcon from '../assets/model-icons/xai.svg?url';

export function getProviderFromModelId(modelId) {
  if (!modelId) return 'unknown';
  // Model ids look like: "openai/gpt-4o"
  return modelId.split('/')[0] || 'unknown';
}

// Presentation identity for each model. This is the seam the future "board
// member persona" layer plugs into: today it maps a model id -> a clean display
// name (+ optional role). When personas land (human name, background), extend
// these entries — every stage already renders via getModelShortName, so the
// personas appear everywhere with no further wiring.
const MODEL_IDENTITY = {
  'openai/gpt-5.4': { name: 'GPT-5.4' },
  'openai/gpt-5.5': { name: 'GPT-5.5' },
  'google/gemini-3.1-pro-preview': { name: 'Gemini 3.1 Pro' },
  'anthropic/claude-opus-4.8': { name: 'Claude Opus 4.8' },
  'deepseek/deepseek-v4-pro': { name: 'DeepSeek V4 Pro' },
  'x-ai/grok-4.5': { name: 'Grok 4.5' },
};

export function getModelIdentity(modelId) {
  return (modelId && MODEL_IDENTITY[modelId]) || null;
}

export function getModelShortName(modelId) {
  if (!modelId) return '';
  const identity = getModelIdentity(modelId);
  if (identity?.name) return identity.name;
  // Fallback: the raw model slug (provider stripped).
  return modelId.split('/')[1] || modelId;
}

export function getIconForModel(modelId) {
  const provider = getProviderFromModelId(modelId);
  switch (provider) {
    case 'openai':
      return openaiIcon;
    case 'anthropic':
      return claudeIcon;
    case 'deepseek':
      return deepseekIcon;
    case 'google':
      return geminiIcon;
    case 'x-ai':
      return xaiIcon;
    default:
      return null;
  }
}

