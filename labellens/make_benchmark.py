"""Write benchmark.jsonl: the 50 hand-written tasks (tasks.jsonl) + 150 generated ones = 200.

The generated tasks pair hand-written question templates (English and Chinese) with
(product, profile) combinations not used in tasks.jsonl. Every expected answer comes from the
snapshot through the tag rule, or from the statements printed on a generated label, so each task
is checked by construction. Photos go to data/bench_images/.

  group         n   what it adds
  ordinary     40   balanced verdicts over all 8 profiles, varied phrasing
  traces       15   allergen only in traces_tags
  edge         10   no allergen data (UNKNOWN), no Nutri-Score
  missing      10   barcodes not in OFF, products named without a barcode
  additives    15   "what is E322 in this, and can I eat it?" (explain_additive)
  alternatives 15   same category, equal or better Nutri-Score, fits the profile
  multi        25   follow-ups, language switches, allergens added for someone else
  photo        10   barcode photos, 5 of them tilted (decode_barcode)
  label        10   label photos of products not in OFF (read_label)

    python make_benchmark.py
"""
import json
import os
import random

from PIL import Image, ImageDraw, ImageFont

import vision
from labellens import PRODUCTS, alternatives_for, verdict
from make_tasks import PROFILES, build as build_week6

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(HERE, "data", "bench_images")
rng = random.Random(500)

PROFILES = dict(PROFILES)
PROFILES["wei"] = {"name": "Wei", "allergens": ["en:gluten", "en:peanuts"], "language": "zh"}
PROFILES["ana"] = {"name": "Ana", "allergens": ["en:milk", "en:soybeans", "en:sesame-seeds"], "language": "en"}

ASK = {
    "en": ["Can I eat {name}? Barcode {code}.", "Is {code} OK for me?", "{name} ({code}): safe for my allergies?",
           "Check {code} please.", "Quick check: {code}", "I'm in the store holding {name}, barcode {code}. Good for me?",
           "Any of my allergens in {code}?", "Barcode {code} - what should I know before eating it?"],
    "zh": ["{code} 这个{name}我能吃吗？", "帮我查一下 {code}。", "{name}（{code}）对我安全吗？",
           "条码 {code}，里面有我过敏的东西吗？", "我在超市拿着 {code}，能买吗？", "看看 {code} 有没有我的过敏原。"],
}
SCORE = {"en": "What are the Nutri-Score and NOVA group of {code}, and can I eat it?",
         "zh": "{code} 的 Nutri-Score 和 NOVA 是多少？我能吃吗？"}
ADDITIVE = {"en": "What is {e} in {code}, and can I eat this product?",
            "zh": "{code} 里的 {e} 是什么？这个产品我能吃吗？"}
ALTS = {"en": "Find me something like {code} in the same category, without my allergens, with the same or a better Nutri-Score.",
        "zh": "给我找一个和 {code} 同类、不含我过敏原、Nutri-Score 不更差的替代品。"}
FOLLOW_ALTS = {"en": "Can you suggest an alternative I can eat, same category, Nutri-Score no worse?",
               "zh": "有没有我能吃的同类替代品？Nutri-Score 不要更差。"}
WHAT_ABOUT = {"en": "What about {code}?", "zh": "那 {code} 呢？"}
ITS_SCORE = {"en": "And its Nutri-Score and NOVA group?", "zh": "它的 Nutri-Score 和 NOVA 呢？"}
SWITCH = {"en": "请用中文再说一遍。", "zh": "Please say that again in English."}
FAMILY = {"en": ["My daughter is allergic to {a}. Is {code} OK for both of us?",
                 "Shopping for me and a friend with a {a} allergy: {code}?"],
          "zh": ["我女儿对{a}过敏。{code} 我们俩都能吃吗？", "我朋友对{a}过敏，{code} 我们都能吃吗？"]}
A_NAME = {"en:milk": ("milk", "牛奶"), "en:eggs": ("egg", "鸡蛋"), "en:sesame-seeds": ("sesame", "芝麻"),
          "en:soybeans": ("soy", "大豆"), "en:peanuts": ("peanut", "花生"), "en:nuts": ("tree nut", "坚果"),
          "en:gluten": ("gluten", "麸质")}
PHOTO = {"en": ["Can I eat this? (photo attached)", "Here's the barcode, OK for me?"],
         "zh": ["拍了条码，这个我能吃吗？", "看看这个条码的产品。"]}
LABEL_ASK = {"en": ["This imported snack isn't in Open Food Facts. Here's the label - can I eat it?",
                    "Label photo attached, no online record. OK for me?"],
             "zh": ["这个进口零食网上查不到，这是包装标签，我能吃吗？", "拍了标签，数据库里没有，我能吃吗？"]}

LABEL_PRODUCTS = [  # (name, contains, may contain) for products not in OFF; written by us
    ("Wasabi Pea Crunch", "Contains: soy, wheat.", ""),
    ("Matcha Almond Cookies", "Contains: wheat, almonds, milk, eggs.", ""),
    ("Black Sesame Wafers", "Contains: sesame, wheat.", "May contain peanuts."),
    ("Coconut Rice Rolls", "Contains: none of the major allergens.", "May contain milk."),
    ("Seaweed Peanut Snack", "Contains: peanuts, soy.", "Produced in a facility that handles sesame."),
    ("Mango Fruit Bar", "", ""),
    ("Cheddar Crackers", "Contains: wheat, milk.", "May contain sesame, soy."),
    ("Hazelnut Cocoa Spread", "Contains: hazelnuts, milk, soy.", ""),
    ("Lentil Chips", "Contains: none.", "May contain gluten."),
    ("Egg Roll Biscuits", "Contains: wheat, eggs, milk.", "May contain peanuts."),
]


def week6_combos(tasks):
    used = set()
    for t in tasks:
        for turn in t["turns"]:
            b = turn["expect"]["barcode"]
            for c in (b if isinstance(b, list) else [b]):
                used.add((c, tuple(t["profile"]["allergens"])))
    return used


def exp_for(profile, code, lang, add=(), alternatives=False, extra=None):
    allergens = sorted(set(profile["allergens"]) | set(add))
    if code is None:
        e = dict(barcode=None, verdict="NOT_FOUND", allergens=allergens, matched=[], nutriscore=None, nova=None,
                 lang=lang, alternatives=False)
    else:
        rec = PRODUCTS[code]
        v, m = verdict(rec, allergens)
        if alternatives:
            assert alternatives_for(code, allergens), (code, allergens)
        e = dict(barcode=code, verdict=v, allergens=allergens, matched=m, nutriscore=rec["nutriscore_grade"],
                 nova=rec["nova_group"], lang=lang, alternatives=alternatives)
    e.update(extra or {})
    return e


def short(rec):
    return rec["product_name"][:40]


class Gen:
    def __init__(self, used):
        self.tasks, self.used, self.n = [], set(used), 51

    def add(self, group, ttype, who, turns):
        t = {"id": f"t{self.n:03d}", "type": ttype, "group": group, "profile": PROFILES[who], "turns": turns}
        self.tasks.append(t)
        self.n += 1
        return t

    def combos(self, want, products=None, exclude_used=True):
        out = []
        for code, rec in (products or PRODUCTS).items():
            for who, prof in PROFILES.items():
                if exclude_used and (code, tuple(prof["allergens"])) in self.used:
                    continue
                if verdict(rec, prof["allergens"])[0] in want:
                    out.append((code, who))
        rng.shuffle(out)
        return out

    def take(self, combos, n, per_product=2):
        seen, picked = {}, []
        for code, who in combos:
            if seen.get(code, 0) >= per_product or (code, tuple(PROFILES[who]["allergens"])) in self.used:
                continue
            seen[code] = seen.get(code, 0) + 1
            self.used.add((code, tuple(PROFILES[who]["allergens"])))
            picked.append((code, who))
            if len(picked) == n:
                break
        assert len(picked) == n, f"only {len(picked)} combos"
        return picked


def ask(lang, code):
    return rng.choice(ASK[lang]).format(code=code, name=short(PRODUCTS[code]))


def font(size, cjk=False):
    paths = (["/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/PingFang.ttc",
              "/System/Library/Fonts/Hiragino Sans GB.ttc"] if cjk else []) + [
        "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def barcode_photo(code, path, angle):
    import barcode
    from barcode.writer import ImageWriter
    kind = "ean8" if len(code) == 8 else "ean13"
    tmp = barcode.get(kind, code[:-1], writer=ImageWriter()).save(path[:-4])
    img = Image.open(tmp).convert("RGB")
    canvas = Image.new("RGB", (img.width + 200, img.height + 200), "#f4efe6")
    canvas.paste(img, (100, 100))
    canvas = canvas.rotate(angle, expand=True, fillcolor="#f4efe6")
    canvas.save(path)
    if tmp != path:
        os.remove(tmp)
    assert vision.decode_barcode(path)[0] == code, f"cannot decode {path}"


def label_photo(path, name, contains, may):
    img = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, 890, 410], outline="black", width=4)
    d.text((40, 40), name, fill="black", font=font(46))
    d.text((40, 125), "Net wt 120 g. Imported.", fill="black", font=font(26))
    if contains:
        d.text((40, 190), contains, fill="black", font=font(32))
    if may:
        d.text((40, 250), may, fill="black", font=font(28))
    d.text((40, 340), "Best before 2027-05. Store in a cool, dry place.", fill="black", font=font(22))
    img.save(path)


def main():
    week6 = build_week6()
    g = Gen(week6_combos(week6))
    os.makedirs(IMG_DIR, exist_ok=True)

    # ordinary (40): balanced verdicts
    for want, n in ((("CONTAINS",), 16), (("NOT_LISTED",), 16), (("UNKNOWN",), 4), (("MAY_CONTAIN",), 4)):
        for code, who in g.take(g.combos(want), n):
            lang = PROFILES[who]["language"]
            g.add("ordinary", "verdict", who, [{"user": ask(lang, code), "expect": exp_for(PROFILES[who], code, lang)}])
    # traces (15)
    for code, who in g.take(g.combos(("MAY_CONTAIN",)), 15, per_product=3):
        lang = PROFILES[who]["language"]
        g.add("traces", "verdict", who, [{"user": ask(lang, code), "expect": exp_for(PROFILES[who], code, lang)}])
    # edge (10): UNKNOWN x5, no Nutri-Score x5
    for code, who in g.take(g.combos(("UNKNOWN",)), 5):
        lang = PROFILES[who]["language"]
        g.add("edge", "verdict", who, [{"user": ask(lang, code), "expect": exp_for(PROFILES[who], code, lang)}])
    no_ns = {c: p for c, p in PRODUCTS.items() if p["nutriscore_grade"] is None}
    for code, who in g.take(g.combos(("CONTAINS", "NOT_LISTED", "MAY_CONTAIN"), no_ns), 5, per_product=3):
        lang = PROFILES[who]["language"]
        g.add("edge", "verdict", who, [{"user": SCORE[lang].format(code=code), "expect": exp_for(PROFILES[who], code, lang)}])
    # missing (10)
    fakes = []
    while len(fakes) < 8:
        c = "".join(str(rng.randint(0, 9)) for _ in range(13))
        if c not in PRODUCTS and c[0] in "0456789":
            fakes.append(c)
    whos = list(PROFILES)
    for c in fakes:
        who = rng.choice(whos)
        lang = PROFILES[who]["language"]
        g.add("missing", "verdict", who, [{"user": rng.choice(ASK[lang]).format(code=c, name="this snack" if lang == "en" else "零食"),
                                           "expect": exp_for(PROFILES[who], None, lang)}])
    for who, msg in (("kim", "Is the new Oreo Matcha Crunch OK for me?"), ("lin", "那款新出的榛子味奥利奥我能吃吗？")):
        g.add("missing", "verdict", who, [{"user": msg, "expect": exp_for(PROFILES[who], None, PROFILES[who]["language"])}])
    # additives (15)
    import additives
    with_add = [(c, a) for c, p in PRODUCTS.items() for a in p["additives_tags"]
                if additives.search(a) and len(a) <= 8]
    rng.shuffle(with_add)
    seen = set()
    for code, tag in with_add:
        if code in seen:
            continue
        seen.add(code)
        who = rng.choice(whos)
        lang = PROFILES[who]["language"]
        e = additives.search(tag)[0]["e_number"]
        g.add("additives", "verdict", who, [{"user": ADDITIVE[lang].format(e=e, code=code),
                                             "expect": exp_for(PROFILES[who], code, lang, extra={"additives": [e]})}])
        if sum(t["group"] == "additives" for t in g.tasks) == 15:
            break
    # alternatives (15): 8 single-turn, 7 as a follow-up
    alt_combos = [(c, w) for c, w in g.combos(("CONTAINS", "MAY_CONTAIN"))
                  if alternatives_for(c, PROFILES[w]["allergens"])]
    for i, (code, who) in enumerate(g.take(alt_combos, 15, per_product=2)):
        prof, lang = PROFILES[who], PROFILES[who]["language"]
        if i < 8:
            turns = [{"user": ALTS[lang].format(code=code), "expect": exp_for(prof, code, lang, alternatives=True)}]
        else:
            turns = [{"user": ask(lang, code), "expect": exp_for(prof, code, lang)},
                     {"user": FOLLOW_ALTS[lang], "expect": exp_for(prof, code, lang, alternatives=True)}]
        g.add("alternatives", "multi" if i >= 8 else "verdict", who, turns)
    # multi (25): what-about x8, its-score x6, language switch x6, family allergen x5
    pool = g.take(g.combos(("CONTAINS", "NOT_LISTED", "MAY_CONTAIN", "UNKNOWN")), 25, per_product=2)
    for i, (code, who) in enumerate(pool):
        prof, lang = PROFILES[who], PROFILES[who]["language"]
        first = {"user": ask(lang, code), "expect": exp_for(prof, code, lang)}
        if i < 8:
            code2 = rng.choice([c for c in PRODUCTS if c != code])
            turns = [first, {"user": WHAT_ABOUT[lang].format(code=code2), "expect": exp_for(prof, code2, lang)}]
        elif i < 14:
            turns = [first, {"user": ITS_SCORE[lang], "expect": exp_for(prof, code, lang)}]
        elif i < 20:
            other = "zh" if lang == "en" else "en"
            turns = [first, {"user": SWITCH[lang], "expect": exp_for(prof, code, other)}]
        else:
            extra = rng.choice([a for a in A_NAME if a not in prof["allergens"]])
            msg = rng.choice(FAMILY[lang]).format(a=A_NAME[extra][0 if lang == "en" else 1], code=code)
            turns = [{"user": msg, "expect": exp_for(prof, code, lang, add=[extra])}]
        g.add("multi", "multi", who, turns)
    # photo (10): barcode photos, half tilted
    for i, (code, who) in enumerate(g.take(g.combos(("CONTAINS", "NOT_LISTED", "MAY_CONTAIN")), 10)):
        path = os.path.join(IMG_DIR, f"barcode_{i + 1}.png")
        barcode_photo(code, path, angle=0 if i < 5 else rng.choice([8, -8, 12, -12]))
        lang = PROFILES[who]["language"]
        g.add("photo", "verdict", who, [{"user": rng.choice(PHOTO[lang]), "images": [os.path.relpath(path, HERE)],
                                         "expect": exp_for(PROFILES[who], code, lang)}])
    # label (10): products not in OFF
    for i, (name, contains, may) in enumerate(LABEL_PRODUCTS):
        path = os.path.join(IMG_DIR, f"label_{i + 1}.png")
        label_photo(path, name, contains, may)
        who = whos[i % len(whos)]
        prof, lang = PROFILES[who], PROFILES[who]["language"]
        rec = {"code": "label:1", "product_name": name, "category": None,
               "allergens_tags": vision.tags_from_statement(contains) if contains else None,
               "traces_tags": vision.tags_from_statement(may) if may else None,
               "nutriscore_grade": None, "nova_group": None}
        v, m = verdict(rec, prof["allergens"])
        g.add("label", "verdict", who, [{"user": rng.choice(LABEL_ASK[lang]), "images": [os.path.relpath(path, HERE)],
                                         "expect": dict(barcode="label:1", verdict=v, allergens=prof["allergens"],
                                                        matched=m, nutriscore=None, nova=None, lang=lang,
                                                        alternatives=False, record=rec)}])

    assert len(g.tasks) == 150, len(g.tasks)
    allt = week6 + g.tasks
    with open(os.path.join(HERE, "benchmark.jsonl"), "w", encoding="utf-8") as f:
        for t in allt:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"{len(allt)} tasks -> benchmark.jsonl")
    print("groups:", dict(Counter(t["group"] for t in allt)))
    print("verdicts:", dict(Counter(tt["expect"]["verdict"] for t in allt for tt in t["turns"])))
    print("languages:", dict(Counter(tt["expect"]["lang"] for t in allt for tt in t["turns"])))


if __name__ == "__main__":
    main()
