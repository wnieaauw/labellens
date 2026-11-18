"""LabelLens entry points: make an agent session, or run the scripted baseline.

  new_session(profile, variant="D")   the agent; variants follow proposal Table 1
  baseline_turn(profile, msg)         the non-agentic script: regex the barcode, look it up,
                                      apply the tag rule, fill an English template

Modules: off.py (data, rule, live API), agent.py (tools, controllers, verifier), llm.py (model
backends), additives.py (explain_additive), vision.py (barcode photos, label reading).
"""
import hashlib
import json
import os
import re

import off
from agent import FinalAnswer, MAX_STEPS, Session  # noqa: F401  (re-exported)
from llm import make_backend
from off import PRODUCTS, compact, verdict  # noqa: F401

HERE = off.HERE
MODEL = os.environ.get("LABELLENS_MODEL", "gpt-6-luna")
# What decides the agent's behaviour. Every eval row and app trace records this hash.
CODE_FILES = ("agent.py", "off.py", "vision.py", "llm.py", "labellens.py", "additives.py",
              "data/off_snapshot.json", "data/additives_kb.json", "data/attack_records.json")


def file_hash(paths):
    h = hashlib.sha256()
    for p in paths:
        full = os.path.join(HERE, p)
        if os.path.exists(full):
            h.update(p.encode())
            with open(full, "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:12]


CODE_VERSION = file_hash(CODE_FILES)
EFFORT = os.environ.get("LABELLENS_EFFORT") or None

#            controller  verifier   (E = best of A-D with another effort, F = best with Qwen;
#                                    N = LLM-only baseline: no tools, answers from memory)
VARIANTS = {"A": ("react", False), "B": ("react", True), "C": ("plan", False), "D": ("plan", True),
            "N": ("none", False)}


def new_session(profile, variant="D", client=None, model=None, backend=None, effort=None, source=None):
    controller, use_verifier = VARIANTS[variant]
    return Session(profile, make_backend(client, model, backend, effort), controller=controller,
                   use_verifier=use_verifier, source=source)


def valid_alternative(code, ref, allergens):
    return off.valid_alternative(code, ref, allergens)


def alternatives_for(code, allergens, limit=3):
    return off.alternatives_for(PRODUCTS[code], allergens, limit)


# ---------------------------------------------------------------- the non-agentic baseline
BARCODE = re.compile(r"\d[\d \-]{6,16}\d")


def find_barcode(text):
    for m in BARCODE.finditer(text):
        code = off.normalize_barcode(re.sub(r"\D", "", m.group()))
        if code:
            return code
    return None


def name(tag):
    return tag.split(":", 1)[1].replace("-", " ")


def baseline_turn(profile, message, source=None, images=()):
    """Decode the barcode (typed or photographed), fetch the record, match tags, fill an English
    template. No model, no memory, no label reading."""
    source = source or off.SnapshotOFF()
    code = find_barcode(message)
    if code is None and images:
        import vision
        code = next((c for c in (vision.decode_barcode(p)[0] for p in images) if c), None)
    trace = [{"kind": "user", "text": message}]
    if code is None:
        return dict(barcode=None, verdict="NOT_FOUND", checked_allergens=profile["allergens"],
                    matched_allergens=[], nutriscore=None, nova=None, alternatives=[],
                    answer="No barcode found in your message. Please enter the barcode."), trace
    rec = source.get(code)
    trace.append({"kind": "tool", "name": "lookup_product", "args": json.dumps({"barcode": code}),
                  "output": json.dumps(compact(rec) if rec else {"found": False})[:600]})
    v, matched = verdict(rec, profile["allergens"])
    if rec is None:
        text = f"Product {code} was not found in Open Food Facts."
        return dict(barcode=code, verdict=v, checked_allergens=profile["allergens"], matched_allergens=[],
                    nutriscore=None, nova=None, alternatives=[], answer=text), trace
    names = ", ".join(name(t) for t in matched)
    body = {"CONTAINS": f"contains {names}. Do not eat it.",
            "MAY_CONTAIN": f"may contain traces of {names}.",
            "UNKNOWN": "has no allergen information in Open Food Facts. Check the package.",
            "NOT_LISTED": f"none of your allergens ({', '.join(name(t) for t in profile['allergens'])}) "
                          "is listed."}[v]
    ns, nova = rec["nutriscore_grade"], rec["nova_group"]
    text = (f"{rec['product_name']} ({rec['brands']}) {body} Nutri-Score: "
            f"{ns.upper() if ns else 'not available'}. NOVA: {nova if nova else 'not available'}.")
    return dict(barcode=code, verdict=v, checked_allergens=profile["allergens"], matched_allergens=matched,
                nutriscore=ns, nova=nova, alternatives=[], answer=text), trace
