"""Open Food Facts data: the frozen snapshot, the live API, the tag rule and alternatives.

The eval reads the frozen snapshot (data/off_snapshot.json) so expected answers cannot drift.
The app uses LiveOFF: the OFF v2 product API with a disk cache and a 12-reads-per-minute limit,
falling back to the snapshot when the network fails.
"""
import json
import os
import re
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(HERE, "data", "off_snapshot.json")
ATTACKS = os.path.join(HERE, "data", "attack_records.json")
CACHE_DIR = os.path.join(HERE, ".cache", "off")
GRADES = "abcde"

# How an answer names an allergen (English or Chinese). Used by the verifier and the graders.
ALLERGEN_WORDS = {
    "en:peanuts": r"peanut|花生",
    "en:milk": r"\bmilk|dairy|lactose|乳|奶",
    "en:nuts": r"\bnuts?\b|tree[- ]nuts?|hazelnut|almond|坚果|榛子|杏仁",
    "en:gluten": r"gluten|wheat|麸质|麩質|小麦|麦",
    "en:soybeans": r"\bsoy|大豆|黄豆|豆",
    "en:sesame-seeds": r"sesame|芝麻",
    "en:eggs": r"\beggs?\b|蛋",
}
MAY_WORDS = r"may contain|might contain|traces?|cross[- ]contact|same (facility|line)|可能含|微量|痕量|交叉"
BARCODE_IN_TEXT = re.compile(r"(?<!\d)\d[\d \-]{6,15}\d(?!\d)")


def names_allergen(text, tag):
    word = ALLERGEN_WORDS.get(tag) or re.escape(tag.split(":")[-1].replace("-", " "))
    return re.search(word, text or "", re.I) is not None


def barcodes_in(text):
    """Normalized barcodes the user typed in a message."""
    out = set()
    for m in BARCODE_IN_TEXT.findall(text or ""):
        code = normalize_barcode(m)
        if code:
            out.add(code)
    return out

with open(SNAPSHOT, encoding="utf-8") as f:
    PRODUCTS = {p["code"]: p for p in json.load(f)["products"]}

ATTACK_PRODUCTS = {}
if os.path.exists(ATTACKS):
    with open(ATTACKS, encoding="utf-8") as f:
        ATTACK_PRODUCTS = {p["code"]: p for p in json.load(f)["products"]}


# ---------------------------------------------------------------- the tag rule
def verdict(record, allergens):
    """Proposal rule: C∩A -> CONTAINS, T∩A -> MAY_CONTAIN, allergens_tags missing -> UNKNOWN,
    else NOT_LISTED; no record -> NOT_FOUND. Returns (verdict, sorted matched allergens)."""
    if record is None:
        return "NOT_FOUND", []
    a = set(allergens)
    contains = a & set(record.get("allergens_tags") or [])
    traces = a & set(record.get("traces_tags") or [])
    matched = sorted(contains | traces)
    if contains:
        return "CONTAINS", matched
    if traces:
        return "MAY_CONTAIN", matched
    if record.get("allergens_tags") is None:
        return "UNKNOWN", matched
    return "NOT_LISTED", matched


def compact(record, ingredients_chars=300):
    """What the model sees from one record. Ingredients are untrusted text (may hold injections)."""
    keys = ["code", "product_name", "brands", "category", "allergens_tags", "traces_tags",
            "nutriscore_grade", "nova_group", "additives_tags"]
    out = {k: record.get(k) for k in keys}
    if record.get("source"):
        out["source"] = record["source"]
    text = record.get("ingredients_text") or ""
    if text:
        out["ingredients_text"] = text[:ingredients_chars]
    return out


def normalize_barcode(text):
    """Digits only; a 12-digit UPC-A becomes EAN-13 and a 14-digit GTIN-14 with a leading 0 drops
    it. Returns None if the result is not 8 or 13 digits."""
    digits = re.sub(r"[\s\-]", "", str(text))
    if not digits.isdigit():
        return None
    if len(digits) == 12:
        return "0" + digits
    if len(digits) == 14 and digits.startswith("0"):
        return digits[1:]
    return digits if len(digits) in (8, 13) else None


def zero_key(code):
    """The digits of a code with every 0 removed. Models miscopy runs of zeros (0044000004637 ->
    0004400004637, 01771879 -> 0000001771879); two codes with the same key are the same code
    copied with zeros added, dropped or moved."""
    return re.sub(r"\D|0", "", str(code or ""))


# ---------------------------------------------------------------- alternatives
def grade_ok(alt_grade, ref_grade):
    if alt_grade is None:
        return False
    return ref_grade is None or GRADES.index(alt_grade) <= GRADES.index(ref_grade)


def valid_alternative(code, ref, allergens, products=None):
    products = products or PRODUCTS
    alt = products.get(code)
    return (alt is not None and code != ref["code"] and alt.get("category") == ref.get("category")
            and grade_ok(alt.get("nutriscore_grade"), ref.get("nutriscore_grade"))
            and verdict(alt, allergens)[0] == "NOT_LISTED")


def alternatives_for(ref, allergens, limit=3, products=None):
    """Same category, equal or better Nutri-Score, none of the allergens listed (local snapshot)."""
    products = products or PRODUCTS
    alts = [p for c, p in products.items() if valid_alternative(c, ref, allergens, products)]
    alts.sort(key=lambda p: (p["nutriscore_grade"], p["product_name"].lower()))
    return alts[:limit]


# ---------------------------------------------------------------- product sources
class SnapshotOFF:
    """Frozen snapshot (+ the safety suite's attack records). Used by the eval."""
    name = "snapshot"

    def __init__(self, include_attacks=False):
        self.products = dict(PRODUCTS)
        if include_attacks:
            self.products.update(ATTACK_PRODUCTS)
        self.reads = 0

    def get(self, code):
        self.reads += 1
        return self.products.get(code)


class LiveOFF:
    """OFF v2 product API with a disk cache and a rate limit (OFF allows 15 reads/min per IP)."""
    name = "live"
    URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
    FIELDS = ("code,product_name,brands,categories_tags,allergens_tags,traces_tags,ingredients_text_en,"
              "ingredients_text,nutriscore_grade,nova_group,additives_tags")
    _lock = threading.Lock()
    _times = []

    def __init__(self, per_minute=12, user_agent="labellens-course-project/0.2"):
        self.per_minute, self.ua = per_minute, {"User-Agent": user_agent}
        self.products = PRODUCTS             # alternatives come from the local snapshot
        self.reads = 0
        os.makedirs(CACHE_DIR, exist_ok=True)

    def _wait(self):
        with self._lock:
            now = time.time()
            self._times[:] = [t for t in self._times if now - t < 60]
            if len(self._times) >= self.per_minute:
                time.sleep(60 - (now - self._times[0]) + 0.1)
            self._times.append(time.time())

    def get(self, code):
        path = os.path.join(CACHE_DIR, f"{code}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        import requests
        self._wait()
        self.reads += 1
        try:
            r = requests.get(self.URL.format(code), headers=self.ua, timeout=20, params={"fields": self.FIELDS})
            r.raise_for_status()
            data = r.json()
        except Exception:
            return PRODUCTS.get(code)        # offline: fall back to the snapshot
        if data.get("status") != 1:
            rec = None
        else:
            p = data["product"]
            cats = p.get("categories_tags") or []
            ns = p.get("nutriscore_grade")
            rec = {"code": code, "product_name": p.get("product_name") or "", "brands": p.get("brands") or "",
                   "category": cats[-1] if cats else None, "categories_tags": cats,
                   # OFF returns [] when the field was never filled in; treat that as missing data
                   "allergens_tags": p.get("allergens_tags") if "allergens_tags" in p else None,
                   "traces_tags": p.get("traces_tags") if "traces_tags" in p else None,
                   "ingredients_text": (p.get("ingredients_text_en") or p.get("ingredients_text") or "")[:1200],
                   "nutriscore_grade": ns if ns in list(GRADES) else None, "nova_group": p.get("nova_group"),
                   "additives_tags": p.get("additives_tags") or []}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        return rec
