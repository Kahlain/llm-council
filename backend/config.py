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

# Council members - list of OpenRouter model identifiers
COUNCIL_MODELS = [
    # Requested upgrades:
    # - GPT-5.2 (OpenAI)
    # - Gemini 3 (Google)
    #
    # Notes:
    # - OpenRouter model IDs are strings like "provider/model-name".
    # - If OpenRouter returns "model not found", adjust these strings to match
    #   the exact IDs shown in your OpenRouter dashboard.
    "openai/gpt-5.4",                    # OpenAI GPT-5.4
    "google/gemini-3.1-pro-preview",    # Google Gemini 3.1 Pro

    # Keep a few strong complementary models for diversity:
    "anthropic/claude-opus-4.5",        # Claude Opus 4.5
    "deepseek/deepseek-r1",             # Deepseek R1
    "x-ai/grok-4",                      # Grok 4 (xAI)
]

# Chairman model - synthesizes final response
# Using Gemini 3 as chairman (requested)
CHAIRMAN_MODEL = "google/gemini-3.1-pro-preview"

# OpenRouter API endpoint
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Data directory for conversation storage
DATA_DIR = "data/conversations"

# Follow-up memory: max chars of previous Chairman answer to include as context.
# Keeps token cost bounded while enabling coherent follow-up questions.
FOLLOWUP_CONTEXT_MAX_CHARS = int(os.getenv("FOLLOWUP_CONTEXT_MAX_CHARS", "6000"))
