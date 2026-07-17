"""3-stage LLM Council orchestration."""

import re
from collections import defaultdict
from typing import List, Dict, Any, Tuple
from .openrouter import query_models_parallel, query_model
from .config import COUNCIL_MODELS, CHAIRMAN_MODEL, MAX_TOKENS_TITLE


def _strict_system_prompt() -> str:
    """
    Strict mode: enforce clean, copy-friendly formatting.
    (Some models like to add citations/links; this discourages that.)
    """
    return (
        "You must follow these rules strictly:\n"
        "- Do NOT include citations, sources, references, or URLs.\n"
        "- Do NOT include markdown links.\n"
        "- Be concise and answer directly.\n"
        "- If the user asks for a specific format (e.g., 'just the number'), follow it exactly.\n"
    )


def build_stage_messages(user_query: str, strict: bool) -> List[Dict[str, str]]:
    """
    Build messages for model calls.
    We use a system message only when strict mode is enabled.
    """
    if strict:
        return [
            {"role": "system", "content": _strict_system_prompt()},
            {"role": "user", "content": user_query},
        ]
    return [{"role": "user", "content": user_query}]


def sanitize_strict_output(text: str) -> str:
    """
    Best-effort cleanup for strict mode.
    Removes URLs and common 'Sources:' sections that some models append anyway.
    """
    if not text:
        return text

    # Remove common "Sources:" sections
    text = re.split(r"\n\s*(Sources?:|References?:)\s*\n", text, maxsplit=1)[0]

    # Remove markdown links [label](url) -> keep the label
    text = re.sub(r"\[([^\]]+)\]\((https?://[^\)]+)\)", r"\1", text)

    # Remove bare URLs
    text = re.sub(r"https?://\S+", "", text)

    # Remove ONLY citation-shaped brackets: numeric footnotes like [1], [12],
    # [1, 2] and bracketed domains like [example.com]. Deliberately narrow so we
    # never mangle legitimate content — code like arr[i], checkboxes [ ], or any
    # prose that happens to use square brackets survives untouched.
    text = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", "", text)           # [1], [1, 2]
    text = re.sub(r"\[[\w-]+(?:\.[\w-]+)+\]", "", text)          # [example.com]

    # Clean trailing whitespace lines
    return "\n".join([line.rstrip() for line in text.strip().splitlines()]).strip()


async def stage1_collect_responses(
    user_query: str, strict: bool = False
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Stage 1: Collect individual responses from all council models.

    Args:
        user_query: The user's question

    Returns:
        Tuple of (results, errors_by_model). results is a list of dicts with
        'model' and 'response' keys for models that returned real content;
        errors_by_model maps a failed model to its human-readable reason.
    """
    messages = build_stage_messages(user_query, strict)

    # Query all models in parallel
    responses = await query_models_parallel(COUNCIL_MODELS, messages)

    stage1_results = []
    errors_by_model: Dict[str, str] = {}
    for model, response in responses.items():
        content = response.get('content')
        # A real response requires truthy content and no error — a None dict or a
        # {content: None, error: ...} both count as failures (they don't become
        # blank council members downstream).
        if content and content.strip() and not response.get('error'):
            if strict:
                content = sanitize_strict_output(content)
            stage1_results.append({"model": model, "response": content})
        else:
            errors_by_model[model] = response.get('error') or "no response"

    return stage1_results, errors_by_model


async def stage2_collect_rankings(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    strict: bool = False
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Stage 2: Each model ranks the anonymized responses.

    Args:
        user_query: The original user query
        stage1_results: Results from Stage 1

    Returns:
        Tuple of (rankings list, label_to_model mapping)
    """
    # Create anonymized labels for responses (Response A, Response B, etc.)
    labels = [chr(65 + i) for i in range(len(stage1_results))]  # A, B, C, ...

    # Create mapping from label to model name
    label_to_model = {
        f"Response {label}": result['model']
        for label, result in zip(labels, stage1_results)
    }

    # Build the ranking prompt
    responses_text = "\n\n".join([
        f"Response {label}:\n{result['response']}"
        for label, result in zip(labels, stage1_results)
    ])

    strict_rules = ""
    if strict:
        strict_rules = (
            "\n\nSTRICT MODE RULES:\n"
            "- Do NOT include citations, sources, references, or URLs.\n"
            "- Do NOT include markdown links.\n"
            "- Keep the evaluation concise.\n"
        )

    ranking_prompt = (
        f"""You are evaluating different responses to the following question:

Question: {user_query}

Here are the responses from different models (anonymized):

{responses_text}

Your task:
1. First, evaluate each response individually. For each response, explain what it does well and what it does poorly.
2. Then, at the very end of your response, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as follows:
- Start with the line "FINAL RANKING:" (all caps, with colon)
- Then list the responses from best to worst as a numbered list
- Each line should be: number, period, space, then ONLY the response label (e.g., "1. Response A")
- Do not add any other text or explanations in the ranking section

Example of the correct format for your ENTIRE response:

Response A provides good detail on X but misses Y...
Response B is accurate but lacks depth on Z...
Response C offers the most comprehensive answer...

FINAL RANKING:
1. Response C
2. Response A
3. Response B

Now provide your evaluation and ranking:"""
        + strict_rules
    )
    messages = [{"role": "user", "content": ranking_prompt}]

    # Get rankings from all council models in parallel (90s timeout per model)
    responses = await query_models_parallel(COUNCIL_MODELS, messages, timeout=90.0)

    # Format results — only include reviewers that returned real content.
    stage2_results = []
    for model, response in responses.items():
        full_text = response.get('content')
        if full_text and full_text.strip() and not response.get('error'):
            if strict:
                full_text = sanitize_strict_output(full_text)
            parsed = parse_ranking_from_text(full_text)
            stage2_results.append({
                "model": model,
                "ranking": full_text,
                "parsed_ranking": parsed
            })

    return stage2_results, label_to_model


async def stage3_synthesize_final(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    strict: bool = False
) -> Dict[str, Any]:
    """
    Stage 3: Chairman synthesizes final response.

    Args:
        user_query: The original user query
        stage1_results: Individual model responses from Stage 1
        stage2_results: Rankings from Stage 2

    Returns:
        Dict with 'model' and 'response' keys
    """
    # Build comprehensive context for chairman (anonymized to prevent brand bias)
    stage1_text = "\n\n".join([
        f"Council Member {i + 1}:\n{result['response']}"
        for i, result in enumerate(stage1_results)
    ])

    stage2_text = "\n\n".join([
        f"Reviewer {i + 1}:\n{result['ranking']}"
        for i, result in enumerate(stage2_results)
    ])

    strict_rules = ""
    if strict:
        strict_rules = (
            "\n\nSTRICT MODE RULES:\n"
            "- Do NOT include citations, sources, references, or URLs.\n"
            "- Do NOT include markdown links.\n"
            "- Keep your answer clean and copy-friendly.\n"
        )

    chairman_prompt = (
        f"""You are the Chairman of an LLM Council. Multiple AI models have provided responses to a user's question, and then ranked each other's responses.

Original Question: {user_query}

STAGE 1 - Individual Responses:
{stage1_text}

STAGE 2 - Peer Rankings:
{stage2_text}

Your task as Chairman is to synthesize all of this information into a single, comprehensive, accurate answer to the user's original question. Consider:
- The individual responses and their insights
- The peer rankings and what they reveal about response quality
- Any patterns of agreement or disagreement
- If you identify factual errors that the majority missed or repeated, flag them explicitly rather than following the consensus

Provide a clear, well-reasoned final answer that represents the council's collective wisdom:"""
        + strict_rules
    )
    messages = [{"role": "user", "content": chairman_prompt}]

    # Query the chairman model
    response = await query_model(CHAIRMAN_MODEL, messages)

    content = response.get('content')
    if not content or not content.strip() or response.get('error'):
        # Fallback if chairman fails — surface the reason so it isn't a mystery.
        reason = response.get('error') or "no content"
        return {
            "model": CHAIRMAN_MODEL,
            "response": f"Error: unable to generate final synthesis ({reason}).",
            "error": reason,
        }

    return {
        "model": CHAIRMAN_MODEL,
        "response": sanitize_strict_output(content) if strict else content
    }


def parse_ranking_from_text(ranking_text: str) -> List[str]:
    """
    Parse the FINAL RANKING section from the model's response.

    Only the text AFTER the "FINAL RANKING:" header is parsed. If the header is
    absent we return [] (an explicit "unparsed" signal) rather than scraping
    "Response X" mentions out of the discursive evaluation — doing that would
    invent a ranking from the prose in reading order, which is worse than none.

    De-duplicates while preserving first-seen order, so a model that repeats a
    label in its list doesn't corrupt the aggregate.

    Args:
        ranking_text: The full text response from the model

    Returns:
        List of response labels in ranked order (empty if no FINAL RANKING header)
    """
    if "FINAL RANKING:" not in ranking_text:
        return []

    ranking_section = ranking_text.split("FINAL RANKING:", 1)[1]

    # Prefer the strict numbered-list format (e.g. "1. Response A").
    numbered = re.findall(r'\d+\.\s*(Response [A-Z])', ranking_section)
    matches = numbered if numbered else re.findall(r'Response [A-Z]', ranking_section)

    # De-dupe, keep first-seen order.
    seen = set()
    ordered = []
    for label in matches:
        if label not in seen:
            seen.add(label)
            ordered.append(label)
    return ordered


def calculate_aggregate_rankings(
    stage2_results: List[Dict[str, Any]],
    label_to_model: Dict[str, str]
) -> List[Dict[str, Any]]:
    """
    Calculate aggregate rankings across all models.

    Args:
        stage2_results: Rankings from each model
        label_to_model: Mapping from anonymous labels to model names

    Returns:
        List of dicts with model name and average rank, sorted best to worst
    """
    # Track positions for each model
    model_positions = defaultdict(list)

    for ranking in stage2_results:
        # Reuse the already-parsed (deduped) ranking from Stage 2 when present;
        # fall back to parsing the raw text for older stored data.
        parsed_ranking = ranking.get('parsed_ranking')
        if parsed_ranking is None:
            parsed_ranking = parse_ranking_from_text(ranking.get('ranking', ''))

        # A reviewer only contributes a position for models it actually ranked —
        # omitted models get no vote from this reviewer, so average_rank stays
        # honest (it is not skewed by treating an omission as any position).
        for position, label in enumerate(parsed_ranking, start=1):
            if label in label_to_model:
                model_name = label_to_model[label]
                model_positions[model_name].append(position)

    # Calculate average position for each model
    aggregate = []
    for model, positions in model_positions.items():
        if positions:
            avg_rank = sum(positions) / len(positions)
            aggregate.append({
                "model": model,
                "average_rank": round(avg_rank, 2),
                "rankings_count": len(positions)
            })

    # Sort by average rank (lower is better)
    aggregate.sort(key=lambda x: x['average_rank'])

    return aggregate


async def generate_conversation_title(user_query: str) -> str:
    """
    Generate a short title for a conversation based on the first user message.

    Args:
        user_query: The first user message

    Returns:
        A short title (3-5 words)
    """
    title_prompt = f"""Generate a very short title (3-5 words maximum) that summarizes the following question.
The title should be concise and descriptive. Do not use quotes or punctuation in the title.

Question: {user_query}

Title:"""

    messages = [{"role": "user", "content": title_prompt}]

    # Use gemini-2.5-flash for title generation (fast and cheap). A small token
    # budget keeps it cheap; MAX_TOKENS_TITLE gives reasoning headroom so the
    # title itself isn't starved to empty.
    response = await query_model(
        "google/gemini-2.5-flash", messages, timeout=30.0, max_tokens=MAX_TOKENS_TITLE
    )

    content = response.get('content')
    if not content or not content.strip() or response.get('error'):
        # Fallback to a generic title
        return "New Conversation"

    title = content.strip()

    # Clean up the title - remove quotes, limit length
    title = title.strip('"\'')

    # Truncate if too long
    if len(title) > 50:
        title = title[:47] + "..."

    return title


async def run_full_council(user_query: str, strict: bool = False) -> Tuple[List, List, Dict, Dict]:
    """
    Run the complete 3-stage council process.

    Args:
        user_query: The user's question

    Returns:
        Tuple of (stage1_results, stage2_results, stage3_result, metadata)
    """
    # Stage 1: Collect individual responses
    stage1_results, stage1_errors = await stage1_collect_responses(user_query, strict=strict)

    # If no models responded successfully, return error (with per-model reasons)
    if not stage1_results:
        return [], [], {
            "model": "error",
            "response": "All models failed to respond. Please try again."
        }, {"stage1_errors": stage1_errors}

    # Stage 2: Collect rankings
    stage2_results, label_to_model = await stage2_collect_rankings(user_query, stage1_results, strict=strict)

    # Calculate aggregate rankings
    aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)

    # Stage 3: Synthesize final answer
    stage3_result = await stage3_synthesize_final(
        user_query,
        stage1_results,
        stage2_results,
        strict=strict
    )

    # Prepare metadata
    metadata = {
        "label_to_model": label_to_model,
        "aggregate_rankings": aggregate_rankings,
        "stage1_errors": stage1_errors,
    }

    return stage1_results, stage2_results, stage3_result, metadata
