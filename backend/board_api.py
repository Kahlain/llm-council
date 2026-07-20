"""
The AI Board — FastAPI surface (the agenda-tree API + the deliberation endpoint).

This exposes the board over HTTP. Both front doors use it:
  - the human UI (React) reads the agenda tree + triggers deliberation here,
  - the injection CLI (board_cli.py) posts prompts + runs them here.

THE single engine call is POST /api/agendas/{id}/prompts/{pid}/run -> run_board.
The UI and the CLI both hit that one route. There is no second deliberation path
(the "same mechanic" guarantee, made structural).

Mounted by main.py alongside the legacy council routes during the rebuild.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

from . import board_storage
from . import atlas_staging
from .board_engine import run_board, summarize_ruling, summarize_agenda

router = APIRouter(prefix="/api/agendas", tags=["board"])

# Input caps (security-checklist: bound every user input at the boundary). The
# run endpoint spends real OpenRouter credits per prompt, so an unbounded prompt
# is an unbounded cost -- these caps are the cost floor, not just hygiene.
MAX_PROMPT_CHARS = 8000
MAX_FIELD_CHARS = 2000
MAX_TITLE_CHARS = 200


# --- request models ----------------------------------------------------------

class CreateAgendaRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    owner: str = Field("mo", max_length=64)
    kind: str = "adhoc"  # "monthly" | "adhoc"


class RenameAgendaRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class AddTopicRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class Justification(BaseModel):
    """The worth-it gate (AI-BOARD-MECHANIC-SPEC.md) -- the 3 fields."""
    question: str = Field(..., min_length=1, max_length=MAX_FIELD_CHARS)
    cheaper_rung_ruled_out: str = Field(..., min_length=1, max_length=MAX_FIELD_CHARS)
    what_ill_do: str = Field(..., min_length=1, max_length=MAX_FIELD_CHARS)


class AddPromptRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_PROMPT_CHARS)
    # The worth-it gate. Optional at the API boundary so the UI can add a prompt
    # and justify it in a second step; the CLI enforces it up front.
    justification: Optional[Justification] = None


class RunRequest(BaseModel):
    strict: bool = False


class ActionRequest(BaseModel):
    action_taken: str = Field(..., min_length=1, max_length=MAX_FIELD_CHARS)


# --- agenda tree -------------------------------------------------------------

@router.get("")
async def list_agendas():
    return board_storage.list_agendas()


@router.post("")
async def create_agenda(req: CreateAgendaRequest):
    if req.kind not in ("monthly", "adhoc"):
        raise HTTPException(400, "kind must be 'monthly' or 'adhoc'")
    return board_storage.create_agenda(req.title, owner=req.owner, kind=req.kind)


@router.get("/{agenda_id}")
async def get_agenda(agenda_id: str):
    a = board_storage.get_agenda(agenda_id)
    if a is None:
        raise HTTPException(404, "Agenda not found")
    return a


@router.patch("/{agenda_id}")
async def rename_agenda(agenda_id: str, req: RenameAgendaRequest):
    title = (req.title or "").strip()
    if not title:
        raise HTTPException(400, "Title cannot be empty")
    a = board_storage.rename_agenda(agenda_id, title)
    if a is None:
        raise HTTPException(404, "Agenda not found")
    return a


@router.delete("/{agenda_id}")
async def delete_agenda(agenda_id: str):
    if not board_storage.delete_agenda(agenda_id):
        raise HTTPException(404, "Agenda not found")
    return {"status": "deleted"}


@router.post("/{agenda_id}/topics")
async def add_topic(agenda_id: str, req: AddTopicRequest):
    title = (req.title or "").strip()
    if not title:
        raise HTTPException(400, "Topic title cannot be empty")
    t = board_storage.add_topic(agenda_id, title)
    if t is None:
        raise HTTPException(404, "Agenda not found")
    return t


@router.post("/{agenda_id}/topics/{topic_id}/prompts")
async def add_prompt(agenda_id: str, topic_id: str, req: AddPromptRequest):
    just = req.justification.model_dump() if req.justification else None
    p = board_storage.add_prompt(agenda_id, topic_id, req.text.strip(), justification=just)
    if p is None:
        raise HTTPException(404, "Agenda or topic not found")
    return p


# --- THE deliberation endpoint (the one engine call) -------------------------

@router.post("/{agenda_id}/prompts/{prompt_id}/run")
async def run_prompt(agenda_id: str, prompt_id: str, req: RunRequest):
    """
    Run the full board deliberation on one prompt. THE single engine call --
    the UI and the injection CLI both hit this. Calls run_board, attaches the
    record to the prompt (flips status to 'deliberated'), returns the record.
    """
    prompt = board_storage.find_prompt(agenda_id, prompt_id)
    if prompt is None:
        raise HTTPException(404, "Agenda or prompt not found")

    record = await run_board(prompt["text"], strict=req.strict)
    ok = board_storage.attach_record(agenda_id, prompt_id, record)
    if not ok:
        raise HTTPException(500, "Failed to attach the deliberation record")
    return record


@router.post("/{agenda_id}/prompts/{prompt_id}/action")
async def set_action(agenda_id: str, prompt_id: str, req: ActionRequest):
    """The addressed gate (CESE): record what was DONE with the board's advice."""
    ok = board_storage.set_action_taken(agenda_id, prompt_id, req.action_taken.strip())
    if not ok:
        raise HTTPException(404, "Agenda or prompt not found")
    return {"status": "addressed", "action_taken": req.action_taken.strip()}


@router.get("/{agenda_id}/prompts/{prompt_id}")
async def get_prompt(agenda_id: str, prompt_id: str):
    p = board_storage.find_prompt(agenda_id, prompt_id)
    if p is None:
        raise HTTPException(404, "Agenda or prompt not found")
    return p


@router.post("/{agenda_id}/prompts/{prompt_id}/summarize")
async def summarize_prompt(agenda_id: str, prompt_id: str):
    """Generate the per-ruling executive summary (cheap prompt, on-demand)."""
    prompt = board_storage.find_prompt(agenda_id, prompt_id)
    if prompt is None:
        raise HTTPException(404, "Agenda or prompt not found")
    if not prompt.get("record"):
        raise HTTPException(400, "Prompt has not been deliberated yet -- nothing to summarize")
    summary = await summarize_ruling(prompt["text"], prompt["record"])
    board_storage.set_prompt_summary(agenda_id, prompt_id, summary)
    return {"summary": summary}


@router.post("/{agenda_id}/summarize")
async def summarize_whole_agenda(agenda_id: str):
    """Generate the agenda-wide executive summary -- reads all deliberated rulings."""
    agenda = board_storage.get_agenda(agenda_id)
    if agenda is None:
        raise HTTPException(404, "Agenda not found")
    rulings = []
    for t in agenda.get("topics", []):
        for p in t.get("prompts", []):
            rec = p.get("record")
            if rec:
                rulings.append({
                    "topic": t["title"],
                    "question": p["text"],
                    "chair_brief": (rec.get("stage3") or {}).get("response", ""),
                })
    if not rulings:
        raise HTTPException(400, "No deliberated rulings in this agenda yet")
    summary = await summarize_agenda(agenda.get("title", ""), rulings)
    board_storage.set_agenda_summary(agenda_id, summary)
    return {"summary": summary, "ruling_count": len(rulings)}


@router.post("/{agenda_id}/prompts/{prompt_id}/stage-to-atlas")
async def stage_to_atlas(agenda_id: str, prompt_id: str):
    """
    Tier-2 logging: distill this prompt's deliberation into a STAGED Atlas
    decision record (.md) for an operator to promote via `/atlas absorb`.
    Does NOT auto-write the vault (the absorb gates stay operator-owned).
    """
    agenda = board_storage.get_agenda(agenda_id)
    if agenda is None:
        raise HTTPException(404, "Agenda not found")
    # locate the prompt + its topic title
    topic_title, prompt = None, None
    for t in agenda.get("topics", []):
        for p in t.get("prompts", []):
            if p["id"] == prompt_id:
                topic_title, prompt = t["title"], p
                break
    if prompt is None:
        raise HTTPException(404, "Prompt not found")
    if not prompt.get("record"):
        raise HTTPException(400, "Prompt has not been deliberated yet -- nothing to stage")

    path = atlas_staging.stage_decision_record(agenda, topic_title, prompt)
    if path is None:
        raise HTTPException(500, "Failed to stage the decision record")
    return {"status": "staged", "path": path, "note": "Run /atlas absorb to promote to canonical Atlas."}
