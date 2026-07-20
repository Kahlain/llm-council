"""
Generate the board member portraits -- purple background, DISTINCT faces.

Adapts the fleet's v2.6 portrait spec (scripts/portrait-gen/generate-portrait.py
in the Karine brain): strict portrait geometry + the natural-skin-not-tinted
guard + a forbidden-token abort gate, but reads from the BOARD's persona profiles
(the board members are not registered agents) and uses a fixed PURPLE board
background instead of an engine color.

The fix this version carries: EXPLICIT distinct heritage / gender / age / hair /
build per member. The earlier version produced same-looking faces because it did
not vary these. Each member now has a concrete, distinct physical descriptor so
the seven portraits read as seven different people.

Model: google/gemini-3-pro-image (Nano Banana Pro -- the fleet portrait model).
Uses the app's OPENROUTER_API_KEY. Cost ~$0.02-0.05 each. Re-runnable; pass ids
to regenerate a subset.

  uv run python scripts/generate_portraits.py            # all
  uv run python scripts/generate_portraits.py chair      # one
"""

import os
import sys
import json
import base64
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()
from backend import personas  # noqa: E402

API_KEY = os.getenv("OPENROUTER_API_KEY")
API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemini-3-pro-image"
OUT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "public" / "board-portraits"

PURPLE_NAME = "deep royal purple"
PURPLE_HEX = "#5A2E92"

# DISTINCT physical descriptors per seat -- the fix for the same-face problem.
# Each: heritage, gender, age band, hair, and a build/feature cue, chosen to be
# visibly different from every other member. (Names are in the profiles.)
LOOKS = {
    "market_strategist": {   # Elena Voss
        "desc": "a Scandinavian woman in her late 40s, sharp angular features, "
                "silver-blonde hair pulled back, pale complexion, direct piercing gaze",
        "expression": "direct steady gaze, composed and confident",
    },
    "systems_architect": {   # Rafael Okonkwo
        "desc": "a West-African man in his early 50s, warm dark-brown skin, "
                "close-cropped greying hair, a broad calm face, wire-frame glasses",
        "expression": "calm focused eyes, thoughtful neutral mouth",
    },
    "security_adversary": {  # Nadia Reyes
        "desc": "a Latina woman in her late 30s, olive skin, dark wavy shoulder-length "
                "hair, alert intense eyes, sharp cheekbones",
        "expression": "probing alert gaze, watchful",
    },
    "governance_auditor": {  # Marcus Feld
        "desc": "a Central-European man in his mid 50s, fair skin, thinning grey hair, "
                "a lean patient face, measured expression",
        "expression": "steady considered gaze, institutional composure",
    },
    "pragmatic_operator": {  # Grace Adeyemi
        "desc": "an East-African woman in her mid 40s, deep brown skin, natural short "
                "coily hair, a warm grounded face, approachable",
        "expression": "warm even gaze, plain-spoken confidence",
    },
    "sales_closer": {        # Diego Salvatore
        "desc": "a Mediterranean man in his early 40s, tanned skin, dark slicked-back "
                "hair, a charismatic square-jawed face, confident half-smile",
        "expression": "charismatic direct gaze, a hint of a closing smile",
    },
    "contrarian_wildcard": {  # The Wildcard
        "desc": "an androgynous figure of ambiguous heritage, 30s, face half-lit and "
                "half in shadow, unreadable, unconventional",
        "expression": "enigmatic, hard to read, half in shadow",
    },
    "chair": {               # Julian Marchetti
        "desc": "a distinguished man of mixed Italian heritage in his 50s, salt-and-pepper "
                "hair, a poised judicious face, quiet authority",
        "expression": "poised judicious gaze, decisive composure",
    },
}

FORBIDDEN = ["logo", "prop", "device", "holding", "scene", "hologram", "cyber",
             "illustration", "avatar", "futuristic"]


def build_prompt(member_id: str) -> str:
    # The FIRST-SET STYLE Mo preferred: warm editorial headshot, soft premium
    # studio light, board-of-advisors caliber -- NOT a clinical corporate ID photo.
    # The distinct per-member descriptor (heritage/gender/age/hair) is kept so
    # faces stay different (the same-face fix), but the framing/lighting is the
    # softer editorial style, not the stiff v2.6 geometry.
    look = LOOKS[member_id]
    return (
        f"Professional editorial headshot of {look['desc']}. Shoulders-up, centered, "
        f"looking toward camera. Soft, premium studio lighting, gentle and flattering. "
        f"Photorealistic, dignified, board-of-advisors caliber -- the quality of a "
        f"top magazine's executive portrait. "
        f"Background: a solid rich {PURPLE_NAME} studio backdrop, exact hex "
        f"{PURPLE_HEX}. The purple is the BACKDROP ONLY -- the person keeps completely "
        f"natural, realistic skin tones and natural hair color, never tinted toward "
        f"purple. A real color photograph of a real person against a purple studio "
        f"backdrop, not a duotone treatment. "
        f"Expression: {look['expression']}. Neutral professional attire. "
        f"A real photographic portrait, not an illustration. No text, no logos, no props."
    )


def sanity_check(prompt: str) -> None:
    low = prompt.lower()
    negations = ("no ", "not ", "without ", "never ")
    for tok in FORBIDDEN:
        idx = 0
        while (idx := low.find(tok, idx)) != -1:
            window = low[max(0, idx - 24):idx]
            if not any(n in window for n in negations):
                raise SystemExit(f"Constraint violation: '{tok}' used positively. Abort.")
            idx += len(tok)


def generate(member_id: str) -> bool:
    prompt = build_prompt(member_id)
    sanity_check(prompt)
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "modalities": ["image", "text"],
    }
    req = urllib.request.Request(
        API_URL, data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:5173",
            "X-Title": "Inocta AI Board",
        },
    )
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=120))
    except Exception as e:
        print(f"  {member_id}: REQUEST FAILED -- {e}")
        return False
    try:
        images = resp["choices"][0]["message"].get("images") or []
        if not images:
            print(f"  {member_id}: no image in response")
            return False
        b64 = images[0]["image_url"]["url"].split(",", 1)[1]
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / f"{member_id}.png"
        # SAFEGUARD (never destroy again): if a portrait already exists, back it
        # up to _prev/ before overwriting. The last regeneration is always
        # recoverable. (Portraits are also committed to git going forward.)
        if out.exists():
            prev_dir = OUT_DIR / "_prev"
            prev_dir.mkdir(exist_ok=True)
            (prev_dir / f"{member_id}.png").write_bytes(out.read_bytes())
        out.write_bytes(base64.b64decode(b64))
        print(f"  {member_id}: OK -> {out.name} ({out.stat().st_size // 1024} KB)")
        return True
    except (KeyError, IndexError, ValueError) as e:
        print(f"  {member_id}: parse failed -- {e}")
        return False


def main():
    if not API_KEY:
        print("OPENROUTER_API_KEY not set"); sys.exit(1)
    ids = [m["id"] for m in personas.get_board()] + [personas.get_chair()["id"]]
    only = sys.argv[1:] if len(sys.argv) > 1 else ids
    print(f"Generating {len(only)} portrait(s) via {MODEL} (purple bg, distinct faces)")
    ok = sum(generate(m) for m in only)
    print(f"Done: {ok}/{len(only)}")


if __name__ == "__main__":
    main()
