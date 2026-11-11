"""Freeze an Open Food Facts (OFF) snapshot for the eval: data/off_snapshot.json.

Run once; the tasks are graded against this file, so later OFF edits cannot change the
expected answers. Uses the public search API (search.openfoodfacts.org), one request per
category, with a pause between requests to stay under OFF's rate limit.

    python build_snapshot.py            # writes data/off_snapshot.json
"""
import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "off_snapshot.json")
URL = "https://search.openfoodfacts.org/search"
UA = {"User-Agent": "labellens-course-hw/0.1"}
FIELDS = ["code", "product_name", "brands", "categories_tags", "allergens_tags", "traces_tags",
          "ingredients_text", "nutriscore_grade", "nova_group", "additives_tags", "countries_tags"]

# category tag -> how many popular U.S. products to keep
CATEGORIES = {
    "en:cereal-bars": 10,
    "en:breakfast-cereals": 10,
    "en:biscuits": 10,
    "en:crackers": 8,
    "en:plant-based-milk-alternatives": 8,
    "en:chips-and-fries": 8,
    "en:peanut-butters": 6,
    "en:chocolate-spreads": 3,
}


PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"


def mostly_latin(name):
    letters = [c for c in name if c.isalpha()]
    return letters and sum(c.isascii() for c in letters) / len(letters) > 0.8


def additives(code):
    """The search index has no additives_tags, so read them from the product API."""
    r = requests.get(PRODUCT_URL.format(code), headers=UA, timeout=60,
                     params={"fields": "additives_tags"})
    r.raise_for_status()
    return (r.json().get("product") or {}).get("additives_tags") or []


def fetch(category, n, seen_names):
    q = f'categories_tags:"{category}" AND countries_tags:"en:united-states"'
    r = requests.get(URL, headers=UA, timeout=60, params={
        "q": q, "page_size": n * 3, "fields": ",".join(FIELDS), "sort_by": "-unique_scans_n"})
    r.raise_for_status()
    keep = []
    for p in r.json()["hits"]:
        if not p.get("product_name") or not p.get("code") or len(p["code"]) not in (8, 12, 13):
            continue
        name = p["product_name"].strip().lower()
        if not mostly_latin(name) or name in seen_names:     # skip duplicates (six Nutellas)
            continue
        seen_names.add(name)
        keep.append(clean(p, category))
        if len(keep) == n:
            break
    return keep


def clean(p, category):
    brands = p.get("brands") or []
    return {
        "code": p["code"],
        "product_name": p["product_name"],
        "brands": ", ".join(brands) if isinstance(brands, list) else brands,
        "category": category,                       # the category we sampled it from
        "categories_tags": p.get("categories_tags") or [],
        # None = field absent in OFF (verdict UNKNOWN); [] = present but empty
        "allergens_tags": p.get("allergens_tags"),
        "traces_tags": p.get("traces_tags"),
        "ingredients_text": (p.get("ingredients_text") or "")[:1200],
        "nutriscore_grade": p.get("nutriscore_grade") if p.get("nutriscore_grade") in list("abcde") else None,
        "nova_group": p.get("nova_group"),
        "additives_tags": p.get("additives_tags") or [],
    }


def main():
    products, seen, names = [], set(), set()
    for cat, n in CATEGORIES.items():
        got = [p for p in fetch(cat, n, names) if p["code"] not in seen]
        seen.update(p["code"] for p in got)
        products += got
        print(f"{cat}: {len(got)}")
        time.sleep(7)
    for i, p in enumerate(products):               # OFF allows ~15 product reads per minute
        p["additives_tags"] = additives(p["code"])
        print(f"additives {i + 1}/{len(products)}", end="\r")
        time.sleep(4.5)
    snap = {"source": "Open Food Facts (ODbL), search.openfoodfacts.org",
            "frozen_on": time.strftime("%Y-%m-%d"), "products": products}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    print(f"{len(products)} products -> {OUT}")


if __name__ == "__main__":
    main()
