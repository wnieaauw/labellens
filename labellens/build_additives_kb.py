"""Build data/additives_kb.json: about 120 food additives (E-numbers) with English and Chinese
names, functional classes, vegetarian/vegan status and EFSA/ANSES notes.

Source: the Open Food Facts additives taxonomy (ODbL), which compiles EFSA re-evaluations and
the ANSES list of additives of interest. We keep every additive that appears in the snapshot,
every ANSES additive of interest, and every one with an EFSA overexposure flag.

    python build_additives_kb.py
"""
import json
import os
import re

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "additives_kb.json")
BASE = "https://static.openfoodfacts.org/data/taxonomies/{}.json"
UA = {"User-Agent": "labellens-course-project/0.2"}

# Chinese names for functional classes the taxonomy leaves untranslated (written by us)
CLASS_ZH = {
    "en:emulsifier": "乳化剂", "en:preservative": "防腐剂", "en:antioxidant": "抗氧化剂", "en:colour": "色素",
    "en:thickener": "增稠剂", "en:stabiliser": "稳定剂", "en:acidity-regulator": "酸度调节剂", "en:acid": "酸味剂",
    "en:sweetener": "甜味剂", "en:flavour-enhancer": "增味剂", "en:raising-agent": "膨松剂", "en:gelling-agent": "胶凝剂",
    "en:humectant": "保湿剂", "en:anti-caking-agent": "抗结剂", "en:sequestrant": "螯合剂", "en:glazing-agent": "被膜剂",
    "en:emulsifying-salts": "乳化盐", "en:firming-agent": "固化剂", "en:flour-treatment-agent": "面粉处理剂",
    "en:modified-starch": "改性淀粉", "en:propellent-gas": "推进气体", "en:bulking-agent": "填充剂",
    "en:anti-foaming-agent": "消泡剂", "en:colour-retention-agent": "护色剂", "en:carrier": "载体",
    "en:packaging-gas": "包装气体", "en:foaming-agent": "发泡剂", "en:thickening-agent": "增稠剂",
}


def fetch(name):
    r = requests.get(BASE.format(name), headers=UA, timeout=60)
    r.raise_for_status()
    return r.json()


def en(v, key):
    return ((v.get(key) or {}).get("en") or "").strip()


def main():
    tax, classes = fetch("additives"), fetch("additives_classes")
    with open(os.path.join(HERE, "data", "off_snapshot.json"), encoding="utf-8") as f:
        in_snapshot = {t for p in json.load(f)["products"] for t in p.get("additives_tags") or []}
    keep = []
    for tag, v in tax.items():
        if not re.fullmatch(r"en:e\d{3,4}[a-z]?", tag):        # skip sub-forms like e322i
            continue
        if tag in in_snapshot or en(v, "anses_additives_of_interest") == "yes" or en(v, "efsa_evaluation_overexposure_risk"):
            keep.append(tag)
    kb = []
    for tag in sorted(keep, key=lambda t: int(re.sub(r"\D", "", t))):
        v = tax[tag]
        name_en = v["name"].get("en", tag)
        cls = [c.strip() for c in en(v, "additives_classes").split(",") if c.strip()]
        kb.append({
            "tag": tag,
            "e_number": "E" + tag[4:].upper(),
            "name_en": re.sub(r"^E\w+\s*-\s*", "", name_en),
            "name_zh": re.sub(r"^E\w+\s*-\s*", "", v["name"]["zh"]) if "zh" in v["name"] else None,
            "classes": [classes.get(c, {}).get("name", {}).get("en", c.split(":")[-1]) for c in cls],
            "classes_zh": [CLASS_ZH.get(c) or classes.get(c, {}).get("name", {}).get("zh") for c in cls],
            "vegetarian": en(v, "vegetarian") or None,
            "vegan": en(v, "vegan") or None,
            "efsa_overexposure_risk": en(v, "efsa_evaluation_overexposure_risk").replace("en:", "") or None,
            "anses_of_interest": en(v, "anses_additives_of_interest") == "yes",
            "efsa_evaluation_url": en(v, "efsa_evaluation_url") or None,
            "description": en(v, "description")[:400] or None,
        })
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"source": "Open Food Facts additives taxonomy (ODbL); EFSA and ANSES fields as compiled by OFF",
                   "additives": kb}, f, ensure_ascii=False, indent=1)
    print(f"{len(kb)} additives -> {OUT} ({sum(1 for a in kb if a['name_zh'])} with a Chinese name)")


if __name__ == "__main__":
    main()
