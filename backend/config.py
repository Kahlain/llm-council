"""Configuration for the LLM Council."""

import os
from dotenv import load_dotenv

load_dotenv()

# App identification for OpenRouter analytics
# These values help OpenRouter show a friendly app name instead of "Unknown".
APP_NAME = os.getenv("APP_NAME", "Inocta LLM Council")
# For local dev, localhost is fine. If you deploy, set APP_URL to your real domain.
APP_URL = os.getenv("APP_URL", "http://localhost:5173")

# OpenRouter API key
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY is not set. Add it to .env or export it.")

# Council members - list of OpenRouter model identifiers.
# All IDs verified live against the OpenRouter /models catalog and probed for a
# real completion. Diverse frontier models so peer review has genuine spread.
COUNCIL_MODELS = [
    "openai/gpt-5.4",                   # OpenAI GPT-5.4
    "google/gemini-3.1-pro-preview",   # Google Gemini 3.1 Pro
    "anthropic/claude-opus-4.8",       # Anthropic Claude Opus 4.8
    "deepseek/deepseek-v4-pro",        # DeepSeek V4 Pro
    "x-ai/grok-4.5",                   # xAI Grok 4.5
]

# Chairman model - synthesizes the final answer.
# Deliberately NOT a council member: the chairman must not grade or synthesize
# its own anonymized answer, or the anti-bias premise breaks.
CHAIRMAN_MODEL = "openai/gpt-5.5"

# Max output tokens per model request. Reasoning models (grok/deepseek/gemini-pro)
# spend tokens on reasoning first; too small a budget returns empty content.
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "4000"))
# Title generation is a short one-liner; keep it cheap but leave enough headroom
# that a reasoning-capable model still emits the title after any reasoning tokens.
MAX_TOKENS_TITLE = int(os.getenv("MAX_TOKENS_TITLE", "256"))

# OpenRouter API endpoint
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Data directory for conversation storage
DATA_DIR = "data/conversations"

# Follow-up memory: max chars of previous Chairman answer to include as context.
# Keeps token cost bounded while enabling coherent follow-up questions.
FOLLOWUP_CONTEXT_MAX_CHARS = int(os.getenv("FOLLOWUP_CONTEXT_MAX_CHARS", "6000"))
