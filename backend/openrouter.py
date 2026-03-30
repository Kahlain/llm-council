"""OpenRouter API client for making LLM requests."""

import asyncio
import httpx
from typing import List, Dict, Any, Optional
from .config import OPENROUTER_API_KEY, OPENROUTER_API_URL, APP_NAME, APP_URL


async def query_model(
    model: str,
    messages: List[Dict[str, str]],
    timeout: float = 120.0
) -> Optional[Dict[str, Any]]:
    """
    Query a single model via OpenRouter API.

    Args:
        model: OpenRouter model identifier (e.g., "openai/gpt-4o")
        messages: List of message dicts with 'role' and 'content'
        timeout: Request timeout in seconds

    Returns:
        Response dict with 'content' and optional 'reasoning_details', or None if failed
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        # OpenRouter attribution/analytics headers:
        # These prevent the provider dashboard from showing the app as "Unknown".
        # See OpenRouter docs for recommended headers.
        "HTTP-Referer": APP_URL,
        "X-Title": APP_NAME,
    }

    # Some providers reject certain roles (notably some "system" messages).
    # To keep the app robust, we adapt messages for known-sensitive models.
    def _normalize_messages_for_model(model_id: str, msgs: List[Dict[str, str]]) -> List[Dict[str, str]]:
        # DeepSeek models often reject system-role messages via OpenRouter (400 Bad Request).
        # If we have a system message, fold it into the first user message.
        if model_id.startswith("deepseek/"):
            system_parts = [m.get("content", "") for m in msgs if m.get("role") == "system"]
            non_system = [m for m in msgs if m.get("role") != "system"]
            if system_parts and non_system:
                # Prepend system instructions to the first user message.
                first = non_system[0]
                if first.get("role") == "user":
                    first = {**first, "content": "\n\n".join(system_parts) + "\n\n" + (first.get("content", "") or "")}
                    non_system[0] = first
                return non_system
            return non_system or msgs
        return msgs

    payload = {
        "model": model,
        "messages": _normalize_messages_for_model(model, messages),
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=payload
            )
            response.raise_for_status()

            data = response.json()
            message = data['choices'][0]['message']

            return {
                'content': message.get('content'),
                'reasoning_details': message.get('reasoning_details')
            }

    except httpx.TimeoutException:
        print(f"Timeout querying model {model} (>{timeout}s)")
        return None
    except Exception as e:
        print(f"Error querying model {model}: {e}")
        return None


async def query_models_parallel(
    models: List[str],
    messages: List[Dict[str, str]],
    timeout: float = 120.0,
) -> Dict[str, Optional[Dict[str, Any]]]:
    """
    Query multiple models in parallel.

    Args:
        models: List of OpenRouter model identifiers
        messages: List of message dicts to send to each model
        timeout: Per-model timeout in seconds

    Returns:
        Dict mapping model identifier to response dict (or None if failed)
    """
    async def _query_and_log(model: str) -> tuple[str, Optional[Dict[str, Any]]]:
        print(f"  -> Querying {model}...")
        result = await query_model(model, messages, timeout=timeout)
        status = "OK" if result and result.get("content") else "FAILED"
        print(f"  <- {model}: {status}")
        return model, result

    tasks = [_query_and_log(m) for m in models]
    results = await asyncio.gather(*tasks)
    return {model: response for model, response in results}
