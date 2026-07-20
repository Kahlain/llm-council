# Inocta AI Board

**The fleet's third org line — an external advisory board of AI experts.** Bring a bounded question, six diverse frontier models each answer through a distinct expert lens, they anonymously cross-review each other's takes, and an inocta-context chair synthesizes a decision-grade brief. A wisdom console built to the fleet's needs.

Built on Karpathy's LLM Council 3-stage deliberation mechanism (the technique it proved), rebuilt for the fleet: personas instead of raw models, an agenda-tree UI, a programmatic injection door, and durable decision logging.

## What it is (the org context)

The Board is the third line alongside the Cross-functional Experts (breadth) and Specialists (depth). It is **external by definition** — not seated, not on the accountability chart, not Trust-Scored. You bring it a specific question; it answers from wisdom and an outside lens; you take it and move. See `karine-staff/deliverables/ai-board/` for the structural analysis, mechanic spec, and persona definitions.

## The board (6 members + chair)

| Member | Lens |
|---|---|
| Market Strategist | are we ahead or behind the industry |
| Systems Architect | is this built right, does it scale, what breaks |
| Security Adversary | where is the exposure, how does this get breached |
| Governance & Org-Scaling Auditor | does the control system hold (the outside eye on governance) |
| Pragmatic Operator | does this actually work in practice, on Monday |
| Contrarian Wildcard | the raw, unprimed voice (no persona by design) |
| **Chair** | inocta-context synthesizer (frames "what this means for us") |

Persona definitions + model assignment: `backend/personas.py`. Models are family-diverse (the cross-review depends on it) and reconciled against the live OpenRouter list by Max (CTO).

## Two doors, one engine

The board is callable two ways, both hitting the same `run_board` engine:

- **The UI** (human) — open an agenda, add topics + prompts, hit "Run the board."
- **The injection CLI** (any agent, headless) — `board-cli run` without opening the app.

The "same mechanic" guarantee is structural: there is one engine path (`board_engine.run_board`); both doors produce the same record and log the same way.

## The gates (the discipline)

- **Worth-it gate** (before a prompt): the board is the TOP of the escalation ladder (canon → NotebookLM → a peer → the board). A prompt requires a 3-field justification (bounded question / cheaper rung ruled out / what you'll do). The CLI refuses a prompt without it.
- **Addressed gate** (after): a decision isn't "done" until you record what you did with it.

## Durable log (two tiers)

- **Tier 1** — the full deliberation lives in the agenda store (`data/agendas/`), powers the UI, never lost.
- **Tier 2** — a distilled decision record is *staged* (`data/atlas-staging/`) for an operator to promote to canonical Atlas via `/atlas absorb`. The board does NOT auto-write Atlas (the absorb gates stay operator-owned).

## Architecture

```
backend/
  personas.py       the 6 members + chair (the CONTENT)
  board_engine.py   run_board -- the 3-stage deliberation (THE engine)
  board_storage.py  agenda -> topic -> prompt -> record (the tree)
  board_api.py      the FastAPI routes (agenda tree + the run endpoint)
  board_cli.py      the injection door (headless agent access)
  atlas_staging.py  Tier-2 decision-record staging
  openrouter.py     the model client (reused)
  council.py        the original 3-stage logic (reused by board_engine)
frontend/src/
  BoardApp.jsx      the agenda-tree console
  components/       Stage1/2/3 views (reused per prompt)
```

## Setup + run (local)

```bash
# backend deps
uv sync
# frontend deps
cd frontend && npm install && cd ..
# API key
echo "OPENROUTER_API_KEY=sk-or-v1-..." > .env
```

Run:
```bash
# backend on :8001
uv run python -m backend.main
# frontend on :5173
cd frontend && npm run dev
```

CLI (headless):
```bash
uv run python -m backend.board_cli personas
uv run python -m backend.board_cli new-agenda --title "Monthly Review" --kind monthly
uv run python -m backend.board_cli add-topic --agenda <id> --title "Inocta CLI"
uv run python -m backend.board_cli add-prompt --agenda <id> --topic <id> --text "..." \
  --question "..." --ruled-out "..." --will-do "..."
uv run python -m backend.board_cli run --agenda <id> --prompt <id>
uv run python -m backend.board_cli stage --agenda <id> --prompt <id>
```

## Status + deploy

**Local-only as built.** See `SECURITY-READINESS.md` — the run endpoint spends real OpenRouter credits and has no auth or rate limiting, so public deploy is BLOCKED pending auth + rate-limit + the Case A deploy gate (Mo's per-case gate + Adrien's deploy-security audit). Do not expose publicly until that lands.

## Cost note

Each board run = 6 members answering + 6 cross-reviews + 1 chair synthesis = ~13 model calls. A real convene is a real OpenRouter charge. The worth-it gate exists to keep every convene justified.

## Lineage

Karpathy's `llm-council` (the 3-stage technique) → forked into inocta, re-skinned, model IDs bumped → rebuilt as the AI Board (s120-s121, 2026-07). Karine owns it A-Z; Max + Adrien consult on models + deploy. Design docs: `karine-staff/deliverables/ai-board/` + `karine-staff/plans/cheeky-squishing-bunny.md`.
