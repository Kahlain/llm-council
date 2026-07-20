"""
The AI Board — Atlas decision-record staging (Tier 2 of the two-tier log).

The board logs decisions durably in two tiers:
  Tier 1 (auto, full detail) -- the complete deliberation lives in the agenda
    store (board_storage). Never lost, powers the UI. Already done.
  Tier 2 (staged, operator-gated) -- THIS module. A DISTILLED, human-readable
    decision record (.md with valid frontmatter) written to a STAGING folder for
    an operator to promote via `/atlas absorb`.

Why staged, not auto-absorbed: the /atlas absorb pipeline is deliberately
operator-gated (manual pending->approved, a hard retrieval-test gate, a
GATE-REJECT the skill forbids working around). A headless auto-write bypasses
all three. So the board STAGES a candidate; a human runs `/atlas absorb`. That
is correct -- a board decision entering canonical fleet knowledge should pass
the same earn-in every other Atlas fact does.

The staged file matches the per-project decision-log convention (zone/title/
date/status frontmatter + human-readable prose), NOT machine-density -- Atlas is
dual-audience (machine-density rule: Atlas content stays human-readable prose).

Staging home (default): the board's own decisions staging folder. An operator
moves/absorbs from there into Atlas 05-projects/fleet-board/decisions/.
"""

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

# Where staged records land, waiting for an operator `/atlas absorb`.
# NOT written directly into the Atlas vault (that bypasses the absorb gates).
STAGING_DIR = os.getenv(
    "BOARD_ATLAS_STAGING",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "atlas-staging"),
)


def _slugify(text: str, maxlen: int = 60) -> str:
    s = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    s = re.sub(r"[\s_]+", "-", s)
    return s[:maxlen].strip("-") or "board-decision"


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def stage_decision_record(
    agenda: Dict[str, Any],
    topic_title: str,
    prompt: Dict[str, Any],
) -> Optional[str]:
    """
    Distill a deliberated prompt into a staged Atlas decision record (.md).
    Returns the staged file path, or None if the prompt has no record yet.

    The record is DISTILLED (the question, the chair's brief, the standing, the
    action taken) -- NOT the full 6-member transcript (that stays Tier-1 in the
    app store; dumping it into Atlas would bloat the vault and fail the
    thin/verbose lint). Human-readable prose per the machine-density rule.
    """
    rec = prompt.get("record")
    if not rec:
        return None

    Path(STAGING_DIR).mkdir(parents=True, exist_ok=True)

    date = _today()
    slug = _slugify(prompt.get("text", "board-decision"))
    fname = f"{date}-{slug}.md"
    path = os.path.join(STAGING_DIR, fname)

    chair = rec.get("stage3", {})
    chair_brief = chair.get("response", "").strip()
    agg = rec.get("metadata", {}).get("aggregate_rankings", []) or []
    snapshot = rec.get("board_config_snapshot", {})
    members = snapshot.get("members", [])
    action = prompt.get("action_taken")

    # Frontmatter matches the per-project decision-log convention (zone/title/
    # date/status). status:pending so it enters Atlas earn-in like any fact.
    title = prompt.get("text", "Board decision").replace('"', "'")
    if len(title) > 100:
        title = title[:97] + "..."

    fm = [
        "---",
        "zone: fleet",
        f'title: "AI Board: {title}"',
        f"date: {date}",
        "status: pending",
        "type: decision",
        f"agenda: {agenda.get('title', '')}",
        f"topic: {topic_title}",
        "board: ai-board",
        "---",
        "",
    ]

    body = [
        f"# AI Board decision — {topic_title}",
        "",
        "## The question put to the board",
        "",
        prompt.get("text", "").strip(),
        "",
    ]

    just = prompt.get("justification")
    if just:
        body += [
            "## Why it went to the board (the worth-it gate)",
            "",
            f"- **Bounded question:** {just.get('question','')}",
            f"- **Cheaper rung ruled out:** {just.get('cheaper_rung_ruled_out','')}",
            f"- **What we will do with the answer:** {just.get('what_ill_do','')}",
            "",
        ]

    body += [
        "## The Chair's brief (the board's decision-grade read)",
        "",
        chair_brief or "_(no chair synthesis recorded)_",
        "",
    ]

    if agg:
        body += ["## The board's standing", "", "How the members ranked each other's takes (lower is stronger):", ""]
        for a in agg:
            body.append(f"- **{a.get('model','?')}** — average rank {a.get('average_rank','?')} ({a.get('rankings_count','?')} votes)")
        body.append("")

    if members:
        body += [
            "## Who deliberated",
            "",
            "The board that ran this decision (for reproducibility):",
            "",
        ]
        for m in members:
            body.append(f"- {m.get('name','?')} ({m.get('model','?')})")
        chair_snap = snapshot.get("chair", {})
        if chair_snap:
            body.append(f"- Chair: {chair_snap.get('name','Chair')} ({chair_snap.get('model','?')})")
        body.append("")

    if action:
        body += ["## What we did with it (addressed)", "", action, ""]
    else:
        body += ["## What we did with it", "", "_Not yet addressed. Fill this in before absorbing to canon._", ""]

    body += [
        "---",
        "",
        f"*Staged by the AI Board app on {date}. This is a Tier-2 CANDIDATE — an "
        "operator promotes it to canonical Atlas via `/atlas absorb` (through the "
        "gates, not around them). The full 6-member transcript stays in the board "
        "app's own store (Tier 1).*",
    ]

    with open(path, "w") as f:
        f.write("\n".join(fm) + "\n".join(body) + "\n")

    return path


def list_staged() -> list:
    """List staged decision records awaiting operator absorb."""
    if not os.path.isdir(STAGING_DIR):
        return []
    return sorted(
        os.path.join(STAGING_DIR, f) for f in os.listdir(STAGING_DIR) if f.endswith(".md")
    )
