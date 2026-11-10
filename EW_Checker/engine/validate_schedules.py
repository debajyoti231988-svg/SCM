"""Validate schedules/schedules.json structure (required keys, numeric km/months)."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "..", "schedules", "schedules.json")

def main():
    with open(PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    models = data["models"]
    errs = []
    for key, m in models.items():
        for req in ("label", "manual", "fuel", "service_interval"):
            if req not in m:
                errs.append(f"{key}: missing {req}")
        si = m.get("service_interval", {})
        for f in ("km", "months"):
            v = si.get(f)
            if not isinstance(v, (int, float)) or v <= 0:
                errs.append(f"{key}: service_interval.{f} invalid ({v})")
        oc = m.get("oil_change")
        if oc is not None:
            for f in ("km", "months"):
                v = oc.get(f)
                if not isinstance(v, (int, float)) or v <= 0:
                    errs.append(f"{key}: oil_change.{f} invalid ({v})")
        for r in m.get("replacements", []):
            if "item" not in r:
                errs.append(f"{key}: replacement missing item")
            for f in ("km", "months"):
                if f in r and r[f] is not None and not isinstance(r[f], (int, float)):
                    errs.append(f"{key}: {r.get('item')}.{f} invalid ({r[f]})")
    print(f"models: {len(models)}")
    for key, m in models.items():
        oc = m.get("oil_change")
        ocstr = f"{oc.get('km')}k/{oc.get('months')}m" if oc else "EV"
        print(f"  {key:22s} {m.get('label',''):22s} fuel={m.get('fuel')} service={m['service_interval']['km']}k/{m['service_interval']['months']}m oil={ocstr} repl={len(m.get('replacements',[]))}")
    if errs:
        print("\nERRORS:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("\nOK")

if __name__ == "__main__":
    main()
