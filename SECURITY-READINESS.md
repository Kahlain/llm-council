# Security Readiness — Inocta AI Board (Phase 7 pre-deploy gate)

**Status: LOCAL-ONLY SAFE. PUBLIC DEPLOY BLOCKED.** This is the pre-deploy audit output (the Phase 7 gate). It is NOT a deploy — actual public exposure is a Case A decision (Mo's per-case gate + Adrien's deploy-security audit + adversarial-review). This doc names what must land before that gate can pass.

## The audit (against `security-checklist` + `deploy-security-audit`)

| Check | Local | Public-deploy verdict |
|---|---|---|
| No hardcoded secrets | ✅ key via `os.getenv` only | ✅ pass |
| `.env` gitignored + untracked | ✅ confirmed | ✅ pass |
| Input validation at boundary | ✅ min+max caps on every field (added Phase 7) | ✅ pass |
| Prompt length cap (cost floor) | ✅ 8000 chars (added Phase 7) | ✅ pass |
| **Auth on the API** | ⚠️ none (fine local) | ❌ **BLOCKER** |
| **Rate limiting** | ⚠️ none (fine local) | ❌ **BLOCKER** |
| CORS scoping | ✅ localhost only | ⚠️ tighten for prod domain |

## The two blockers (why public deploy is blocked)

**The run endpoint spends real money and has no gate.** `POST /api/agendas/{id}/prompts/{pid}/run` triggers a 6-model deliberation (~13 model calls = a real OpenRouter charge). As built there is:

1. **No auth** — anyone who can reach the API can trigger a run. On a public URL, that is an open door to drain the OpenRouter key.
2. **No rate limiting** — even with auth, a caller could hammer the run endpoint and run up unbounded cost.

This is the canonical AI-agent-app mistake (`security-checklist`: "rate limiting on public-facing endpoints" + an unauthenticated cost-spending endpoint). It is HARMLESS locally (localhost CORS, single user) and CRITICAL public.

## What must land before the Case A deploy gate

1. **Auth on the API** (at minimum on the run + stage endpoints). Options for Adrien/Max to weigh: a shared secret header, Vercel/platform auth, or fleet-internal-only (never public).
2. **Rate limiting** on the run endpoint (per-caller cap).
3. **CORS** scoped to the real deploy domain, `allow_methods`/`headers` narrowed.
4. **A spend cap / budget alert** on the OpenRouter key (defense in depth — even a leaked key shouldn't drain unbounded).
5. Then: `deploy-security-audit` (Depth-2 comprehensive) + `adversarial-review` post-ship hostile QA + Mo's per-case reach gate (`app-placement`).

## Recommendation

**Keep the board fleet-internal / local-only for now.** It works fully there (that is where every agent + Mo reaches it). Public exposure is not required for the board to do its job — the fleet reaches it locally / internally. If a hosted URL is ever genuinely needed, the five items above are the gate, routed Mo + Adrien + Max, never a shortcut.

## For Adrien (the consult ask)

This audit is the Phase 7 output. The deploy-security gate is yours to open when/if public deploy is decided. The two blockers (auth + rate-limit on a money-spending endpoint) are the load-bearing items. Until they land + you run the Depth-2 audit, the board stays local-only. No exposure without your gate + Mo's per-case decision.

*Audit run by Karine, 2026-07-20, Phase 7 of the board build. Local-only safe; public blocked.*
