#!/usr/bin/env python3
"""Run the official JSON-Schema-Test-Suite against schema-validator.

Usage: run_official_suite.py <suite_validation_tests_dir> [--json out.json]
Suite: https://github.com/json-schema-org/JSON-Schema-Test-Suite
  (clone separately; tests live in validation/tests/, optional in
   validation/tests/optional/, format tests in optional/format/)
Counts every test case; exceptions count as failures. Remote-ref tests
need a ref server and will fail locally -- they are reported separately
by file name (refRemote.json) rather than hidden.
"""
import json, sys, os, collections
from decimal import Decimal
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "schema-validator"))
from schema_validator import validate

_DRAFTS = [3, 4, 6, 7, 2019, 2020, 9999]
def _compat_ok(spec, draft=2020):
    """Suite compatibility (validation/README): '7' = draft7+, '<=2019'
    up to, comma joins range constraints ('6,<=2019' = 6..2019), '=2020'
    exact and unions with a range ('=3,7,<=2020'). No spec = all."""
    if not spec:
        return True
    exact, lo, hi = [], None, None
    for tok in str(spec).split(","):
        tok = tok.strip()
        if tok.startswith("="):
            exact.append(int(tok[1:]))
        elif tok.startswith("<="):
            hi = int(tok[2:])
        else:
            lo = int(tok)
    if draft in exact:
        return True
    if lo is None and hi is None:
        return False
    if lo is not None and _DRAFTS.index(draft) < _DRAFTS.index(lo):
        return False
    if hi is not None and _DRAFTS.index(draft) > _DRAFTS.index(hi):
        return False
    return True

def run(base):
    files = []
    for root, dirs, names in os.walk(base):
        if "proposals" in root:
            continue
        for n in sorted(names):
            if n.endswith(".json"):
                files.append(os.path.join(root, n))
    total = passed = 0
    by_file = {}
    failures = []
    for f in sorted(files):
        rel = os.path.relpath(f, base)
        try:
            groups = json.load(open(f, encoding="utf-8"), parse_float=Decimal)
        except Exception as e:
            by_file[rel] = {"pass": 0, "total": 0, "load_error": str(e)}
            continue
        if isinstance(groups, dict):
            groups = groups.get("tests", [])
        if not isinstance(groups, list):
            by_file[rel] = {"pass": 0, "total": 0, "load_error": "not a test list"}
            continue
        fp = ft = 0
        for g in groups:
            if not isinstance(g, dict) or not _compat_ok(g.get("compatibility")):
                continue
            schema = g.get("schema")
            for t in g.get("tests", []):
                ft += 1
                try:
                    errors = validate(t["data"], schema, g.get("externalSchemas"))
                    ok = (len(errors) == 0) == bool(t["valid"])
                except Exception as e:
                    ok = False
                    errors = [f"exception: {e}"]
                if ok:
                    fp += 1
                else:
                    failures.append({"file": rel, "group": g.get("description", ""),
                                     "test": t.get("description", ""),
                                     "expected_valid": t["valid"],
                                     "errors": [str(e) for e in errors][:3]})
        by_file[rel] = {"pass": fp, "total": ft}
        total += ft; passed += fp
    return {"total": total, "passed": passed,
            "rate": round(100 * passed / total, 2) if total else 0,
            "by_file": by_file, "failures": failures}

if __name__ == "__main__":
    base = sys.argv[1]
    result = run(base)
    print(f"TOTAL {result['passed']}/{result['total']} = {result['rate']}%")
    for rel, s in sorted(result["by_file"].items()):
        if s["pass"] < s["total"]:
            print(f"  {rel}: {s['pass']}/{s['total']}")
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
        json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", out)
