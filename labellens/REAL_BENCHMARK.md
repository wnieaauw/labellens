# Real-photo benchmark (`real_benchmark.jsonl`)

`benchmark.jsonl` tests photos with 20 images we drew ourselves (clean barcodes, typed labels).
This set uses **55 real package photos** that people uploaded to Open Food Facts (OFF), and every
expected answer comes from data that already existed. We drew and typed nothing.

## What exists online (searched 2026-11-15)

| Source | What is labelled | Fits LabelLens? |
|---|---|---|
| [openfoodfacts/ingredient-detection](https://huggingface.co/datasets/openfoodfacts/ingredient-detection) (HF, CC-BY-SA 4.0) | 5,621 package photos (by URL) with Google Cloud Vision OCR text and an annotated ingredient-list span | **Used** for `real_label` |
| OFF product images + database (ODbL / CC-BY-SA) | Every photo of a product, and the product's `allergens_tags`, `traces_tags`, grades | **Used**: barcode photos of the 40 snapshot products; a cross-check for `real_label` |
| [ArTe-Lab Medium Barcode 1D](http://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.html) (CC BY 3.0) | 430 phone photos of EAN-13 barcodes with the 13 digits | **Used** for `eval_decode.py` (decoding only, no model) |
| Muenster BarcodeDB (1,055 EAN-13/UPC-A, CC BY-NC-ND) · DEAL KAIST (3,200 EAN-13) | Barcode photos with digits | Not used; same task as ArTe-Lab |
| [openfoodfacts/nutrient-detection-layout](https://huggingface.co/datasets/openfoodfacts/nutrient-detection-layout) · [nutrition-table-detection](https://huggingface.co/datasets/openfoodfacts/nutrition-table-detection) | Nutrition-table values / boxes | Not used; LabelLens does not read nutrition tables |
| NutriGreen (Zenodo, 10,472 images) | Boxes around Nutri-Score, vegan and organic logos | Not used |
| Allergen30, Roboflow "food allergy" sets | Photos of foods (dishes), not packages | Not used |

We found **no public dataset that labels the allergen statements printed on packages**. So
`real_label` builds those labels from two existing sources and keeps a photo only when the two agree.

## The two groups

| Group | n | Photo | Label (expected answer) | Verdicts |
|---|---|---|---|---|
| `real_barcode` | 19 | An OFF photo of a snapshot product in which zxing-cpp decodes that product's barcode (19 of the 40 products have one in their first 10 photos) | From the frozen snapshot, as in `benchmark.jsonl` | 7 CONTAINS · 3 MAY_CONTAIN · 7 NOT_LISTED · 2 UNKNOWN |
| `real_label` | 36 | Back-of-pack photo from the ingredient-detection dataset; the product is **not** in the snapshot, so the agent must read the label | Tags parsed from the printed "Contains" / "May contain" sentences in the dataset's OCR text, kept only if they equal OFF's `allergens_tags` / `traces_tags` | 16 CONTAINS · 5 MAY_CONTAIN · 15 NOT_LISTED |

Languages: 33 English, 22 Chinese answers. The profiles are the 8 from `make_benchmark.py`. For each
photo, the script picks the profile whose verdict is used least so far, which balances the mix.

**How the labels were checked.** 287 English photos in the dataset have a printed "Contains"
sentence. We looked up 83 of them in OFF: 47 disagreed with OFF's tags and were dropped, and 36 were
kept (30 at random, plus 6 picked because they print a "May contain" allergen). We then looked at the
printed statement in each of the 36 photos (`r020`–`r055`), using crops from OFF's OCR word boxes.
All 36 match their expected tags. Some photos are hard on purpose because they are real: small,
rotated print (`r033`, `r035`, `r039`, `r046`, `r051`), and blur (`r025`, `r041`). In `r021`, `r033` and
`r036` the barcode is also in the photo: it decodes, but the product is not in the snapshot, so the
agent has to fall back to `read_label`.

Each task stores where its photo came from and how it was labelled (`source`; also in
`data/real_images/manifest.json`).

## Run

```bash
python eval.py --tasks real_benchmark.jsonl --runs 3 --out results/real        # agent + baseline
python eval.py --tasks real_benchmark.jsonl --baseline-only --no-judge          # offline
python eval_decode.py <dir>/BarcodeDatasets                                     # decoding only
```

`decode_barcode` needs `zxing-cpp` (in `requirements.txt`; installed in the `uwcourse` env on
2026-11-17). Without it every barcode photo returns "no barcode". `./run_experiments.sh` runs the
best of A–D on this set (3 runs) into `<run>/real`.

Rebuilding (about 15 min, downloads about 450 MB of full-size photos into the cache; the saved copies are 14 MB):

```bash
curl -LO https://huggingface.co/datasets/openfoodfacts/ingredient-detection/resolve/main/ingredient_detection_dataset_{train,test}.jsonl.gz
python make_real_benchmark.py --hf-dir . --cache /tmp/off_raw
```

OFF changes over time, so a rebuild can pick different photos. The committed `real_benchmark.jsonl`
is the frozen set; check any new photos by eye before using them.

## First results (no model)

| | Baseline (script) |
|---|---|
| `real_barcode` | 58%. All 19 barcodes decode; it fails the 8 Chinese answers (English template) |
| `real_label` | 0%. The baseline cannot read labels |

`decode_barcode` on ArTe-Lab (`results/decode_artelab.md`), before and after reading only EAN-13,
EAN-8 and UPC-A and refusing a photo that gives two different codes (2026-11-17):

| Set | n | correct (before → after) | no read | wrong digits |
|---|---|---|---|---|
| Dataset1 (autofocus) | 214 | 96.7% → 97.2% | 2.8% → 2.8% | 0.5% → 0.0% |
| Dataset2 (no autofocus) | 213 | 17.8% → 17.8% | 80.3% → 81.7% | 1.9% → 0.5% |
| All | 427 | 57.4% → 57.6% | 41.5% → 42.2% | 1.2% → 0.2% |

A wrong read is a safety issue: the agent would look up a different product. Of the 5 wrong reads
before the fix, 3 were false UPC-E reads (`0100…`) of an EAN-13 barcode and 2 were EAN-13 reads with
wrong digits. After it, 2 of the 5 decode correctly, 2 are refused or not read, and 1 remains
(`Foto(749).jpg`, read as a UPC-A with valid check digit). The cost: 1 photo that decoded correctly
(`Foto(706).jpg`) is now refused because it also gives a second, wrong code. All 19 `real_barcode`
photos and the 10 benchmark photos still decode.
