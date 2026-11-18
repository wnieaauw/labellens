"""decode_barcode on real phone photos with known digits: the ArTe-Lab Medium Barcode 1D datasets.

ArTe-Lab (Zamberletti et al., 2011; CC BY 3.0): 430 EAN-13 photos of grocery products, each with a
<image>.txt file holding the 13 printed digits. Dataset1 was shot with autofocus, Dataset2 without.
No model and no API key: this only tests vision.decode_barcode (zxing-cpp + rotations).

Download (225 MB) outside the repo, then:
    curl -LO http://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.zip
    unzip medium_barcode_1d.zip -d <DIR>
    python eval_decode.py <DIR>/BarcodeDatasets          # -> results/decode_artelab.md
"""
import glob
import json
import os
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import vision  # noqa: E402


def main(root):
    rows = []
    for ds, af in (("Dataset1", "autofocus"), ("Dataset2", "no autofocus")):
        for gt_path in sorted(glob.glob(os.path.join(root, ds, "*.txt"))):
            img = gt_path[:-4]
            with open(gt_path, encoding="utf-8", errors="ignore") as f:
                truth = f.read().strip()
            if not os.path.exists(img) or not truth.isdigit():
                continue
            t0 = time.time()
            got, method, candidates = vision.decode_barcode_full(img)
            rows.append({"dataset": ds, "camera": af, "image": os.path.basename(img), "truth": truth,
                         "decoded": got, "method": method, "candidates": candidates,
                         "ms": round(1000 * (time.time() - t0)),
                         "result": "correct" if got == truth else ("no read" if got is None else "wrong digits")})
    lines = ["# decode_barcode on ArTe-Lab Medium Barcode 1D (real EAN-13 phone photos)\n",
             "Only EAN-13, EAN-8 and UPC-A are read; a photo that gives two different codes is refused "
             "(counted as no read).\n",
             "| Set | n | correct | no read | of which refused (2 codes) | wrong digits | ms p50 |",
             "|---|---|---|---|---|---|---|"]
    for name, rs in (("Dataset1 (autofocus)", [r for r in rows if r["dataset"] == "Dataset1"]),
                     ("Dataset2 (no autofocus)", [r for r in rows if r["dataset"] == "Dataset2"]), ("All", rows)):
        c = Counter(r["result"] for r in rs)
        ms = sorted(r["ms"] for r in rs)
        amb = sum(r["method"] == "ambiguous" for r in rs)
        lines.append(f"| {name} | {len(rs)} | {c['correct'] / len(rs):.1%} | {c['no read'] / len(rs):.1%} | "
                     f"{amb} | {c['wrong digits'] / len(rs):.1%} | {ms[len(ms) // 2]} |")
    wrong = [r for r in rows if r["result"] == "wrong digits"]
    lines.append("\nA wrong read is worse than no read: the agent would look up a different product."
                 + (f" Wrong reads: {', '.join(r['image'] + ' (' + r['truth'] + ' -> ' + r['decoded'] + ')' for r in wrong)}."
                    if wrong else " There were none."))
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    md = "\n".join(lines) + "\n"
    with open(os.path.join(HERE, "results", "decode_artelab.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(HERE, "results", "decode_artelab.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(md)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data", "BarcodeDatasets"))
