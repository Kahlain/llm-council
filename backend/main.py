"""FastAPI backend for LLM Council."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any
import os
import uuid
import json
import asyncio

from . import storage
from . import personas
from .board_api import router as board_router
from .council import (
    run_full_council,
    generate_conversation_title,
    stage2_collect_rankings,
    stage3_synthesize_final,
    calculate_aggregate_rankings,
    build_stage_messages,
    sanitize_strict_output,
)
from .openrouter import query_model
from .config import COUNCIL_MODELS, CHAIRMAN_MODEL, FOLLOWUP_CONTEXT_MAX_CHARS

app = FastAPI(title="Inocta AI Board API")

# The AI Board agenda-tree API (agendas / topics / prompts / the run endpoint).
# The legacy /api/conversations routes below stay during the rebuild; the UI
# migrates to the board routes.
app.include_router(board_router)

# Enable CORS for local development.
# Origins default to the standard local ports; override with CORS_ORIGINS
# (comma-separated) to run the frontend on a non-default port.
_default_origins = "http://localhost:5173,http://localhost:3000"
_cors_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""
    pass


class SendMessageRequest(BaseModel):
    """Request to send a message in a conversation."""
    content: str
    # Strict mode: enforce cleaner outputs (no citations/URLs, follow formatting).
    strict: bool = False


class ConversationMetadata(BaseModel):
    """Conversation metadata for list view."""
    id: str
    created_at: str
    title: str
    message_count: int


class Conversation(BaseModel):
    """Full conversation with all messages."""
    id: str
    created_at: str
    title: str
    messages: List[Dict[str, Any]]


class UpdateConversationRequest(BaseModel):
    """Request to update a conversation (currently only supports title)."""
    title: str


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "service": "LLM Council API"}


@app.get("/api/models")
async def get_models():
    """
    Return the currently configured council models and chairman (legacy route).
    Frontend uses this for the Help page so it stays in sync with backend config.
    """
    return {
        "council_models": COUNCIL_MODELS,
        "chairman_model": CHAIRMAN_MODEL,
    }


@app.get("/api/board/personas")
async def get_board_personas():
    """
    Return the AI Board roster -- the six members + chair, each with its
    human-facing profile (name/title/bio/personality) for the Members page, plus
    its lens + model. No system prompt is exposed.
    """
    board = personas.get_board()
    chair = personas.get_chair()

    def _member(m):
        prof = personas.get_profile(m["id"])
        return {
            "id": m["id"],
            "name": prof.get("name", m["name"]),
            "title": prof.get("title", m["name"]),
            "lens": m["lens"],
            "model": m["model"],
            "provider": personas.provider_for_model(m["model"]),  # {provider,label,icon}
            "bio": prof.get("bio", ""),
            "personality": prof.get("personality", ""),
            "photo": f"/board-portraits/{m['id']}.png",
            "unprimed": m.get("system_prompt") is None,
        }

    chair_prof = personas.get_profile(chair["id"])
    return {
        "members": [_member(m) for m in board],
        "chair": {
            "id": chair["id"],
            "name": chair_prof.get("name", chair["name"]),
            "title": chair_prof.get("title", chair["name"]),
            "model": chair["model"],
            "provider": personas.provider_for_model(chair["model"]),
            "bio": chair_prof.get("bio", ""),
            "personality": chair_prof.get("personality", ""),
            "photo": f"/board-portraits/{chair['id']}.png",
        },
    }


def _build_followup_context(conversation: Dict[str, Any], new_user_query: str) -> str:
    """
    Cheap follow-up memory: include the previous turn's Chairman (Stage 3) answer
    (and the preceding question when available) as context for the next query.
    """
    if not conversation:
        return new_user_query

    messages = conversation.get("messages") or []
    prev_stage3 = None
    prev_user = None

    # Find most recent assistant message that has a stage3 response
    for idx in range(len(messages) - 1, -1, -1):
        m = messages[idx] or {}
        if m.get("role") != "assistant":
            continue
        stage3 = m.get("stage3") or {}
        resp = (stage3.get("response") or "").strip()
        if resp:
            prev_stage3 = resp
            # Find preceding user message (the question that led to that chairman answer)
            for j in range(idx - 1, -1, -1):
                um = messages[j] or {}
                if um.get("role") == "user" and (um.get("content") or "").strip():
                    prev_user = (um.get("content") or "").strip()
                    break
            break

    if not prev_stage3:
        return new_user_query

    clipped = prev_stage3
    if FOLLOWUP_CONTEXT_MAX_CHARS and len(clipped) > FOLLOWUP_CONTEXT_MAX_CHARS:
        clipped = clipped[:FOLLOWUP_CONTEXT_MAX_CHARS].rstrip() + "\n…"

    parts = [
        "Context from previous turn (for continuity):",
    ]
    if prev_user:
        parts.append(f"Previous question:\n{prev_user}")
    parts.append(f"Chairman final answer:\n{clipped}")
    parts.append(f"Follow-up question:\n{new_user_query}")
    return "\n\n".join(parts)


@app.get("/api/conversations", response_model=List[ConversationMetadata])
async def list_conversations():
    """List all conversations (metadata only)."""
    return storage.list_conversations()


@app.post("/api/conversations", response_model=Conversation)
async def create_conversation(request: CreateConversationRequest):
    """Create a new conversation."""
    conversation_id = str(uuid.uuid4())
    conversation = storage.create_conversation(conversation_id)
    return conversation


@app.get("/api/conversations/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """Get a specific conversation with all its messages."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@app.patch("/api/conversations/{conversation_id}", response_model=Conversation)
async def update_conversation(conversation_id: str, request: UpdateConversationRequest):
    """Update conversation metadata (e.g., title)."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Basic validation (keep it simple for UX; frontend can also validate)
    title = (request.title or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")

    storage.update_conversation_title(conversation_id, title)
    updated = storage.get_conversation(conversation_id)
    return updated


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """Soft-delete a conversation (move to trash)."""
    deleted = storage.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "deleted"}


@app.post("/api/conversations/{conversation_id}/restore")
async def restore_conversation(conversation_id: str):
    """Restore a soft-deleted conversation from trash."""
    restored = storage.restore_conversation(conversation_id)
    if not restored:
        raise HTTPException(status_code=404, detail="Conversation not found in trash")
    return {"status": "restored"}


@app.post("/api/trash/empty")
async def empty_trash():
    """Permanently delete all conversations in trash."""
    deleted_count = storage.empty_trash()
    return {"status": "emptied", "deleted_count": deleted_count}


@app.post("/api/conversations/{conversation_id}/message")
async def send_message(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and run the 3-stage council process.
    Returns the complete response with all stages.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    # Build follow-up context BEFORE saving this new user message (so we can reference the previous turn).
    contextual_query = _build_followup_context(conversation, request.content)

    # Add user message
    storage.add_user_message(conversation_id, request.content)

    # If this is the first message, generate a title
    if is_first_message:
        title = await generate_conversation_title(request.content)
        storage.update_conversation_title(conversation_id, title)

    # Run the 3-stage council process
    stage1_results, stage2_results, stage3_result, metadata = await run_full_council(
        contextual_query,
        strict=request.strict
    )

    # Add assistant message with all stages
    storage.add_assistant_message(
        conversation_id,
        stage1_results,
        stage2_results,
        stage3_result,
        metadata=metadata
    )

    # Return the complete response with metadata
    return {
        "stage1": stage1_results,
        "stage2": stage2_results,
        "stage3": stage3_result,
        "metadata": metadata
    }


@app.post("/api/conversations/{conversation_id}/message/stream")
async def send_message_stream(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and stream the 3-stage council process.
    Returns Server-Sent Events as each stage completes.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    async def event_generator():
        try:
            # Build follow-up context BEFORE saving this new user message (so we can reference the previous turn).
            contextual_query = _build_followup_context(conversation, request.content)

            # Add user message
            storage.add_user_message(conversation_id, request.content)

            # Start title generation in parallel (don't await yet)
            title_task = None
            if is_first_message:
                title_task = asyncio.create_task(generate_conversation_title(request.content))

            # Stage 1: Stream responses as each model finishes
            stage1_models = COUNCIL_MODELS
            yield f"data: {json.dumps({'type': 'stage1_start', 'models': stage1_models})}\n\n"

            messages = build_stage_messages(contextual_query, strict=request.strict)

            async def _call_one(m: str):
                # Return (model, response) so we can identify which model finished.
                return m, await query_model(m, messages)

            tasks = [asyncio.create_task(_call_one(model)) for model in stage1_models]

            results_by_model: Dict[str, str] = {}
            errors_by_model: Dict[str, str] = {}
            completed = 0

            for fut in asyncio.as_completed(tasks):
                model, resp = await fut
                completed += 1

                content = resp.get("content")
                # Failure = an error reason OR empty content. Surface the real
                # reason (404, timeout, empty content, ...) instead of a generic
                # message, so the Stage 1 UI can show WHY a model dropped out.
                if resp.get("error") or not content or not content.strip():
                    msg = resp.get("error") or "empty response"
                    errors_by_model[model] = msg
                    yield f"data: {json.dumps({'type': 'stage1_model_error', 'model': model, 'message': msg, 'completed': completed, 'total': len(stage1_models)})}\n\n"
                    continue

                if request.strict:
                    content = sanitize_strict_output(content)

                results_by_model[model] = content
                yield f"data: {json.dumps({'type': 'stage1_model_complete', 'model': model, 'response': content, 'completed': completed, 'total': len(stage1_models)})}\n\n"

            stage1_results = [
                {"model": model, "response": results_by_model.get(model, "")}
                for model in stage1_models
                if model in results_by_model
            ]

            yield f"data: {json.dumps({'type': 'stage1_complete', 'data': stage1_results, 'errors': errors_by_model})}\n\n"

            # Stage 2: Collect rankings
            yield f"data: {json.dumps({'type': 'stage2_start', 'models': stage1_models})}\n\n"
            stage2_results, label_to_model = await stage2_collect_rankings(
                contextual_query,
                stage1_results,
                strict=request.strict
            )
            aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)
            yield f"data: {json.dumps({'type': 'stage2_complete', 'data': stage2_results, 'metadata': {'label_to_model': label_to_model, 'aggregate_rankings': aggregate_rankings}})}\n\n"

            # Stage 3: Synthesize final answer
            yield f"data: {json.dumps({'type': 'stage3_start', 'chairman': 'current'})}\n\n"
            stage3_result = await stage3_synthesize_final(
                contextual_query,
                stage1_results,
                stage2_results,
                strict=request.strict
            )
            yield f"data: {json.dumps({'type': 'stage3_complete', 'data': stage3_result})}\n\n"

            # Wait for title generation if it was started
            if title_task:
                title = await title_task
                storage.update_conversation_title(conversation_id, title)
                yield f"data: {json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

            # Save complete assistant message
            storage.add_assistant_message(
                conversation_id,
                stage1_results,
                stage2_results,
                stage3_result,
                metadata={
                    "label_to_model": label_to_model,
                    "aggregate_rankings": aggregate_rankings
                }
            )

            # Send completion event
            yield f"data: {json.dumps({'type': 'complete'})}\n\n"

        except Exception as e:
            # Send error event
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
