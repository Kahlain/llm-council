"""
The AI Board — injection CLI (the programmatic door).

Lets any agent (Sarah, Karine, Mo) inject prompts and run the board HEADLESS,
without opening the UI. This is requirement #2 of the rebuild: the board is a
callable service, not just a human-clicked app.

It calls the SAME engine the UI calls (board_engine.run_board) and writes to the
SAME store (board_storage). CLI and UI are two doors on one engine -- the
"same mechanic" guarantee.

Substrate note: this CLI imports the engine directly (in-process), not over HTTP.
Simpler for headless agent use, no server needed. The UI hits run_board over HTTP
via board_api; both reach the identical run_board. (Max's consult may prefer
CLI-over-HTTP for a deployed scenario -- a thin swap, since the engine call is
the same.)

The worth-it gate (AI-BOARD-MECHANIC-SPEC.md, Restraint #3) is STRUCTURAL here:
`board run` refuses a prompt without the 3-field justification (bounded question
/ cheaper rung ruled out / what I'll do). The gate is the CLI's, not the
storage's -- storage stays a dumb persister.

Usage:
  board-cli agendas                          list agendas
  board-cli personas                         show the board roster
  board-cli new-agenda   --title T [--kind monthly|adhoc] [--owner H]
  board-cli add-topic    --agenda A --title T
  board-cli add-prompt   --agenda A --topic TP --text "..." \
                         --question "..." --ruled-out "..." --will-do "..."
  board-cli run          --agenda A --prompt P [--strict]     RUN the board
  board-cli address      --agenda A --prompt P --action "..."  the addressed gate
  board-cli show         --agenda A [--prompt P]               read the tree/record
"""

import argparse
import asyncio
import json
import sys
from typing import Optional

from . import board_storage
from . import personas
from . import atlas_staging
from .board_engine import run_board


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def cmd_agendas(_args) -> int:
    _print(board_storage.list_agendas())
    return 0


def cmd_personas(_args) -> int:
    board = personas.get_board()
    chair = personas.get_chair()
    print("AI Board roster:")
    for m in board:
        primed = "" if m.get("system_prompt") else "  (raw / unprimed)"
        print(f"  {m['name']:34} {m['model']:32}{primed}")
        print(f"      lens: {m['lens']}")
    print(f"  {'Chair (' + chair['name'] + ')':34} {chair['model']}  (inocta-context synthesizer)")
    return 0


def cmd_new_agenda(args) -> int:
    a = board_storage.create_agenda(args.title, owner=args.owner, kind=args.kind)
    print(f"agenda created: {a['id']}  ({a['kind']}) {a['title']}")
    return 0


def cmd_add_topic(args) -> int:
    t = board_storage.add_topic(args.agenda, args.title)
    if t is None:
        print(f"ERROR: agenda {args.agenda} not found", file=sys.stderr)
        return 1
    print(f"topic added: {t['id']}  {t['title']}")
    return 0


def cmd_add_prompt(args) -> int:
    # THE worth-it gate -- structural. All three fields required.
    if not (args.question and args.ruled_out and args.will_do):
        print(
            "REFUSED: the worth-it gate requires all three justification fields.\n"
            "  --question   the bounded question (not 'thoughts on X')\n"
            "  --ruled-out  the cheaper rung you checked and why it did not answer\n"
            "               (canon / NotebookLM / a peer agent)\n"
            "  --will-do    what you will DO with the board's answer\n"
            "The board is the TOP of the escalation ladder. If a cheaper rung\n"
            "answers this, use that -- the board is a heavy-token instrument.",
            file=sys.stderr,
        )
        return 2
    just = {
        "question": args.question,
        "cheaper_rung_ruled_out": args.ruled_out,
        "what_ill_do": args.will_do,
    }
    p = board_storage.add_prompt(args.agenda, args.topic, args.text, justification=just)
    if p is None:
        print(f"ERROR: agenda {args.agenda} or topic {args.topic} not found", file=sys.stderr)
        return 1
    print(f"prompt added: {p['id']}  (worth-it gate passed)")
    return 0


def cmd_run(args) -> int:
    prompt = board_storage.find_prompt(args.agenda, args.prompt)
    if prompt is None:
        print(f"ERROR: agenda {args.agenda} or prompt {args.prompt} not found", file=sys.stderr)
        return 1

    async def _go():
        record = await run_board(prompt["text"], strict=args.strict)
        board_storage.attach_record(args.agenda, args.prompt, record)
        return record

    record = asyncio.run(_go())
    n_answered = len(record.get("stage1", []))
    chair = record.get("stage3", {}).get("response", "")
    print(f"board convened: {n_answered} members answered")
    print("--- CHAIR BRIEF ---")
    print(chair)
    print("--- (full record attached to the prompt; --show to read it) ---")
    return 0


def cmd_address(args) -> int:
    ok = board_storage.set_action_taken(args.agenda, args.prompt, args.action)
    if not ok:
        print(f"ERROR: agenda {args.agenda} or prompt {args.prompt} not found", file=sys.stderr)
        return 1
    print("prompt marked addressed (the CESE gate closed).")
    return 0


def cmd_stage(args) -> int:
    """Tier-2: stage a deliberated prompt as an Atlas decision-record candidate."""
    agenda = board_storage.get_agenda(args.agenda)
    if agenda is None:
        print(f"ERROR: agenda {args.agenda} not found", file=sys.stderr)
        return 1
    topic_title, prompt = None, None
    for t in agenda.get("topics", []):
        for p in t.get("prompts", []):
            if p["id"] == args.prompt:
                topic_title, prompt = t["title"], p
    if prompt is None:
        print(f"ERROR: prompt {args.prompt} not found", file=sys.stderr)
        return 1
    if not prompt.get("record"):
        print("REFUSED: prompt not deliberated yet -- run it first.", file=sys.stderr)
        return 2
    path = atlas_staging.stage_decision_record(agenda, topic_title, prompt)
    print(f"staged: {path}")
    print("An operator promotes it to canonical Atlas via /atlas absorb (through the gates).")
    return 0


def cmd_show(args) -> int:
    if args.prompt:
        p = board_storage.find_prompt(args.agenda, args.prompt)
        if p is None:
            print("not found", file=sys.stderr)
            return 1
        _print(p)
    else:
        a = board_storage.get_agenda(args.agenda)
        if a is None:
            print("not found", file=sys.stderr)
            return 1
        _print(a)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="board-cli", description="Inocta AI Board injection CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("agendas", help="list agendas").set_defaults(func=cmd_agendas)
    sub.add_parser("personas", help="show the board roster").set_defaults(func=cmd_personas)

    na = sub.add_parser("new-agenda", help="create an agenda")
    na.add_argument("--title", required=True)
    na.add_argument("--kind", default="adhoc", choices=["monthly", "adhoc"])
    na.add_argument("--owner", default="mo")
    na.set_defaults(func=cmd_new_agenda)

    at = sub.add_parser("add-topic", help="add a topic to an agenda")
    at.add_argument("--agenda", required=True)
    at.add_argument("--title", required=True)
    at.set_defaults(func=cmd_add_topic)

    ap = sub.add_parser("add-prompt", help="add a prompt (worth-it gate enforced)")
    ap.add_argument("--agenda", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--question", help="the bounded question (worth-it gate)")
    ap.add_argument("--ruled-out", dest="ruled_out", help="cheaper rung ruled out (worth-it gate)")
    ap.add_argument("--will-do", dest="will_do", help="what you'll do with the answer (worth-it gate)")
    ap.set_defaults(func=cmd_add_prompt)

    rn = sub.add_parser("run", help="run the board on a prompt (THE engine call)")
    rn.add_argument("--agenda", required=True)
    rn.add_argument("--prompt", required=True)
    rn.add_argument("--strict", action="store_true")
    rn.set_defaults(func=cmd_run)

    ad = sub.add_parser("address", help="mark a prompt addressed (the CESE gate)")
    ad.add_argument("--agenda", required=True)
    ad.add_argument("--prompt", required=True)
    ad.add_argument("--action", required=True)
    ad.set_defaults(func=cmd_address)

    st = sub.add_parser("stage", help="stage a deliberated prompt as an Atlas decision record")
    st.add_argument("--agenda", required=True)
    st.add_argument("--prompt", required=True)
    st.set_defaults(func=cmd_stage)

    sh = sub.add_parser("show", help="read an agenda or a prompt record")
    sh.add_argument("--agenda", required=True)
    sh.add_argument("--prompt")
    sh.set_defaults(func=cmd_show)

    return p


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
