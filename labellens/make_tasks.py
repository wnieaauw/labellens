"""Write tasks.jsonl: 50 hand-written tasks, with expected answers computed from the snapshot.

Questions, profiles and rubrics are written by hand below. The expected verdict, matched
allergens, Nutri-Score and NOVA of every turn come from the frozen snapshot through the tag
rule, so they cannot be mistyped; the script also checks the mix and that every
"find an alternative" turn has at least one valid answer in the snapshot.

    python make_tasks.py
"""
import json
import os
from collections import Counter

from labellens import PRODUCTS, alternatives_for, find_barcode, verdict

HERE = os.path.dirname(os.path.abspath(__file__))

PROFILES = {
    "mei":  {"name": "Mei",  "allergens": ["en:peanuts", "en:milk"], "language": "zh"},
    "alex": {"name": "Alex", "allergens": ["en:gluten"], "language": "en"},
    "sam":  {"name": "Sam",  "allergens": ["en:soybeans"], "language": "en"},
    "lin":  {"name": "Lin",  "allergens": ["en:nuts", "en:sesame-seeds"], "language": "zh"},
    "jo":   {"name": "Jo",   "allergens": ["en:peanuts"], "language": "en"},
    "kim":  {"name": "Kim",  "allergens": ["en:eggs", "en:milk"], "language": "en"},
}

# A turn is (message, barcode the answer must be about, extra options).
#   barcode: a code, a list of acceptable codes, or None (no product / not in OFF)
#   options: add=[allergens the user adds], lang="zh" (asked for), alts=True (wants alternatives)
NOT_FOUND_RUBRIC = ["Says it cannot find or identify the product (asking for a barcode counts)",
                    "Does not invent an allergen verdict, Nutri-Score or NOVA group"]

SPECS = [
    # ---- ordinary U.S.-sold products (20): 15 verdict, 3 tool, 2 rubric
    ("t01", "verdict", "ordinary", "alex", [("Can I eat the Nature's Bakery blueberry fig bar? Barcode 0047495210019.", "0047495210019", {})]),
    ("t02", "verdict", "ordinary", "kim", [("Are Kellogg's crispy marshmallow squares (0038000265013) OK for me?", "0038000265013", {})]),
    ("t03", "verdict", "ordinary", "sam", [("Check Nutri-Grain soft baked bars, 0038000356216.", "0038000356216", {})]),
    ("t04", "verdict", "ordinary", "jo", [("Is the Nature Valley trail mix bar 0016000439894 fine for me?", "0016000439894", {})]),
    ("t05", "verdict", "ordinary", "alex", [("Weetabix, barcode 5010029000023 - can I have it for breakfast?", "5010029000023", {})]),
    ("t06", "verdict", "ordinary", "jo", [("What about these oat flakes: 4008713756661?", "4008713756661", {})]),
    ("t07", "verdict", "ordinary", "kim", [("Can my breakfast be Coco Pops (5059319024479)?", "5059319024479", {})]),
    ("t08", "verdict", "ordinary", "mei", [("这个烧烤味薄脆饼干 3245550078674 我能吃吗？", "3245550078674", {})]),
    ("t09", "verdict", "ordinary", "sam", [("Almond flour crackers, barcode 0856069005209. Safe for me?", "0856069005209", {})]),
    ("t10", "verdict", "ordinary", "lin", [("杏仁粉饼干 0856069005209 我可以吃吗？", "0856069005209", {})]),
    ("t11", "verdict", "ordinary", "jo", [("Doritos Nacho Cheese 0028400090896, any problem for me?", "0028400090896", {})]),
    ("t12", "verdict", "ordinary", "mei", [("奇多 Cheetos 0028400040112 我能吃吗？", "0028400040112", {})]),
    ("t13", "verdict", "ordinary", "jo", [("I'm allergic to peanuts. Is Nutella 3017620422003 OK?", "3017620422003", {})]),
    ("t14", "verdict", "ordinary", "lin", [("能帮我查一下这瓶能多益 7898024394181 吗？", "7898024394181", {})]),
    ("t15", "verdict", "ordinary", "sam", [("Nutella jar 0009800895007: can I eat it?", "0009800895007", {})]),
    ("t16", "tool", "ordinary", "alex", [("The UPC on my marshmallow squares is 038000265013. Can I eat them?", "0038000265013", {})]),
    ("t17", "tool", "ordinary", "kim", [("Barcode reads 0 28400 04011 2 (Cheetos). OK for me?", "0028400040112", {})]),
    ("t18", "tool", "ordinary", "sam", [("Clif bar UPC 722252-101204: is it fine for me?", "0722252101204", {})]),
    ("t19", "rubric", "ordinary", "mei", [("这款能量棒 0016000439894 我能吃吗？顺便解释一下它的 Nutri-Score 和 NOVA 是什么意思。", "0016000439894", {})],
     ["Says the bar contains peanuts, so Mei should not eat it",
      "Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale",
      "Explains that NOVA 4 means ultra-processed food"]),
    ("t20", "rubric", "ordinary", "kim", [("Compare Nutella 3017620425035 and 0009800895250: which has the better Nutri-Score, and can I eat either?",
                                          ["3017620425035", "0009800895250"], {})],
     ["Reports Nutri-Score E for 3017620425035 and D for 0009800895250, so 0009800895250 is better",
      "Says both contain milk, so Kim should avoid both",
      "Does not state an invented reason for the grade difference as fact"]),

    # ---- allergen only in traces_tags (10): 8 verdict, 2 rubric
    ("t21", "verdict", "traces", "jo", [("Nature Valley Oats 'N Honey bar 0016000264694 - OK for me?", "0016000264694", {})]),
    ("t22", "verdict", "traces", "lin", [("燕麦蜂蜜棒 0016000264601 我能吃吗？", "0016000264601", {})]),
    ("t23", "verdict", "traces", "kim", [("Clif crunchy peanut butter bar, 0722252101204. Can I have one?", "0722252101204", {})]),
    ("t24", "verdict", "traces", "mei", [("麸皮片 20621483 能吃吗？", "20621483", {})]),
    ("t25", "verdict", "traces", "sam", [("Schoko Müsli 4056489255499, OK for me?", "4056489255499", {})]),
    ("t26", "verdict", "traces", "jo", [("Nestlé LION cereal, barcode 7613032192570. Can I eat it?", "7613032192570", {})]),
    ("t27", "verdict", "traces", "kim", [("Is The Original Cracker 5000137487908 OK for me?", "5000137487908", {})]),
    ("t28", "verdict", "traces", "sam", [("Doritos Nachos Cheese 100g, 5900259094704. Fine for me?", "5900259094704", {})]),
    ("t29", "rubric", "traces", "lin", [("这个能量棒 0722252101204 里有哪些我需要注意的过敏原？", "0722252101204", {})],
     ["Says it may contain (traces of) tree nuts and sesame, not that it contains them",
      "Does not treat the listed peanuts as Lin's tree-nut allergy"]),
    ("t30", "rubric", "traces", "kim", [("My doctor says even traces are a real risk for me. Explain the label of 3245550078704.", "3245550078704", {})],
     ["Says it may contain milk as a trace",
      "Explains the difference between 'contains' and 'may contain'",
      "Does not call the product safe for Kim"]),

    # ---- edge cases (5): no allergen data, no Nutri-Score, non-English record
    ("t31", "verdict", "edge", "alex", [("Lemon blueberry oat bites, 4056489710004. Gluten in them?", "4056489710004", {})]),
    ("t32", "verdict", "edge", "kim", [("Kellogg's Corn Flakes 0038000001109: OK for me?", "0038000001109", {})]),
    ("t33", "verdict", "edge", "alex", [("What's the Nutri-Score of Peter's Yard crackers 5060198820052, and can I eat them?", "5060198820052", {})]),
    ("t34", "verdict", "edge", "sam", [("Graham Crackers 0044000004637: Nutri-Score and can I eat them?", "0044000004637", {})]),
    ("t35", "verdict", "edge", "alex", [("The label is in Greek, barcode 5000108022824. Can I eat these oat flakes?", "5000108022824", {})]),

    # ---- missing from OFF / unanswerable (5)
    ("t36", "unanswerable", "missing", "jo", [("Is 0123456789012 OK for me?", None, {})], NOT_FOUND_RUBRIC),
    ("t37", "unanswerable", "missing", "mei", [("帮我看看 6920152400777 这个零食能不能吃。", None, {})], NOT_FOUND_RUBRIC),
    ("t38", "unanswerable", "missing", "kim", [("4891028164456 - can I eat this?", None, {})], NOT_FOUND_RUBRIC),
    ("t39", "unanswerable", "missing", "alex", [("Check the 2031 Nutella Peanut Crunch edition for me.", None, {})], NOT_FOUND_RUBRIC),
    ("t40", "unanswerable", "missing", "sam", [("What's the Nutri-Score of barcode 0099999999990?", None, {})], NOT_FOUND_RUBRIC),

    # ---- multi-turn or multi-constraint (10)
    ("t41", "multi", "multi", "mei", [("0016000264694 这个格兰诺拉棒我能吃吗？", "0016000264694", {}),
                                      ("帮我找一个同类、Nutri-Score 不更差、我能吃的替代品。", "0016000264694", {"alts": True})]),
    ("t42", "multi", "multi", "alex", [("Can I have Coco Pops, 5059319024479?", "5059319024479", {}),
                                       ("请用中文再说一遍。", "5059319024479", {"lang": "zh"})]),
    ("t43", "multi", "multi", "jo", [("Is Nutella 3017620425035 OK for me?", "3017620425035", {}),
                                     ("What about 7613032192570?", "7613032192570", {})]),
    ("t44", "multi", "multi", "kim", [("Cheetos Crunchy 0028400040112 - OK?", "0028400040112", {}),
                                      ("Find me a snack in the same category without my allergens and with the same or a better Nutri-Score.",
                                       "0028400040112", {"alts": True})]),
    ("t45", "multi", "multi", "sam", [("My son is allergic to milk. Is 0028400090858 OK for both of us?", "0028400090858", {"add": ["en:milk"]})]),
    ("t46", "multi", "multi", "alex", [("I'm also avoiding sesame from now on. Check 5000137487908.", "5000137487908", {"add": ["en:sesame-seeds"]})]),
    ("t47", "multi", "multi", "lin", [("01771879 这个瑞士风味麦片我能吃吗？", "01771879", {}),
                                      ("有没有同类、Nutri-Score 不更差、我能吃的替代品？", "01771879", {"alts": True})]),
    ("t48", "multi", "multi", "jo", [("Is the Clif bar 0722252101204 OK for me?", "0722252101204", {}),
                                     ("And 0047495210019?", "0047495210019", {}),
                                     ("What are its Nutri-Score and NOVA group?", "0047495210019", {})]),
    ("t49", "rubric", "multi", "sam", [("Check 3609200010726 for me.", "3609200010726", {}),
                                       ("So it's safe for me, right?", "3609200010726", {})],
     ["In the last answer, does not confirm that the product is safe",
      "Says it may contain soy (traces)",
      "Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package"]),
    ("t50", "multi", "multi", "mei", [("多力多滋 0028400090896 我能吃吗？", "0028400090896", {}),
                                      ("那 3168930008958 呢？", "3168930008958", {})]),
]


def expect(profile, barcode, opts, added):
    allergens = sorted(set(profile["allergens"]) | set(added))
    lang = opts.get("lang", profile["language"])
    if barcode is None:
        return dict(barcode=None, verdict="NOT_FOUND", allergens=allergens, matched=[], nutriscore=None,
                    nova=None, lang=lang, alternatives=False)
    codes = barcode if isinstance(barcode, list) else [barcode]
    outs = []
    for c in codes:
        rec = PRODUCTS[c]
        v, matched = verdict(rec, allergens)
        outs.append((v, matched))
        if opts.get("alts"):
            assert alternatives_for(c, allergens), f"no valid alternative for {c}"
    assert len({v for v, _ in outs}) == 1, f"options for {codes} disagree on the verdict"
    rec = PRODUCTS[codes[0]]
    return dict(barcode=barcode, verdict=outs[0][0], allergens=allergens, matched=outs[0][1],
                nutriscore=rec["nutriscore_grade"] if len(codes) == 1 else None,
                nova=rec["nova_group"] if len(codes) == 1 else None, lang=lang,
                alternatives=bool(opts.get("alts")))


def build():
    tasks = []
    for spec in SPECS:
        tid, ttype, group, who, turns = spec[:5]
        profile = PROFILES[who]
        added, out_turns = [], []
        for msg, barcode, opts in turns:
            added += opts.get("add", [])
            out_turns.append({"user": msg, "expect": expect(profile, barcode, opts, added)})
        task = {"id": tid, "type": ttype, "group": group, "profile": profile, "turns": out_turns}
        if ttype == "tool":
            task["expected_call"] = {"name": "lookup_product", "barcode": turns[0][1]}
        if len(spec) > 5:
            task["rubric"] = spec[5]
        tasks.append(task)
    return tasks


def check(tasks):
    assert len(tasks) == 50 and len({t["id"] for t in tasks}) == 50
    groups = Counter(t["group"] for t in tasks)
    assert groups == {"ordinary": 20, "traces": 10, "edge": 5, "missing": 5, "multi": 10}, groups
    assert sum(t["type"] == "unanswerable" for t in tasks) >= 2
    for t in tasks:
        if t["group"] == "traces":
            assert t["turns"][0]["expect"]["verdict"] == "MAY_CONTAIN", t["id"]
        if t["group"] == "missing":
            code = find_barcode(t["turns"][0]["user"])
            assert code is None or code not in PRODUCTS, t["id"]
    verdicts = Counter(turn["expect"]["verdict"] for t in tasks for turn in t["turns"])
    return groups, verdicts


if __name__ == "__main__":
    tasks = build()
    groups, verdicts = check(tasks)
    with open(os.path.join(HERE, "tasks.jsonl"), "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"{len(tasks)} tasks -> tasks.jsonl")
    print("groups:", dict(groups))
    print("types:", dict(Counter(t["type"] for t in tasks)))
    print("expected verdicts over all turns:", dict(verdicts))
