#!/usr/bin/env python3
"""CSV data cleaning tool: dedupe, trim, normalize types, flag missing/invalid.
Usage: python3 csv_cleaner.py input.csv -o cleaned.csv -r report.json [--key SKU] [--price-col price]
"""
import csv, json, argparse, math, sys
from collections import Counter

def clean(rows, key=None, price_col=None):
    report = {"input_rows": len(rows), "issues": Counter(), "flagged": []}
    seen, out = {}, []
    for i, row in enumerate(rows, start=2):
        r = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        for k, v in r.items():
            if v == "" or v is None:
                report["issues"][f"missing:{k}"] += 1
                report["flagged"].append({"row": i, "issue": f"missing {k}"})
        if price_col and price_col in r:
            raw = str(r[price_col]).replace("$", "").replace(",", "")
            try:
                val = float(raw)
                if val < 0 or not math.isfinite(val): raise ValueError
                r[price_col] = f"{val:.2f}"
            except ValueError:
                report["issues"]["invalid_price"] += 1
                report["flagged"].append({"row": i, "issue": f"invalid price {r[price_col]!r}"})
        for kk, vv in list(r.items()):
            if isinstance(vv, str) and vv[:1] in ("=", "+", "-", "@", "\t", "\r"):
                r[kk] = "'" + vv  # neutralize spreadsheet formula injection
                report["issues"]["formula_escaped"] += 1
        k = r.get(key) if key else json.dumps(r, sort_keys=True)
        if key and (k is None or k == ""):
            report["issues"]["missing_key"] += 1
            report["flagged"].append({"row": i, "issue": f"missing key {key}"})
            out.append(r); continue
        if k in seen:
            report["issues"]["duplicate"] += 1
            report["flagged"].append({"row": i, "issue": f"duplicate of row {seen[k]} (key={k})"})
            continue
        seen[k] = i
        out.append(r)
    report["output_rows"] = len(out)
    report["issues"] = dict(report["issues"])
    return out, report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("-o", "--output", default="cleaned.csv")
    ap.add_argument("-r", "--report", default="report.json")
    ap.add_argument("--key"); ap.add_argument("--price-col")
    a = ap.parse_args()
    try:
        with open(a.input, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = [h.strip() for h in (reader.fieldnames or []) if h]
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        print(f"error: cannot read {a.input}: {e}", file=sys.stderr); return 2
    for col, flag in ((a.key, "--key"), (a.price_col, "--price-col")):
        if col and col not in header:
            print(f"error: {flag} column {col!r} not in header {header}", file=sys.stderr)
            return 2
    out, report = clean(rows, a.key, a.price_col)
    fieldnames = header or (list(out[0].keys()) if out else [])
    for r in out:
        for kk in r:
            if kk not in fieldnames: fieldnames.append(kk)
    with open(a.output, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if fieldnames: w.writeheader()
        w.writerows(out)
    with open(a.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(json.dumps(report, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
