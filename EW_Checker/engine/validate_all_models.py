"""
Validate every model in schedules/schedules.json end-to-end.

For each model key it verifies:
  1. resolve_model(key) == key                          (key passthrough)
  2. resolve_model(label) == key                        (human label -> key)
  3. Checker().run() completes without exception and B2/B3/B4 actually use the
     schedule (no "no schedule loaded / no oil-change interval / no schedule")
  4. a raw manual extract exists under schedules/raw/    (source-of-truth present)

Writes output/validate_all_models.json and prints a summary table.
"""
import os, json, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from checker import Checker

SCHED = os.path.join(ROOT, "schedules", "schedules.json")
RAW = os.path.join(ROOT, "schedules", "raw")

DOCS = [
    {"doc_id": "A1", "status": "present", "note": ""},
    {"doc_id": "A2", "status": "present", "note": ""},
    {"doc_id": "A3", "status": "present", "note": ""},
    {"doc_id": "A4", "status": "present", "note": ""},
    {"doc_id": "A5", "status": "present", "note": ""},
    {"doc_id": "A6", "status": "present", "note": ""},
    {"doc_id": "A7", "status": "present", "note": ""},
    {"doc_id": "A8", "status": "present", "note": ""},
    {"doc_id": "A9", "status": "n_a", "note": ""},
    {"doc_id": "A10", "status": "n_a", "note": ""},
    {"doc_id": "A11", "status": "present", "note": ""},
]


def build_history():
    return [
        {"service_date": "2023-07-15", "odometer_km": 7500, "workshop": "TATA ASC",
         "authorized": True, "oil_change": False, "major_service": False,
         "items_replaced": "", "operations_performed": "scheduled service"},
        {"service_date": "2024-01-15", "odometer_km": 15000, "workshop": "TATA ASC",
         "authorized": True, "oil_change": True, "major_service": False,
         "items_replaced": "serv sch kit", "operations_performed": "oil change + scheduled service"},
    ]


def raw_exists(manual):
    if not manual:
        return None
    stem = os.path.splitext(os.path.basename(manual))[0]
    target = "_sched_" + stem
    for f in sorted(os.listdir(RAW)):
        if f == target + ".txt":
            return f
        if f.startswith(target) and f.endswith(".txt"):
            return f
    return None


def main():
    with open(SCHED, encoding="utf-8") as f:
        models = json.load(f)["models"]
    checker = Checker()
    report = []
    print(f"{'status':9s} {'model':22s} {'label->key':10s} {'B2':7s} {'B3':7s} {'B4':7s} raw")
    for key, m in models.items():
        fuel = m.get("fuel", ["petrol"])[0]
        claim = {
            "model": key, "fuel_type": fuel,
            "delivery_date": "2023-01-15",
            "ew_start_date": "2026-01-15", "ew_end_date": "2027-01-15",
            "ew_km_cap": 125000,
            "claim_date": "2026-06-01", "claim_odometer_km": 48000,
            "failed_component": "Turbocharger",
            "failure_category": "technical", "failure_type": "noise",
            "vendor_involved": False, "vendor_repair": False,
            "claim_amount": 18000, "recommender": "Warranty Claim Manager",
        }
        label_ok = checker.resolve_model(m.get("label")) == key
        key_ok = checker.resolve_model(key) == key
        err = None
        res = None
        try:
            res = checker.run(claim, build_history(), DOCS)
        except Exception as e:
            err = f"{type(e).__name__}: {e}"

        b = {}
        no_sched = False
        if res:
            for r in res["results"]:
                if r["id"] in ("B2", "B3", "B4"):
                    b[r["id"]] = r["verdict"]
                    if "no schedule" in r["reason"] or "no oil-change interval" in r["reason"]:
                        no_sched = True

        raw = raw_exists(m.get("manual"))
        if err:
            status = "ERROR"
        elif not (label_ok and key_ok):
            status = "LABEL?"
        elif no_sched:
            status = "NO_SCHED"
        else:
            status = "OK"

        entry = {
            "key": key,
            "label": m.get("label"),
            "fuel": m.get("fuel"),
            "manual": m.get("manual"),
            "resolve_key_ok": key_ok,
            "resolve_label_ok": label_ok,
            "raw_extract": raw,
            "overall": res["overall"]["status"] if res else None,
            "B2": b.get("B2"), "B3": b.get("B3"), "B4": b.get("B4"),
            "status": status,
            "error": err,
        }
        report.append(entry)
        print(f"{status:9s} {key:22s} {str(label_ok):10s} {str(b.get('B2','-')):7s} "
              f"{str(b.get('B3','-')):7s} {str(b.get('B4','-')):7s} {'Y' if raw else 'n'}")

    outdir = os.path.join(ROOT, "output")
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, "validate_all_models.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    ok = sum(1 for e in report if e["status"] == "OK")
    print(f"\n{ok}/{len(report)} models OK  ->  {out}")


if __name__ == "__main__":
    main()
