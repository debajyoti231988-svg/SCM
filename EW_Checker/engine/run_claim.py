"""CLI: run the EW claim checker on a claim input file.

Usage:
  python run_claim.py --input claim.xlsx [--claim claim.json] [--out output_dir]
  python run_claim.py --input service_history.csv --claim claim.json [--out output_dir]
  python run_claim.py --input service_history.pdf --claim claim.json [--out output_dir]
"""
import os, sys, json, argparse

# Make the Windows console print UTF-8 (em-dash, ≤, etc.) without crashing.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from checker import Checker
from parse_service_history import parse_input
from report import generate_report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="service-history file (.xlsx/.csv/.pdf)")
    ap.add_argument("--claim", help="optional JSON with claim header fields (merged over parsed)")
    ap.add_argument("--docs", help="optional JSON list of {doc_id,status,note}")
    ap.add_argument("--out", default=None, help="output directory")
    args = ap.parse_args()

    claim, history, docs = parse_input(args.input)
    if args.claim:
        with open(args.claim, "r", encoding="utf-8") as f:
            extra = json.load(f)
        if isinstance(extra, dict) and "docs" in extra:
            docs = extra.pop("docs") or docs
        claim.update(extra)
    if args.docs:
        with open(args.docs, "r", encoding="utf-8") as f:
            docs = json.load(f)

    outdir = args.out or os.path.join(HERE, "..", "output")
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)

    result = Checker().run(claim, history, docs)
    result["_history"] = history
    result["_docs"] = docs

    base = os.path.splitext(os.path.basename(args.input))[0]
    json_path = os.path.join(outdir, base + "_result.json")
    xlsx_path = os.path.join(outdir, base + "_report.xlsx")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    generate_report(result, xlsx_path)

    print("\n===== OVERALL VERDICT =====")
    print(result["overall"]["status"])
    print(result["overall"]["summary"])
    print("\n===== POINT-WISE =====")
    for r in result["results"]:
        print(f"[{r['verdict']:7s}] {r['id']:3s} {r['check'][:60]:60s} | {r['reason']}")
    print(f"\nReport: {xlsx_path}")
    print(f"JSON  : {json_path}")

if __name__ == "__main__":
    main()
