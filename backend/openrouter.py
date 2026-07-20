"""OpenRouter API client for making LLM requests."""

import asyncio
import httpx
from typing import List, Dict, Any, Optional
from .config import OPENROUTER_API_KEY, OPENROUTER_API_URL, APP_NAME, APP_URL, MAX_TOKENS


async def query_model(
    model: str,
    messages: List[Dict[str, str]],
    timeout: float = 120.0,
    max_tokens: Optional[int] = None,
    web: bool = False,
) -> Dict[str, Any]:
    """
    Query a single model via OpenRouter API.

    Args:
        model: OpenRouter model identifier (e.g., "openai/gpt-4o")
        messages: List of message dicts with 'role' and 'content'
        timeout: Request timeout in seconds
        max_tokens: Max output tokens (defaults to config.MAX_TOKENS). Sending a
            budget matters for reasoning models — too small a budget makes them
            spend it all on reasoning and return empty content.

    Returns:
        A dict ALWAYS shaped {'content', 'reasoning_details', 'error'}:
        - success: content is a non-empty string, error is None
        - failure: content is None, error is a short human-readable reason
          (e.g. "404 model not found", "timeout", "empty content").
        Callers must check `content` truthiness AND `error`, never assume a
        non-None dict means success.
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
        "max_tokens": max_tokens if max_tokens is not None else MAX_TOKENS,
    }
    # Web browsing (Mo: board members must be current, not reciting stale training).
    # OpenRouter's web plugin runs a search + injects results before the model
    # answers -- works across every model family (the portable path, vs the
    # per-model native tool). max_results kept modest to bound cost + latency.
    if web:
        payload["plugins"] = [{"id": "web", "max_results": 3}]

    def _fail(reason: str) -> Dict[str, Any]:
        return {'content': None, 'reasoning_details': None, 'error': reason}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=payload
            )
            response.raise_for_status()

            data = response.json()
            # OpenRouter can return a 200 with a body-level error (e.g. moderation).
            if isinstance(data, dict) and data.get('error'):
                reason = str(data['error'].get('message') or data['error'])
                print(f"Error querying model {model}: {reason}")
                return _fail(reason)

            message = data['choices'][0]['message']
            content = message.get('content')

            # A 200 with empty content is NOT a success — treat it as a failure so
            # the model doesn't become a blank "Response X" downstream. This is the
            # common reasoning-model case when the token budget is exhausted.
            if not content or not content.strip():
                finish = data['choices'][0].get('finish_reason')
                reason = "empty content (token budget?)" if finish == "length" else "empty content"
                print(f"Error querying model {model}: {reason} (finish_reason={finish})")
                return _fail(reason)

            return {
                'content': content,
                'reasoning_details': message.get('reasoning_details'),
                'error': None,
            }

    except httpx.TimeoutException:
        print(f"Timeout querying model {model} (>{timeout}s)")
        return _fail(f"timeout (>{int(timeout)}s)")
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        # Surface a concise, human-readable reason per status.
        reasons = {
            400: "bad request", 401: "unauthorized (check API key)",
            402: "insufficient credits", 404: "model not found",
            429: "rate limited", 502: "upstream error", 503: "service unavailable",
        }
        reason = f"HTTP {code} {reasons.get(code, 'error')}"
        print(f"Error querying model {model}: {reason}")
        return _fail(reason)
    except (KeyError, IndexError, ValueError) as e:
        reason = f"malformed response ({type(e).__name__})"
        print(f"Error querying model {model}: {reason}")
        return _fail(reason)
    except Exception as e:
        print(f"Error querying model {model}: {e}")
        return _fail(str(e))


async def query_models_parallel(
    models: List[str],
    messages: List[Dict[str, str]],
    timeout: float = 120.0,
) -> Dict[str, Dict[str, Any]]:
    """
    Query multiple models in parallel.

    Args:
        models: List of OpenRouter model identifiers
        messages: List of message dicts to send to each model
        timeout: Per-model timeout in seconds

    Returns:
        Dict mapping model identifier to its response dict. Each dict is always
        shaped {'content', 'reasoning_details', 'error'} (see query_model);
        callers filter on truthy `content` + absent `error`.
    """
    async def _query_and_log(model: str) -> tuple[str, Dict[str, Any]]:
        print(f"  -> Querying {model}...")
        result = await query_model(model, messages, timeout=timeout)
        ok = bool(result.get("content")) and not result.get("error")
        status = "OK" if ok else f"FAILED ({result.get('error')})"
        print(f"  <- {model}: {status}")
        return model, result

    tasks = [_query_and_log(m) for m in models]
    results = await asyncio.gather(*tasks)
    return {model: response for model, response in results}
