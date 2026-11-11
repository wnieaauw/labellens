"""explain_additive: retrieval over the local additives knowledge base (data/additives_kb.json).

A query is an E-number ("E471", "e 330", "INS 621"), an OFF tag ("en:e322") or a name in English
or Chinese ("soy lecithin", "谷氨酸钠"). E-numbers match exactly; names match by token overlap
and fuzzy similarity. Only retrieved entries reach the model.
"""
import difflib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KB_PATH = os.path.join(HERE, "data", "additives_kb.json")

KB = []
if os.path.exists(KB_PATH):
    with open(KB_PATH, encoding="utf-8") as f:
        KB = json.load(f)["additives"]
BY_E = {a["e_number"].lower(): a for a in KB}


def _e_number(query):
    m = re.search(r"(?:\b|^)(?:en:)?(?:e|ins)\s*-?\s*(\d{3,4}[a-z]?)", query.lower())
    return f"e{m.group(1)}" if m else None


def search(query, k=3):
    """Return up to k KB entries for the query, best first."""
    q = query.strip()
    e = _e_number(q)
    if e:
        hit = BY_E.get(e) or BY_E.get(re.sub(r"[a-z]$", "", e))
        return [hit] if hit else []
    ql = q.lower()
    scored = []
    for a in KB:
        names = [a["name_en"].lower()] + ([a["name_zh"]] if a["name_zh"] else [])
        best = 0.0
        for n in names:
            if ql == n:
                best = 1.0
            elif ql in n or (len(n) >= 2 and n in ql):
                best = max(best, 0.9)
            else:
                best = max(best, difflib.SequenceMatcher(None, ql, n).ratio())
        scored.append((best, a))
    scored.sort(key=lambda x: -x[0])
    return [a for s, a in scored[:k] if s >= 0.6]
