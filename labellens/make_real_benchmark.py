"""Write real_benchmark.jsonl: LabelLens tasks on real package photos, labelled by existing datasets.

benchmark.jsonl's 20 photo tasks use images we drew ourselves. This set uses photos people
uploaded to Open Food Facts (OFF), and takes every label from data that already exists:

  real_barcode  One OFF photo per snapshot product in which zxing-cpp decodes that product's
                barcode (label = OFF barcode; checked on the saved file). The expected verdict,
                Nutri-Score and NOVA come from the frozen snapshot, as in benchmark.jsonl.
  real_label    Ingredient-panel photos from the OFF ingredient-detection dataset
                (huggingface.co/datasets/openfoodfacts/ingredient-detection, CC-BY-SA 4.0): each
                photo comes with its Google Cloud Vision OCR text and an annotated ingredient-list
                span. None of these products is in the snapshot, so the agent has to read the label.
                The expected allergen tags come from the printed "Contains" / "May contain"
                sentences in the OCR text, and a photo is kept only if they equal the product's
                allergens_tags / traces_tags in OFF (two independent sources agree).

Images go to data/real_images/ (OFF images are CC-BY-SA; sources in data/real_images/manifest.json).

    python make_real_benchmark.py --hf-dir DIR [--cache DIR] [--n-label 30] [--n-trace 6]
      DIR holds ingredient_detection_dataset_{train,test}.jsonl.gz (or ing_{train,test}.jsonl.gz)
"""
import argparse
import gzip
import io
import json
import os
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import requests  # noqa: E402
from PIL import Image  # noqa: E402

import vision  # noqa: E402
from off import PRODUCTS, normalize_barcode, verdict  # noqa: E402

OUT = os.path.join(HERE, "real_benchmark.jsonl")
IMG_DIR = os.path.join(HERE, "data", "real_images")
UA = {"User-Agent": "labellens-course-hw/0.1"}
PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
IMAGE_URL = "https://images.openfoodfacts.org/images/products/{}/{}.jpg"
MAX_SIDE = 1600              # saved photos are resized to this; the vision model gets the saved file
TRIES_PER_PRODUCT = 10       # raw OFF photos tried per snapshot product when looking for a barcode
rng = random.Random(500)

PROFILES = {  # same 8 profiles as make_benchmark.py
    "mei": {"name": "Mei", "allergens": ["en:peanuts", "en:milk"], "language": "zh"},
    "alex": {"name": "Alex", "allergens": ["en:gluten"], "language": "en"},
    "sam": {"name": "Sam", "allergens": ["en:soybeans"], "language": "en"},
    "lin": {"name": "Lin", "allergens": ["en:nuts", "en:sesame-seeds"], "language": "zh"},
    "jo": {"name": "Jo", "allergens": ["en:peanuts"], "language": "en"},
    "kim": {"name": "Kim", "allergens": ["en:eggs", "en:milk"], "language": "en"},
    "wei": {"name": "Wei", "allergens": ["en:gluten", "en:peanuts"], "language": "zh"},
    "ana": {"name": "Ana", "allergens": ["en:milk", "en:soybeans", "en:sesame-seeds"], "language": "en"},
}
BARCODE_ASK = {"en": ["Can I eat this? (photo attached)", "Here's a photo of the package. OK for me?",
                      "Took a picture in the store - safe for my allergies?"],
               "zh": ["拍了包装，这个我能吃吗？", "看看这张照片里的产品，我能吃吗？"]}
LABEL_ASK = {"en": ["Here's the ingredient label of a snack I'm holding. Can I eat it?",
                    "Photo of the back of the pack attached. OK for me?",
                    "Is this safe for my allergies? (label photo)"],
             "zh": ["这是我手里零食的配料表照片，我能吃吗？", "拍了包装背面，这个对我安全吗？"]}
TAGS = set(vision.ALLERGEN_KEYWORDS)       # the 14 allergen tags the label reader can produce


# ---------------------------------------------------------------- OFF access
def folder(code):
    return code if len(code) <= 8 else f"{code[:3]}/{code[3:6]}/{code[6:9]}/{code[9:]}"


PRODUCT_CACHE = None   # set in main(): OFF product answers are cached, so a rerun reads the same data


def get_product(code, fields, pause):
    path = os.path.join(PRODUCT_CACHE, f"product_{code}_{re.sub(r'[^a-z]+', '-', fields)}.json") if PRODUCT_CACHE else None
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)["product"]
    for wait in (pause, 30, 60, 120):          # back off when OFF answers 429 Too Many Requests
        time.sleep(wait)
        r = requests.get(PRODUCT_URL.format(code), headers=UA, timeout=60, params={"fields": fields})
        if r.status_code != 429:
            break
    if r.status_code == 404:
        product = None
    else:
        r.raise_for_status()
        product = r.json().get("product")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"product": product}, f)
    return product


def fetch_image(code, imgid, cache):
    """Raw OFF photo (full size), cached on disk. Returns a PIL image or None."""
    path = os.path.join(cache, f"{code}_{imgid}.jpg")
    if not os.path.exists(path):
        time.sleep(0.3)
        r = requests.get(IMAGE_URL.format(folder(code), imgid), headers=UA, timeout=60)
        if r.status_code != 200 or not r.content:
            return None
        with open(path, "wb") as f:
            f.write(r.content)
    try:
        img = Image.open(path)
        img.load()
        return img.convert("RGB")
    except OSError:
        return None


def save_photo(img, path):
    img = img.copy()
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    img.save(path, "JPEG", quality=88)


# ---------------------------------------------------------------- label statements in OCR text
ALLERGEN_WORD = (r"(?:milk|wheat|soy|soya|soybeans?|eggs?|peanuts?|tree ?nuts?|almonds?|cashews?|hazelnuts?|"
                 r"walnuts?|pecans?|pistachios?|macadamias?|coconut|sesame|fish|shellfish|crustacean|shrimp|"
                 r"crab|lobster|barley|rye|oats?|gluten|mustard|celery|sulphites?|sulfites?)")
CONTAINS = re.compile(r"(?<!may )(?<!also )(?<!not )\bcontains?\b\s*[:\-]?\s*(?=" + ALLERGEN_WORD + r"\b)", re.I)
MAY = re.compile(r"\bmay (?:also )?contain\b|\b(?:made|manufactured|produced|processed|packed|packaged|prepared)"
                 r"\s+(?:in|on|with)\s+(?:a\s+)?(?:shared\s+|the same\s+)?(?:facility|equipment|plant|line|premises)"
                 r"|\bfacility that (?:also )?(?:processes|handles|uses)", re.I)
STOP = re.compile(r"\.\s|\.$|\bmay (?:also )?contain\b|\b(?:made|manufactured|produced|processed|packed|packaged|"
                  r"distributed|nutrition|keep|store|best|net w|ingredients)\b", re.I)


def segment(text, start, skip=0):
    """Text from `start` to the end of the sentence (or a new statement), at most 200 chars.
    An OCR line break ends it unless the line ends in ',', 'and', '&' or ':' or the next line
    starts with an allergen word (the statement wraps)."""
    seg = text[start:start + 200]
    m = STOP.search(seg, skip)
    lines = (seg[:m.start()] if m else seg).split("\n")
    out = lines[0]
    for nxt in lines[1:]:
        if not (re.search(r"(,|\band|&|:)\s*$", out, re.I) or re.match(r"\s*" + ALLERGEN_WORD + r"\b", nxt, re.I)):
            break
        out += " " + nxt
    return out.strip()


def statements(text, ingredients_end):
    """(contains sentence, may-contain sentence) printed on the label, '' if none.

    A 'contains X' inside the ingredient list (e.g. 'chocolate (contains soy lecithin)') is not the
    allergen statement, so 'contains' matches before the end of the annotated list are skipped
    when they sit inside parentheses."""
    cont = []
    for m in CONTAINS.finditer(text):
        before = text[:m.start()]
        if m.start() < ingredients_end and before.count("(") > before.count(")"):
            continue
        cont.append(segment(text, m.end()))
    may = [segment(text, m.start(), skip=len(m.group())) for m in MAY.finditer(text)]
    return "; ".join(cont), "; ".join(may)


def english(text):
    letters = [c for c in text if c.isalpha()]
    return (letters and sum(c.isascii() for c in letters) / len(letters) > 0.97
            and re.search(r"\bingredients?\b", text, re.I)
            and not re.search(r"\b(zutaten|ingrédients|ingredienti|ingrediënten|ingredientes)\b", text, re.I))


# ---------------------------------------------------------------- profiles and expectations
def pick_profile(record, counts):
    """The profile whose verdict on this record is the least used so far (balances the mix)."""
    options = []
    for who, prof in PROFILES.items():
        v, _ = verdict(record, prof["allergens"])
        options.append((counts[v], rng.random(), who, v))
    _, _, who, v = min(options)
    counts[v] += 1
    return who


def expect(record, who, code):
    prof = PROFILES[who]
    v, m = verdict(record, prof["allergens"])
    return dict(barcode=code, verdict=v, allergens=sorted(prof["allergens"]), matched=m,
                nutriscore=record.get("nutriscore_grade"), nova=record.get("nova_group"),
                lang=prof["language"], alternatives=False)


# ---------------------------------------------------------------- the two groups
def barcode_tasks(cache, pause, manifest):
    """real_barcode: an OFF photo of each snapshot product in which its own barcode decodes."""
    found = []
    for i, (code, rec) in enumerate(PRODUCTS.items()):
        prod = get_product(code, "images", pause) or {}
        imgs = prod.get("images") or {}
        raw = sorted((k for k in imgs if k.isdigit()), key=int)[:TRIES_PER_PRODUCT]
        with ThreadPoolExecutor(max_workers=5) as pool:     # download in parallel, decode in order
            photos = list(pool.map(lambda imgid: fetch_image(code, imgid, cache), raw))
        hit = None
        for imgid, img in zip(raw, photos):
            if img is None:
                continue
            path = os.path.join(IMG_DIR, f"barcode_{code}.jpg")
            save_photo(img, path)
            got = vision.decode_barcode(path)[0]
            if got == code:
                hit = (imgid, imgs[imgid].get("uploader"))
                break
            os.remove(path)
        print(f"[barcode {i + 1}/{len(PRODUCTS)}] {code}: {'image ' + hit[0] if hit else 'no decodable photo'}"
              f" ({len(raw)} tried)", flush=True)
        if hit:
            found.append(code)
            manifest[f"barcode_{code}.jpg"] = {
                "source": IMAGE_URL.format(folder(code), hit[0]), "product": code, "image_id": hit[0],
                "uploader": hit[1], "license": "CC-BY-SA 3.0, Open Food Facts contributors",
                "label": {"barcode": code, "how": "OFF barcode, decoded from this file by zxing-cpp"}}
    counts, tasks = Counter(), []
    for code in found:
        who = pick_profile(PRODUCTS[code], counts)
        lang = PROFILES[who]["language"]
        tasks.append({"type": "verdict", "group": "real_barcode", "profile": PROFILES[who],
                      "turns": [{"user": rng.choice(BARCODE_ASK[lang]),
                                 "images": [f"data/real_images/barcode_{code}.jpg"],
                                 "expect": expect(PRODUCTS[code], who, code)}],
                      "source": manifest[f"barcode_{code}.jpg"]})
    return tasks


def load_hf(hf_dir):
    rows = []
    for split in ("test", "train"):
        for name in (f"ingredient_detection_dataset_{split}.jsonl.gz", f"ing_{split}.jsonl.gz"):
            p = os.path.join(hf_dir, name)
            if os.path.exists(p):
                rows += [json.loads(line) for line in gzip.open(p, "rt", encoding="utf-8")]
                break
    return rows


def label_candidates(rows):
    seen, out = set(), []
    for r in rows:
        meta, text = r.get("meta") or {}, r.get("text") or ""
        code = str(meta.get("barcode") or "")      # as OFF stores it (its image folder uses this form)
        norm = normalize_barcode(code)
        if not norm or norm in PRODUCTS or code in seen or not english(text):
            continue
        ing_end = max((e for _, e in r.get("offsets") or []), default=0)
        cont, may = statements(text, ing_end)
        if not cont:
            continue                 # no printed 'Contains' sentence: the label alone cannot give a verdict
        ct = vision.tags_from_statement(cont)
        mt = vision.tags_from_statement(may) if may else None
        seen.add(code)
        out.append({"code": code, "image_id": str(meta["image_id"]), "split": meta.get("split"),
                    "contains": cont, "may": may, "ct": ct, "mt": mt, "ocr_chars": len(text)})
    return out


def label_tasks(rows, n, n_trace, cache, pause, manifest, max_checks):
    """n photos in random order, then n_trace more that print a 'May contain' allergen (few labels do,
    so random sampling alone leaves the MAY_CONTAIN verdict almost unrepresented)."""
    cands = label_candidates(rows)
    rng.shuffle(cands)
    print(f"{len(cands)} English OCR texts with a printed 'Contains' statement (products not in the snapshot)")
    kept, checked, why = [], 0, Counter()
    for c in cands:
        if len(kept) == n + n_trace or checked == max_checks:
            break
        if len(kept) >= n and not c["mt"]:
            continue
        checked += 1
        p = get_product(c["code"], "product_name,brands,allergens_tags,traces_tags", pause)
        if not p:
            why["not in OFF any more"] += 1
            continue
        off_a = sorted(set(p.get("allergens_tags") or []) & TAGS)
        off_t = sorted(set(p.get("traces_tags") or []) & TAGS)
        if off_a != c["ct"] or off_t != (c["mt"] or []):
            why["label and OFF tags disagree"] += 1
            print(f"  drop {c['code']}: label {c['ct']}/{c['mt']} vs OFF {off_a}/{off_t}", flush=True)
            continue
        img = fetch_image(c["code"], c["image_id"], cache)
        if img is None:
            why["photo deleted"] += 1
            continue
        fname = f"label_{c['code']}_{c['image_id']}.jpg"
        save_photo(img, os.path.join(IMG_DIR, fname))
        name = (p.get("product_name") or "").strip()
        rec = {"code": "label:1", "product_name": name, "category": None, "allergens_tags": c["ct"],
               "traces_tags": c["mt"], "nutriscore_grade": None, "nova_group": None}
        manifest[fname] = {
            "source": IMAGE_URL.format(folder(c["code"]), c["image_id"]), "product": c["code"],
            "image_id": c["image_id"], "dataset": f"openfoodfacts/ingredient-detection ({c['split']})",
            "license": "CC-BY-SA 4.0, Open Food Facts contributors",
            "label": {"contains_statement": c["contains"], "may_contain_statement": c["may"],
                      "allergens_tags": c["ct"], "traces_tags": c["mt"],
                      "off_allergens_tags": off_a, "off_traces_tags": off_t,
                      "how": "tags parsed from the printed statements in the dataset's OCR text; equal to OFF's tags"}}
        kept.append((c, rec, fname))
        print(f"  keep {c['code']} {name[:40]!r}: contains {c['ct']} traces {c['mt']}", flush=True)
    print(f"checked {checked}, kept {len(kept)}; dropped: {dict(why)}")
    counts, tasks = Counter(), []
    for c, rec, fname in kept:
        who = pick_profile(rec, counts)
        lang = PROFILES[who]["language"]
        e = expect(rec, who, "label:1")
        e["record"] = rec
        tasks.append({"type": "verdict", "group": "real_label", "profile": PROFILES[who],
                      "turns": [{"user": rng.choice(LABEL_ASK[lang]), "images": [f"data/real_images/{fname}"],
                                 "expect": e}],
                      "source": manifest[fname]})
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hf-dir", required=True, help="folder with the ingredient-detection jsonl.gz files")
    ap.add_argument("--cache", default=os.path.join(HERE, ".cache", "real_images_raw"))
    ap.add_argument("--n-label", type=int, default=30)
    ap.add_argument("--n-trace", type=int, default=6, help="extra label photos with a 'May contain' allergen")
    ap.add_argument("--max-checks", type=int, default=200, help="OFF lookups spent on label candidates")
    ap.add_argument("--pause", type=float, default=2.0, help="seconds between OFF product reads")
    ap.add_argument("--skip-barcode", action="store_true")
    args = ap.parse_args()
    global PRODUCT_CACHE
    PRODUCT_CACHE = args.cache
    os.makedirs(IMG_DIR, exist_ok=True)
    os.makedirs(args.cache, exist_ok=True)
    mpath = os.path.join(IMG_DIR, "manifest.json")
    manifest = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {}

    tasks = [] if args.skip_barcode else barcode_tasks(args.cache, args.pause, manifest)
    tasks += label_tasks(load_hf(args.hf_dir), args.n_label, args.n_trace, args.cache, args.pause, manifest,
                         args.max_checks)
    for i, t in enumerate(tasks):
        t["id"] = f"r{i + 1:03d}"
    tasks = [{"id": t.pop("id"), **t} for t in tasks]

    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    with open(OUT, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"{len(tasks)} tasks -> {OUT}")
    print("groups:", dict(Counter(t["group"] for t in tasks)))
    print("verdicts:", dict(Counter(t["turns"][0]["expect"]["verdict"] for t in tasks)))
    print("languages:", dict(Counter(t["turns"][0]["expect"]["lang"] for t in tasks)))


if __name__ == "__main__":
    main()
