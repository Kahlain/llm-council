"""JSON-based storage for conversations."""

import json
import os
import tempfile
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from pathlib import Path
from .config import DATA_DIR


def _atomic_write_json(path: str, data: Dict[str, Any]):
    """
    Write JSON atomically: serialize to a temp file in the same directory, then
    os.replace() over the target. A crash mid-write leaves the original intact
    (or nothing), never a truncated/corrupt file.
    """
    directory = os.path.dirname(path) or "."
    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)  # atomic on POSIX
    except Exception:
        # Clean up the temp file on any failure so we don't leak .tmp files.
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def ensure_data_dir():
    """Ensure the data directory exists."""
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)


def ensure_trash_dir():
    """Ensure the trash directory exists (soft-deletes)."""
    Path(os.path.join(DATA_DIR, ".trash")).mkdir(parents=True, exist_ok=True)


def get_trash_path(conversation_id: str) -> str:
    """Get the file path for a trashed conversation."""
    return os.path.join(DATA_DIR, ".trash", f"{conversation_id}.json")

def get_conversation_path(conversation_id: str) -> str:
    """Get the file path for a conversation."""
    return os.path.join(DATA_DIR, f"{conversation_id}.json")


def create_conversation(conversation_id: str) -> Dict[str, Any]:
    """
    Create a new conversation.

    Args:
        conversation_id: Unique identifier for the conversation

    Returns:
        New conversation dict
    """
    ensure_data_dir()

    conversation = {
        "id": conversation_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "title": "New Conversation",
        "messages": []
    }

    # Save to file (atomic)
    path = get_conversation_path(conversation_id)
    _atomic_write_json(path, conversation)

    return conversation


def get_conversation(conversation_id: str) -> Optional[Dict[str, Any]]:
    """
    Load a conversation from storage.

    Args:
        conversation_id: Unique identifier for the conversation

    Returns:
        Conversation dict or None if not found
    """
    path = get_conversation_path(conversation_id)

    if not os.path.exists(path):
        return None

    with open(path, 'r') as f:
        return json.load(f)


def save_conversation(conversation: Dict[str, Any]):
    """
    Save a conversation to storage.

    Args:
        conversation: Conversation dict to save
    """
    ensure_data_dir()

    path = get_conversation_path(conversation['id'])
    _atomic_write_json(path, conversation)


def list_conversations() -> List[Dict[str, Any]]:
    """
    List all conversations (metadata only).

    Returns:
        List of conversation metadata dicts
    """
    ensure_data_dir()

    conversations = []
    for filename in os.listdir(DATA_DIR):
        if not filename.endswith('.json'):
            continue
        path = os.path.join(DATA_DIR, filename)
        # Guard each file independently: one corrupt/hand-edited/partially-written
        # file must not 500 the whole listing — skip it and log, keep the rest.
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            conversations.append({
                "id": data["id"],
                "created_at": data["created_at"],
                "title": data.get("title", "New Conversation"),
                "message_count": len(data.get("messages", [])),
            })
        except (json.JSONDecodeError, KeyError, OSError, TypeError) as e:
            print(f"Skipping unreadable conversation file {filename}: {e}")
            continue

    # Sort by creation time, newest first
    conversations.sort(key=lambda x: x["created_at"], reverse=True)

    return conversations


def add_user_message(conversation_id: str, content: str):
    """
    Add a user message to a conversation.

    Args:
        conversation_id: Conversation identifier
        content: User message content
    """
    conversation = get_conversation(conversation_id)
    if conversation is None:
        raise ValueError(f"Conversation {conversation_id} not found")

    conversation["messages"].append({
        "role": "user",
        "content": content
    })

    save_conversation(conversation)


def add_assistant_message(
    conversation_id: str,
    stage1: List[Dict[str, Any]],
    stage2: List[Dict[str, Any]],
    stage3: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
):
    """
    Add an assistant message with all 3 stages to a conversation.

    Args:
        conversation_id: Conversation identifier
        stage1: List of individual model responses
        stage2: List of model rankings
        stage3: Final synthesized response
    """
    conversation = get_conversation(conversation_id)
    if conversation is None:
        raise ValueError(f"Conversation {conversation_id} not found")

    conversation["messages"].append({
        "role": "assistant",
        "stage1": stage1,
        "stage2": stage2,
        "stage3": stage3,
        # Optional metadata (e.g., label_to_model mapping, aggregate rankings).
        # Storing this improves UX when reloading past conversations.
        "metadata": metadata or {}
    })

    save_conversation(conversation)


def update_conversation_title(conversation_id: str, title: str):
    """
    Update the title of a conversation.

    Args:
        conversation_id: Conversation identifier
        title: New title for the conversation
    """
    conversation = get_conversation(conversation_id)
    if conversation is None:
        raise ValueError(f"Conversation {conversation_id} not found")

    conversation["title"] = title
    save_conversation(conversation)


def delete_conversation(conversation_id: str) -> bool:
    """
    Delete a conversation from storage.

    Args:
        conversation_id: Conversation identifier

    Returns:
        True if deleted, False if not found
    """
    # Soft delete: move to .trash so we can restore on mistake.
    path = get_conversation_path(conversation_id)
    if not os.path.exists(path):
        return False

    ensure_trash_dir()
    trash_path = get_trash_path(conversation_id)
    os.replace(path, trash_path)
    return True


def restore_conversation(conversation_id: str) -> bool:
    """
    Restore a soft-deleted conversation from trash.

    Returns:
        True if restored, False if not found in trash
    """
    trash_path = get_trash_path(conversation_id)
    if not os.path.exists(trash_path):
        return False

    ensure_data_dir()
    dest_path = get_conversation_path(conversation_id)
    # If destination already exists, don't overwrite.
    if os.path.exists(dest_path):
        return False

    os.replace(trash_path, dest_path)
    return True


def empty_trash() -> int:
    """
    Permanently delete all soft-deleted conversations in the trash folder.

    Returns:
        Count of deleted files
    """
    trash_dir = os.path.join(DATA_DIR, ".trash")
    if not os.path.exists(trash_dir):
        return 0

    deleted = 0
    for filename in os.listdir(trash_dir):
        if not filename.endswith(".json"):
            continue
        path = os.path.join(trash_dir, filename)
        try:
            os.remove(path)
            deleted += 1
        except OSError:
            # Best effort; continue
            pass
    return deleted
