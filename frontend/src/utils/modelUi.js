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

export function getModelShortName(modelId) {
  if (!modelId) return '';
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

