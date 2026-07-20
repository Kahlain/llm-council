"""
The AI Board — agenda-tree storage (the reshape).

Replaces the flat conversation->messages model with the board's tree:
    agenda -> topics[] -> prompts[] -> record

One JSON file per AGENDA (the natural unit, like a conversation was): opening an
agenda is a single file read, and a whole agenda writes atomically. Records (the
heavy 3-stage deliberation from board_engine.run_board) live inline under their
prompt, so an agenda file is self-contained -- read it and you have everything.

Schema:
    agenda = {
        id, title, created_at, owner, kind: "monthly"|"adhoc",
        topics: [ topic ]
    }
    topic  = { id, title, prompts: [ prompt ] }
    prompt = {
        id, text, status: "pending"|"deliberated"|"addressed",
        justification: { question, cheaper_rung_ruled_out, what_ill_do } | None,
        record: <run_board record> | None,
        action_taken: <str> | None,   # the CESE "addressed" gate
        created_at,
    }
    record = board_engine.run_board() output (stage1/2/3/metadata/snapshot)

The justification is the worth-it gate (AI-BOARD-MECHANIC-SPEC.md): a prompt
carries the 3 fields (bounded question / cheaper rung ruled out / what I'll do).
action_taken is the addressed gate: a prompt is not "done" until it is filled.

Reuses the atomic-write discipline from storage.py (temp-file + os.replace).
"""

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional

# Board agendas live in their own dir, separate from the legacy conversations.
BOARD_DATA_DIR = os.getenv("BOARD_DATA_DIR", "data/agendas")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


def _atomic_write_json(path: str, data: Dict[str, Any]) -> None:
    """Atomic write: temp file in same dir, fsync, os.replace. Crash-safe."""
    directory = os.path.dirname(path) or "."
    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def ensure_data_dir() -> None:
    Path(BOARD_DATA_DIR).mkdir(parents=True, exist_ok=True)


def _agenda_path(agenda_id: str) -> str:
    return os.path.join(BOARD_DATA_DIR, f"{agenda_id}.json")


# --- agenda CRUD -------------------------------------------------------------

def create_agenda(title: str, owner: str = "mo", kind: str = "adhoc") -> Dict[str, Any]:
    """Create a new agenda. kind: 'monthly' (the review) or 'adhoc' (a question)."""
    ensure_data_dir()
    agenda = {
        "id": _new_id(),
        "title": title,
        "created_at": _now(),
        "owner": owner,
        "kind": kind,
        "topics": [],
    }
    _atomic_write_json(_agenda_path(agenda["id"]), agenda)
    return agenda


def get_agenda(agenda_id: str) -> Optional[Dict[str, Any]]:
    path = _agenda_path(agenda_id)
    if not os.path.exists(path):
        return None
    with open(path, "r") as f:
        return json.load(f)


def save_agenda(agenda: Dict[str, Any]) -> None:
    ensure_data_dir()
    _atomic_write_json(_agenda_path(agenda["id"]), agenda)


def list_agendas() -> List[Dict[str, Any]]:
    """Metadata + counts per agenda, newest first. Corrupt files skipped, not fatal."""
    ensure_data_dir()
    out: List[Dict[str, Any]] = []
    for fn in os.listdir(BOARD_DATA_DIR):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(BOARD_DATA_DIR, fn), "r") as f:
                a = json.load(f)
            topics = a.get("topics", [])
            prompt_count = sum(len(t.get("prompts", [])) for t in topics)
            deliberated = sum(
                1 for t in topics for p in t.get("prompts", []) if p.get("record")
            )
            out.append({
                "id": a["id"],
                "title": a.get("title", "Untitled agenda"),
                "created_at": a["created_at"],
                "owner": a.get("owner", ""),
                "kind": a.get("kind", "adhoc"),
                "topic_count": len(topics),
                "prompt_count": prompt_count,
                "deliberated_count": deliberated,
            })
        except (json.JSONDecodeError, KeyError, OSError, TypeError) as e:
            print(f"Skipping unreadable agenda file {fn}: {e}")
            continue
    out.sort(key=lambda x: x["created_at"], reverse=True)
    return out


def rename_agenda(agenda_id: str, title: str) -> Optional[Dict[str, Any]]:
    a = get_agenda(agenda_id)
    if a is None:
        return None
    a["title"] = title
    save_agenda(a)
    return a


def delete_agenda(agenda_id: str) -> bool:
    """Soft-delete an agenda to .trash (restore-able)."""
    path = _agenda_path(agenda_id)
    if not os.path.exists(path):
        return False
    trash_dir = os.path.join(BOARD_DATA_DIR, ".trash")
    Path(trash_dir).mkdir(parents=True, exist_ok=True)
    os.replace(path, os.path.join(trash_dir, f"{agenda_id}.json"))
    return True


# --- topic + prompt mutation -------------------------------------------------

def add_topic(agenda_id: str, title: str) -> Optional[Dict[str, Any]]:
    a = get_agenda(agenda_id)
    if a is None:
        return None
    topic = {"id": _new_id(), "title": title, "prompts": []}
    a["topics"].append(topic)
    save_agenda(a)
    return topic


def add_prompt(
    agenda_id: str,
    topic_id: str,
    text: str,
    justification: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Add a prompt (one agenda line = one prompt) under a topic. justification is
    the worth-it gate's 3 fields; None is allowed at the storage layer (the CLI /
    API enforces the gate -- storage stays a dumb persister).
    """
    a = get_agenda(agenda_id)
    if a is None:
        return None
    topic = _find_topic(a, topic_id)
    if topic is None:
        return None
    prompt = {
        "id": _new_id(),
        "text": text,
        "status": "pending",
        "justification": justification,
        "record": None,
        "action_taken": None,
        "created_at": _now(),
    }
    topic["prompts"].append(prompt)
    save_agenda(a)
    return prompt


def attach_record(agenda_id: str, prompt_id: str, record: Dict[str, Any]) -> bool:
    """Attach a run_board record to a prompt; flip status to deliberated."""
    a = get_agenda(agenda_id)
    if a is None:
        return False
    p = _find_prompt(a, prompt_id)
    if p is None:
        return False
    p["record"] = record
    p["status"] = "deliberated"
    save_agenda(a)
    return True


def set_action_taken(agenda_id: str, prompt_id: str, action_taken: str) -> bool:
    """The addressed gate (CESE): mark what was DONE with the board's advice."""
    a = get_agenda(agenda_id)
    if a is None:
        return False
    p = _find_prompt(a, prompt_id)
    if p is None:
        return False
    p["action_taken"] = action_taken
    p["status"] = "addressed"
    save_agenda(a)
    return True


def set_prompt_summary(agenda_id: str, prompt_id: str, summary: str) -> bool:
    """Store the per-ruling executive summary (the accordion's top card)."""
    a = get_agenda(agenda_id)
    if a is None:
        return False
    p = _find_prompt(a, prompt_id)
    if p is None:
        return False
    p["summary"] = summary
    save_agenda(a)
    return True


def set_agenda_summary(agenda_id: str, summary: str) -> bool:
    """Store the agenda-wide executive summary (reads all rulings)."""
    a = get_agenda(agenda_id)
    if a is None:
        return False
    a["summary"] = summary
    save_agenda(a)
    return True


# --- lookups (the tree is small; linear scan is fine) ------------------------

def _find_topic(agenda: Dict[str, Any], topic_id: str) -> Optional[Dict[str, Any]]:
    for t in agenda.get("topics", []):
        if t["id"] == topic_id:
            return t
    return None


def _find_prompt(agenda: Dict[str, Any], prompt_id: str) -> Optional[Dict[str, Any]]:
    for t in agenda.get("topics", []):
        for p in t.get("prompts", []):
            if p["id"] == prompt_id:
                return p
    return None


def find_prompt(agenda_id: str, prompt_id: str) -> Optional[Dict[str, Any]]:
    """Public: fetch a single prompt (with its record) across an agenda."""
    a = get_agenda(agenda_id)
    if a is None:
        return None
    return _find_prompt(a, prompt_id)
