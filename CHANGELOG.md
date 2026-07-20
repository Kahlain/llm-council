# Changelog — Inocta AI Board

## [0.2.0] — 2026-07-20 — The AI Board rebuild (s120–s121)

The rebuild of Karpathy's LLM Council into the fleet's AI Board. Karine-owned A-Z; Max + Adrien consult on models + deploy.

### Added
- **The 6-persona board + inocta-context chair** (`backend/personas.py`) — market / systems-architect / security-adversary / governance-auditor / pragmatic-operator / wildcard, each a distinct lens; family-diverse models. Chair synthesizes through inocta's context.
- **The persona-native engine** (`backend/board_engine.py`) — `run_board`, the single headless deliberation entry point. Persona-aware stage 1 + persona-native stage 2 (reviews exactly the roster that answered, own system prompt each) + inocta-context chair synthesis.
- **The agenda-tree data model** (`backend/board_storage.py`) — agenda → topics → prompts → record, one JSON file per agenda, atomic writes. The worth-it justification + addressed action baked into the schema.
- **The board API** (`backend/board_api.py`) — agenda/topic/prompt CRUD + the run endpoint + the addressed + stage-to-atlas endpoints. Input caps on every field (the run endpoint spends credits, so caps are a cost floor).
- **The injection CLI** (`backend/board_cli.py`) — the programmatic door. Any agent runs the board headless. The worth-it gate (3-field justification) is structural.
- **Atlas decision logging** (`backend/atlas_staging.py`) — Tier-2 staging: distilled decision records for operator `/atlas absorb` (not auto-written; the absorb gates stay operator-owned).
- **The agenda-tree UI** (`frontend/src/BoardApp.jsx`) — the board console. Left rail = agenda tree, right panel = the deliberation (reused Stage1/2/3 views). Run / address / stage actions. Canon-skinned.

### Changed
- Data model reshaped from flat conversation→messages to the agenda tree. The original `council.py` 3-stage logic is reused by `board_engine`; `App.jsx` (chat UI) kept for reference, unmounted.
- The whole app relocated from `Coding/apps-live/llm-council` to `inocta-fleet/boards/ai-board` — the board is the third org line, it lives with the org.

### Verified
- Full 6-member deliberation ran end-to-end (all 6 answered, zero errors, genuinely distinct takes, cross-review ranked them).
- UI renders the full deliberation live in the browser (DOM-measured: 0px horizontal overflow).
- Atlas staging produces a clean valid-frontmatter decision record.
- Worth-it gate refuses ungated prompts; input caps bound every field.

### Known limitations / blockers
- **Public deploy BLOCKED** — the run endpoint has no auth + no rate limiting and spends the OpenRouter key. Needs auth + rate-limit + the Case A deploy gate before any exposure. See `SECURITY-READINESS.md`.
- **Speed** — two reasoning models (gemini-3.1-pro, deepseek-v4-pro) make a full run ~15 min. A model-roster tradeoff for Max's consult, not a bug.
- **Models** — the family-diverse defaults await Max's live-list reconciliation (his model-selection gate).

## [0.1.0] — prior — LLM Council (forked)

Karpathy's `llm-council` forked into inocta: stability fixes, canon re-skin (Structure It / teal), model IDs bumped to the current frontier set. The 3-stage technique proven. This is the base the rebuild built on.
