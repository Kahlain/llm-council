"""
The AI Board — the deliberation engine (persona-native).

This is run_board: the ONE headless engine both front doors call (the human UI
and programmatic agent injection). It reuses the proven 3-stage council logic
(council.py) but runs PERSONAS (personas.py) instead of a flat model list, so
each seat carries its own lens (system prompt) and the record is auditable.

The three stages (unchanged in spirit, persona-aware in stage 1):
  1. Independent opinions  -- each persona answers with ITS system prompt.
  2. Anonymized cross-review -- responses relabeled Response A/B/... so a member
     cannot play favorites; each member ranks. (Reuses council.stage2.)
  3. Chair synthesis         -- the inocta-context chair distills into a brief.
     (Reuses council.stage3 with the chair persona's system prompt.)

Why a separate file (not mutated into council.py): the persona layer is a
distinct concern from the raw 3-stage algorithm. council.py stays the readable
generic deliberation; this file is the board-specific wiring. Same separation
principle as personas.py -- content/engine/algorithm each isolated.

Same-mechanic guarantee: run_board is the single entry point. The UI endpoint
and the injection CLI both call it. There is no second path.
"""

from typing import List, Dict, Any, Tuple, Optional

from .openrouter import query_model
from .council import (
    calculate_aggregate_rankings,
    build_stage_messages,
    sanitize_strict_output,
    parse_ranking_from_text,
)
from . import personas

# NOTE on why stage2 is reimplemented here (not reused from council.py):
# council.stage2_collect_rankings hardcodes query_models_parallel(COUNCIL_MODELS)
# -- it re-queries the GLOBAL default model list, ignoring which personas
# actually answered stage1, and gives no per-reviewer system prompt. For a
# persona board that is wrong on three counts: (1) it would review the wrong
# roster, (2) it drops each member's lens in review, (3) it keys by model id
# while our stage1 keys by persona name, risking a de-anon mismatch. So the
# board runs its OWN stage2 below: each member that answered reviews the
# anonymized set, WITH its own system prompt, keyed by persona name.
# (Caught by the cheap 2-member smoke test before any full run -- test cheap.)


async def _persona_stage1(
    prompt_text: str,
    board: List[Dict[str, Any]],
    strict: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Stage 1, persona-aware: each member answers the prompt with ITS OWN system
    prompt. Returns (results, errors_by_persona).

    results entry shape matches council.py's stage1 contract so stage2/stage3 can
    consume it unchanged: {"model": <persona display name>, "response": <text>,
    "persona_id": <stable id>, "model_id": <openrouter id>}.

    We surface the persona NAME as "model" (the field stage2 anonymizes and the
    UI renders) because the board's members are personas, not raw models -- a
    seat's identity is its lens, not its underlying model. persona_id + model_id
    are carried alongside for the record snapshot and de-anon.

    Members run concurrently (each a separate call, since each has a distinct
    system prompt -- query_models_parallel keys by model and cannot carry
    per-call system prompts, so we fan out explicitly here).
    """
    import asyncio

    async def _ask(member: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[str]]:
        # Build messages: the member's system prompt (if any) + the user prompt.
        sys_prompt = member.get("system_prompt")
        messages: List[Dict[str, str]] = []
        if sys_prompt:
            messages.append({"role": "system", "content": sys_prompt})
        # Reuse strict-mode shaping from council for the user turn.
        base = build_stage_messages(prompt_text, strict=strict)
        # build_stage_messages already prepends a strict system message when
        # strict; keep the persona system prompt FIRST, then strict rules, then
        # the user turn. Merge without duplicating the user content.
        for m in base:
            if m["role"] == "system" and sys_prompt:
                # persona prompt already set; append strict rules as a second
                # system message (order preserved).
                messages.append(m)
            elif m["role"] == "system" and not sys_prompt:
                messages.append(m)
            else:
                messages.append(m)

        # web=True: members browse so their opinions are current, not stale
        # training (Mo). Stage 1 is where facts enter; stage 2 (review) does not
        # need fresh browsing since it judges already-provided answers.
        result = await query_model(member["model"], messages, web=True)
        content = result.get("content")
        if content and content.strip() and not result.get("error"):
            if strict:
                content = sanitize_strict_output(content)
            return (
                {
                    "model": member["name"],       # display identity = the lens
                    "response": content,
                    "persona_id": member["id"],
                    "model_id": member["model"],
                },
                None,
            )
        return ({}, result.get("error") or "no response")

    tasks = [_ask(m) for m in board]
    settled = await asyncio.gather(*tasks)

    results: List[Dict[str, Any]] = []
    errors_by_persona: Dict[str, str] = {}
    for member, (entry, err) in zip(board, settled):
        if entry:
            results.append(entry)
        else:
            errors_by_persona[member["name"]] = err or "no response"

    return results, errors_by_persona


def _build_ranking_prompt(prompt_text: str, stage1_results: List[Dict[str, Any]], strict: bool) -> Tuple[str, Dict[str, str]]:
    """Build the anonymized ranking prompt + the label->persona-name mapping."""
    labels = [chr(65 + i) for i in range(len(stage1_results))]  # A, B, C, ...
    label_to_model = {
        f"Response {label}": r["model"]  # "model" = persona display name here
        for label, r in zip(labels, stage1_results)
    }
    responses_text = "\n\n".join(
        f"Response {label}:\n{r['response']}" for label, r in zip(labels, stage1_results)
    )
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

Question: {prompt_text}

Here are the responses from different board members (anonymized):

{responses_text}

Your task:
1. First, evaluate each response individually. For each, explain what it does well and what it does poorly.
2. Then, at the very end, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as follows:
- Start with the line "FINAL RANKING:" (all caps, with colon)
- Then list the responses from best to worst as a numbered list
- Each line: number, period, space, then ONLY the response label (e.g., "1. Response A")
- Do not add any other text after the ranking section

FINAL RANKING:
1. Response C
2. Response A
3. Response B

Now provide your evaluation and ranking:"""
        + strict_rules
    )
    return ranking_prompt, label_to_model


async def _persona_stage2(
    prompt_text: str,
    stage1_results: List[Dict[str, Any]],
    board: List[Dict[str, Any]],
    strict: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Stage 2, persona-native: each member that ANSWERED in stage 1 reviews the
    anonymized set, WITH its own system prompt. Reviews exactly the roster that
    answered (not a hardcoded global list). Keyed by persona display name so the
    de-anon mapping is consistent with stage 1.
    """
    import asyncio

    ranking_prompt, label_to_model = _build_ranking_prompt(prompt_text, stage1_results, strict)

    # Only members that actually answered stage 1 are reviewers (a member that
    # failed stage 1 has no standing to rank). Map persona-name -> member for
    # their system prompt.
    answered_names = {r["model"] for r in stage1_results}
    reviewers = [m for m in board if m["name"] in answered_names]

    async def _review(member: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        messages: List[Dict[str, str]] = []
        if member.get("system_prompt"):
            messages.append({"role": "system", "content": member["system_prompt"]})
        messages.append({"role": "user", "content": ranking_prompt})
        resp = await query_model(member["model"], messages, timeout=90.0)
        return member["name"], resp

    settled = await asyncio.gather(*[_review(m) for m in reviewers])

    stage2_results: List[Dict[str, Any]] = []
    for name, resp in settled:
        text = resp.get("content")
        if text and text.strip() and not resp.get("error"):
            if strict:
                text = sanitize_strict_output(text)
            stage2_results.append({
                "model": name,  # persona display name
                "ranking": text,
                "parsed_ranking": parse_ranking_from_text(text),
            })

    return stage2_results, label_to_model


async def run_board(
    prompt_text: str,
    strict: bool = False,
    board: Optional[List[Dict[str, Any]]] = None,
    chair: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Run the full 3-stage board deliberation on one prompt. THE single engine
    entry point (UI + injection both call this).

    Returns a RECORD dict:
      {
        "stage1": [...],          # per-member independent answers
        "stage2": [...],          # per-member rankings (raw + parsed)
        "stage3": {...},          # chair synthesis
        "metadata": {             # label_to_model + aggregate_rankings + errors
            "label_to_model": {...},
            "aggregate_rankings": [...],
            "stage1_errors": {...},
        },
        "board_config_snapshot": {...},  # who ran this (reproducibility)
      }

    A prompt where every member fails returns a record with empty stages and the
    error surfaced in metadata (never a silent empty).
    """
    board = board if board is not None else personas.get_board()
    chair = chair if chair is not None else personas.get_chair()

    # Stage 1 -- independent persona opinions.
    stage1_results, stage1_errors = await _persona_stage1(prompt_text, board, strict=strict)

    if not stage1_results:
        return {
            "stage1": [],
            "stage2": [],
            "stage3": {
                "model": chair["name"],
                "response": "All board members failed to respond. Please try again.",
                "error": "all_members_failed",
            },
            "metadata": {
                "label_to_model": {},
                "aggregate_rankings": [],
                "stage1_errors": stage1_errors,
            },
            "board_config_snapshot": personas.board_config_snapshot(),
        }

    # Stage 2 -- persona-native anonymized cross-review. Reviews exactly the
    # roster that answered stage 1, each with its own system prompt (NOT the
    # hardcoded global list council.stage2 uses -- see the note at the top).
    stage2_results, label_to_model = await _persona_stage2(
        prompt_text, stage1_results, board, strict=strict
    )
    aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)

    # Stage 3 -- chair synthesis, with the chair's inocta-context system prompt.
    stage3_result = await _chair_synthesize(
        prompt_text, stage1_results, stage2_results, chair, strict=strict
    )

    return {
        "stage1": stage1_results,
        "stage2": stage2_results,
        "stage3": stage3_result,
        "metadata": {
            "label_to_model": label_to_model,
            "aggregate_rankings": aggregate_rankings,
            "stage1_errors": stage1_errors,
        },
        "board_config_snapshot": personas.board_config_snapshot(),
    }


async def _chair_synthesize(
    prompt_text: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    chair: Dict[str, Any],
    strict: bool = False,
) -> Dict[str, Any]:
    """
    Chair synthesis with the chair's own system prompt. Mirrors
    council.stage3_synthesize_final but injects the chair persona's system prompt
    (the inocta-context lens) and uses the chair's model.

    Anonymized to "Council Member N" / "Reviewer N" so the chair synthesizes on
    substance, not on which member said what.
    """
    stage1_text = "\n\n".join(
        f"Council Member {i + 1}:\n{r['response']}" for i, r in enumerate(stage1_results)
    )
    stage2_text = "\n\n".join(
        f"Reviewer {i + 1}:\n{r['ranking']}" for i, r in enumerate(stage2_results)
    )

    strict_rules = ""
    if strict:
        strict_rules = (
            "\n\nSTRICT MODE RULES:\n"
            "- Do NOT include citations, sources, references, or URLs.\n"
            "- Do NOT include markdown links.\n"
            "- Keep your answer clean and copy-friendly.\n"
        )

    chair_task = (
        f"""Original Question: {prompt_text}

STAGE 1 - Individual board member responses:
{stage1_text}

STAGE 2 - Peer rankings:
{stage2_text}

Synthesize all of this into a single decision-grade brief for inocta. Consider:
- The individual responses and their insights
- The peer rankings and what they reveal about response quality
- Patterns of agreement AND the real disagreements (surface the split, do not smooth it)
- If you identify factual errors the majority missed or repeated, flag them explicitly rather than following consensus

End with a clear, actionable read the fleet can move on."""
        + strict_rules
    )

    messages: List[Dict[str, str]] = []
    sys_prompt = chair.get("system_prompt")
    if sys_prompt:
        messages.append({"role": "system", "content": sys_prompt})
    messages.append({"role": "user", "content": chair_task})

    # web=True: the chair browses so its synthesis reflects current reality (Mo).
    response = await query_model(chair["model"], messages, web=True)
    content = response.get("content")
    if not content or not content.strip() or response.get("error"):
        reason = response.get("error") or "no content"
        return {
            "model": chair["name"],
            "response": f"Error: unable to generate final synthesis ({reason}).",
            "error": reason,
        }

    return {
        "model": chair["name"],
        "response": sanitize_strict_output(content) if strict else content,
    }


# --- Executive summaries (cheap prompt, on-demand) ---------------------------
# A separate lightweight model call condenses a ruling (or a whole agenda) into an
# executive summary -- for efficiency, not the heavy chair. Runs on demand (a UI
# button), so it never spends unless asked.

SUMMARY_MODEL = "google/gemini-3.5-flash"  # cheap + fast; summarization, not reasoning


async def summarize_ruling(prompt_text: str, record: Dict[str, Any]) -> str:
    """
    Condense one deliberated ruling into a tight executive summary (the accordion's
    top card). Reads the chair's brief + the standing; returns 3-5 sentences a
    reader can scan before deciding whether to open the full ruling.
    """
    chair_brief = (record.get("stage3") or {}).get("response", "").strip()
    agg = record.get("metadata", {}).get("aggregate_rankings", []) or []
    standing = "; ".join(f"{a.get('model')} (avg {a.get('average_rank')})" for a in agg[:3])

    task = (
        "Write a tight executive summary of this advisory-board ruling. 3-5 "
        "sentences, plain and scannable. State the board's bottom-line "
        "recommendation, the key reason, and any major split. No preamble, no "
        "'this ruling'. Just the substance a busy operator needs before deciding "
        "whether to read the full brief.\n\n"
        f"QUESTION:\n{prompt_text}\n\n"
        f"CHAIR'S BRIEF:\n{chair_brief}\n\n"
        f"TOP OF THE STANDING: {standing}"
    )
    resp = await query_model(SUMMARY_MODEL, [{"role": "user", "content": task}], max_tokens=500)
    content = resp.get("content")
    if not content or not content.strip() or resp.get("error"):
        return f"(summary unavailable: {resp.get('error') or 'no content'})"
    return sanitize_strict_output(content).strip()


async def summarize_agenda(agenda_title: str, rulings: List[Dict[str, Any]]) -> str:
    """
    Read all deliberated rulings in an agenda and build an agenda-wide executive
    summary: one brief for the whole agenda + a line per point. `rulings` is a
    list of {topic, question, chair_brief} for each deliberated prompt.
    """
    if not rulings:
        return "(no deliberated rulings in this agenda yet)"

    points = []
    for i, r in enumerate(rulings, 1):
        brief = (r.get("chair_brief") or "").strip()
        # clip each brief so the summary prompt stays cheap
        clipped = brief[:1200] + ("…" if len(brief) > 1200 else "")
        points.append(f"POINT {i} [{r.get('topic','')}]: {r.get('question','')}\nBoard's read: {clipped}")
    body = "\n\n".join(points)

    task = (
        f"Below are the {len(rulings)} rulings from an advisory-board agenda titled "
        f"'{agenda_title}'. Write an executive summary of the WHOLE agenda for a "
        "busy operator:\n"
        "1. Open with a 2-3 sentence overview: what the agenda covered and the "
        "board's overall through-line.\n"
        "2. Then one tight bullet per point: the point + the board's bottom-line "
        "call on it.\n"
        "Plain, scannable, no filler.\n\n"
        f"{body}"
    )
    resp = await query_model(SUMMARY_MODEL, [{"role": "user", "content": task}], max_tokens=1500)
    content = resp.get("content")
    if not content or not content.strip() or resp.get("error"):
        return f"(agenda summary unavailable: {resp.get('error') or 'no content'})"
    return sanitize_strict_output(content).strip()
