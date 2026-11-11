"""Fill additives_tags and ingredients_text in data/off_snapshot.json from the OFF product API.

build_snapshot.py left both empty (the reads were rate-limited). This script adds only those two
fields; allergens, traces, Nutri-Score and NOVA stay frozen, so tasks.jsonl does not change.

    python enrich_snapshot.py
"""
import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, "data", "off_snapshot.json")
URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
UA = {"User-Agent": "labellens-course-project/0.2"}


def main():
    with open(SNAP, encoding="utf-8") as f:
        snap = json.load(f)
    for i, p in enumerate(snap["products"]):
        if p.get("additives_tags") and p.get("ingredients_text"):
            continue
        for attempt in range(3):
            r = requests.get(URL.format(p["code"]), headers=UA, timeout=60,
                             params={"fields": "additives_tags,ingredients_text_en,ingredients_text"})
            if r.status_code == 429:
                time.sleep(30)
                continue
            r.raise_for_status()
            prod = r.json().get("product") or {}
            p["additives_tags"] = prod.get("additives_tags") or []
            text = prod.get("ingredients_text_en") or prod.get("ingredients_text") or ""
            p["ingredients_text"] = text[:1200]
            break
        print(f"{i + 1}/{len(snap['products'])} {p['code']} additives={len(p['additives_tags'])}", flush=True)
        time.sleep(5)                       # OFF: ~15 product reads per minute
    snap["enriched_on"] = time.strftime("%Y-%m-%d")
    with open(SNAP, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
