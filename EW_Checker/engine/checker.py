"""
EW Claim Service-History Checker — rules engine.

Reads rules/rules.json, schedules/schedules.json, config/parts_coverage.json and a
claim (header + service history + document checklist), then evaluates every SU978DZ
Annexure A/B/C/D point and returns a verdict + an explicit reason per check.
"""
import json, os, re
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# Tolerances (configurable) — all in km / days.
SERVICE_TOL_KM = 2000      # a "service done" match window for presence checks
SERVICE_TOL_DAYS = 61      # ~2 months
OIL_KM_LIMIT = 1000        # SU978DZ / T&C 2A
OIL_DAYS_LIMIT = 30
OIL_KM_UPPER = 3000        # SHQ band
OIL_DAYS_UPPER = 90
MAX_DEVIATION_INSTANCES = 2

def parse_date(s):
    if s in (None, "", "None"):
        return None
    if isinstance(s, (date, datetime)):
        return s.date() if isinstance(s, datetime) else s
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%b %d %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m:
        d, mo, y = m.groups()
        return date(int(y) if len(y) == 4 else 2000 + int(y), int(mo), int(d))
    return None

def _num(v):
    if v in (None, "", "None"):
        return None
    try:
        return float(str(v).replace(",", "").strip())
    except (ValueError, TypeError):
        return None

def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def _text_match(haystack, needle):
    if not needle:
        return False
    return needle.lower() in (haystack or "").lower()

def gen_due_points(interval_km, interval_months, claim_km, claim_date, delivery_date, first_km=None, first_months=None):
    """Generate scheduled due points (km, date) up to the claim point."""
    if not interval_km or not interval_months or not delivery_date or not claim_date:
        return []
    pts = []
    k = first_km if first_km is not None else interval_km
    m = first_months if first_months is not None else interval_months
    while k <= claim_km and (add_months(delivery_date, m) <= claim_date):
        pts.append({"km": k, "date": add_months(delivery_date, m)})
        k += interval_km
        m += interval_months
    return pts

def add_months(d, months):
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    import calendar
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)

def nearest_record(records, due_km, due_date, tol_km, tol_days):
    """Return the closest service record within tolerance, else None."""
    best, best_score = None, None
    for r in records:
        rk = _num(r.get("odometer_km") or r.get("km"))
        rd = parse_date(r.get("service_date") or r.get("date"))
        if rk is None:
            continue
        dkm = abs(rk - due_km)
        ddays = abs((rd - due_date).days) if rd else tol_days
        if dkm <= tol_km and ddays <= tol_days:
            score = dkm + ddays
            if best_score is None or score < best_score:
                best, best_score = r, score
    return best

def deviation(rec, due_km, due_date):
    rk = _num(rec.get("odometer_km") or rec.get("km"))
    rd = parse_date(rec.get("service_date") or rec.get("date"))
    dkm = abs(rk - due_km) if rk is not None else None
    ddays = abs((rd - due_date).days) if rd else None
    return ddays, dkm

def classify_dev(ddays, dkm):
    """Return (violates_1mo, beyond_3mo) using whichever-is-higher logic."""
    if ddays is None and dkm is None:
        return False, False
    over_days = ddays is not None and ddays > OIL_DAYS_LIMIT
    over_km = dkm is not None and dkm > OIL_KM_LIMIT
    v1 = over_days or over_km
    beyond_days = ddays is not None and ddays > OIL_DAYS_UPPER
    beyond_km = dkm is not None and dkm > OIL_KM_UPPER
    # "whichever is higher": beyond only when it exceeds BOTH limits.
    b3 = beyond_days and beyond_km if (ddays is not None and dkm is not None) else (beyond_days or beyond_km)
    return v1, b3

def classify_gap(gap_km, gap_days, interval_km, interval_months):
    """Classify a service/oil gap into OK / MATRIX / SHQ with the precise over-run.

    Band logic per SU978DZ Annexure C:
      <= 1 month / 1,000 km over   -> OK (no deviation)
      1mo..3mo / 1,000..3,000 km   -> MATRIX (matrix approval, C3)
      > 3 months / 3,000 km        -> SHQ   (SHQ approval, C2)
    """
    km_over = round(gap_km - interval_km, 1)
    days_over = gap_days - round(interval_months * 30.44)
    if km_over > OIL_KM_UPPER or days_over > OIL_DAYS_UPPER:
        band = "SHQ"
    elif km_over > OIL_KM_LIMIT or days_over > OIL_DAYS_LIMIT:
        band = "MATRIX"
    else:
        band = "OK"
    return band, km_over, days_over

def fmt_dev(d):
    over = []
    if d["km_over"] > 0:
        over.append(f"+{int(d['km_over'])} km")
    if d["days_over"] > 0:
        over.append(f"+{int(d['days_over'])} d")
    ov = " & ".join(over) if over else "on time"
    band_txt = {"MATRIX": "matrix approval (C3)", "SHQ": "SHQ approval (C2)"}.get(d["band"], d["band"])
    return f"{d['type']}: {d['from']} → {d['to']} = {ov} over {d['interval']} → {band_txt}"

# Non-oil maintenance items checked by B4, mapped to the part-description keywords
# found in a service record. Oil/fuel/air filters are bundled in the "serv sch kit"
# at oil-change services, so they are covered by B3 (oil-change gap) and skipped here.
ITEM_ALIASES = {
    "coolant": ["coolant"],
    "brake fluid": ["brake fluid", "brake oil", "clutch fluid"],
    "spark plug": ["spark plug", "serv sch kit", "service kit", "schedule kit"],
    "timing": ["timing"],
    "fead": ["fead", "accessory belt", "auxiliary belt"],
    "transaxle": ["gear oil", "transaxle", "atf", "gearbox oil", "transmission oil"],
    "pollen": ["pollen", "polan", "ac filter", "cabin filter", "pm2.5", "pm 2.5"],
    "fuel filter": ["fuel filter", "diesel filter", "serv sch kit", "service kit", "schedule kit"],
    "air filter": ["air filter", "filtering element", "serv sch kit", "service kit", "schedule kit"],
}
# Engine oil & oil filter are tracked by B3 (oil change), which already keys off the
# "serv sch kit" + oil part numbers. Fuel/air filter are matched via the kit too.
SKIP_ITEM_WORDS = ("engine oil", "oil filter")

def item_aliases(item_name):
    low = item_name.lower()
    kws = []
    for key, aliases in ITEM_ALIASES.items():
        if key in low:
            kws.extend(aliases)
    return kws

def dedup_devs(devs):
    """Merge deviations that share the same gap (e.g. oil + fuel filter both late via
    the same 'serv sch kit' = ONE deviation instance, not two)."""
    seen, out = {}, []
    for d in devs:
        fm = re.search(r"\d+", d["from"])
        to = re.search(r"\d+", d["to"])
        key = (int(fm.group(0)) if fm else None, int(to.group(0)) if to else None)
        if key in seen:
            seen[key]["type"] += " + " + d["type"]
        else:
            seen[key] = dict(d)
            out.append(seen[key])
    return out

class Checker:
    def __init__(self):
        self.rules = load_json(os.path.join(ROOT, "rules", "rules.json"))["rules"]
        self.schedules = load_json(os.path.join(ROOT, "schedules", "schedules.json"))["models"]
        self.parts = load_json(os.path.join(ROOT, "config", "parts_coverage.json"))

    # ---------- helpers ----------
    @staticmethod
    def _label_base(label):
        """'Nexon (ICE — Petrol & Diesel)' -> 'nexon'; 'Nexon EV' -> 'nexon ev'."""
        low = (label or "").lower().strip()
        for sep in ("(", "—", "–", "-"):
            i = low.find(sep)
            if i != -1:
                low = low[:i]
        return low.strip()

    def _candidates(self, model):
        """Schedule keys whose human label base-name matches the given model string."""
        sched = self.schedules
        low = str(model or "").strip().lower()
        if not low:
            return []
        for key in sched:
            if key.lower() == low:
                return [key]
        for key, v in sched.items():
            if (v.get("label") or "").strip().lower() == low:
                return [key]
        target = self._label_base(low)
        if not target:
            return []
        cands = []
        for key, v in sched.items():
            base = self._label_base(v.get("label"))
            if base == target or base.startswith(target + " "):
                cands.append(key)
        return cands

    def resolve_model(self, model, fuel_type=None):
        """Map a model key or human label ('Altroz', 'Nexon EV') to a schedule key.

        Uses fuel_type to disambiguate variants (e.g. 'Harrier' + 'diesel' ->
        harrier_ice_diesel). Returns the canonical key, or None when unmatched or
        ambiguous without a usable fuel_type.
        """
        cands = self._candidates(model)
        if not cands:
            return None
        if len(cands) == 1:
            return cands[0]
        fuel = (fuel_type or "").strip().lower()
        if fuel:
            for key in cands:
                fuels = [f.lower() for f in self.schedules[key].get("fuel", [])]
                if fuel in fuels:
                    return key
        return None

    def _sched(self, claim):
        resolved = self.resolve_model(claim.get("model"), claim.get("fuel_type"))
        return self.schedules.get(resolved) if resolved else None

    def _model_hint(self, model):
        cands = self._candidates(model)
        if cands:
            return "did you mean one of: " + ", ".join(sorted(cands)) + "?"
        return "valid keys: " + ", ".join(sorted(self.schedules))

    def _res(self, rid, status, reason, evidence=None):
        r = next(x for x in self.rules if x["id"] == rid)
        return {"id": rid, "section": r["section"], "check": r["check"],
                "verdict": status, "reason": reason, "evidence": evidence or {}}

    def _detect_deviations(self, claim, history):
        """Return every service-history deviation (service gaps + oil-change gaps)
        with the exact over-run and routing band (MATRIX / SHQ)."""
        s = self._sched(claim)
        if not s:
            return []
        cd = parse_date(claim.get("claim_date")); ckm = _num(claim.get("claim_odometer_km"))
        dd = parse_date(claim.get("delivery_date"))
        if not (cd and ckm is not None and dd):
            return []
        def ordered(records):
            out = []
            for r in records:
                rk = _num(r.get("odometer_km") or r.get("km"))
                rd = parse_date(r.get("service_date") or r.get("date"))
                if rk is not None and rd is not None:
                    out.append((rd, rk))
            out.sort()
            return out
        devs = []
        # 1) scheduled-service interval gaps
        si = s["service_interval"]
        recs = ordered(history)
        prev_km, prev_date = 0.0, dd
        for rd, rk in recs:
            if rk <= ckm and rd <= cd:
                band, ko, do = classify_gap(rk - prev_km, (rd - prev_date).days, si["km"], si["months"])
                if band != "OK":
                    devs.append({"type": "service gap", "from": f"{int(prev_km)}km/{prev_date}",
                                 "to": f"{int(rk)}km/{rd}", "gap_km": round(rk - prev_km),
                                 "gap_days": (rd - prev_date).days, "km_over": ko, "days_over": do,
                                 "band": band, "interval": f"{si['km']}km/{si['months']}mo"})
                prev_km, prev_date = rk, rd
        if prev_km > 0:
            band, ko, do = classify_gap(ckm - prev_km, (cd - prev_date).days, si["km"], si["months"])
            if band != "OK":
                devs.append({"type": "service gap", "from": f"{int(prev_km)}km/{prev_date}",
                             "to": f"claim {int(ckm)}km/{cd}", "gap_km": round(ckm - prev_km),
                             "gap_days": (cd - prev_date).days, "km_over": ko, "days_over": do,
                             "band": band, "interval": f"{si['km']}km/{si['months']}mo"})
        # 2) oil-change gaps
        if s.get("oil_change"):
            oc = s["oil_change"]
            oils = ordered([r for r in history if bool(r.get("oil_change"))])
            if not oils:
                oils = ordered([r for r in history if bool(r.get("major_service"))])
            prev_km, prev_date = 0.0, dd
            for rd, rk in oils:
                if rk <= ckm and rd <= cd:
                    band, ko, do = classify_gap(rk - prev_km, (rd - prev_date).days, oc["km"], oc["months"])
                    if band != "OK":
                        devs.append({"type": "oil change", "from": f"{int(prev_km)}km/{prev_date}",
                                     "to": f"{int(rk)}km/{rd}", "gap_km": round(rk - prev_km),
                                     "gap_days": (rd - prev_date).days, "km_over": ko, "days_over": do,
                                     "band": band, "interval": f"{oc['km']}km/{oc['months']}mo"})
                    prev_km, prev_date = rk, rd
            if prev_km > 0:
                band, ko, do = classify_gap(ckm - prev_km, (cd - prev_date).days, oc["km"], oc["months"])
                if band != "OK":
                    devs.append({"type": "oil change", "from": f"{int(prev_km)}km/{prev_date}",
                                 "to": f"claim {int(ckm)}km/{cd}", "gap_km": round(ckm - prev_km),
                                 "gap_days": (cd - prev_date).days, "km_over": ko, "days_over": do,
                                 "band": band, "interval": f"{oc['km']}km/{oc['months']}mo"})
        # 3) scheduled part/fluid replacement gaps (non-oil maintenance items)
        fuel = (claim.get("fuel_type") or "").lower()
        for item in s.get("replacements", []):
            low = item["item"].lower()
            if any(w in low for w in SKIP_ITEM_WORDS):
                continue  # oil/fuel/air filter are bundled in the serv-sch kit (B3 covers oil)
            f = item.get("fuel")
            if f:
                fuels = f if isinstance(f, list) else [f]
                if fuel not in [x.lower() for x in fuels]:
                    continue
            ikm = item.get("km"); imo = item.get("months")
            if not ikm or not imo:
                continue
            kws = item_aliases(item["item"])
            if not kws:
                continue
            repl = []
            for r in history:
                rk = _num(r.get("odometer_km") or r.get("km"))
                if rk is None or rk > ckm:
                    continue
                hay = ((r.get("items_replaced") or "") + " | " + (r.get("operations_performed") or "")).lower()
                if any(kw in hay for kw in kws):
                    repl.append(rk)
            repl.sort()
            if not repl:
                # never replaced before the claim point, but first replacement is due → missed
                due = (ikm <= ckm) or (dd and add_months(dd, imo) <= cd)
                if due:
                    band, ko, _ = classify_gap(ckm, 0, ikm, imo)
                    if band != "OK":
                        devs.append({"type": item["item"], "from": "0km", "to": f"claim {int(ckm)}km",
                                     "gap_km": round(ckm), "gap_days": 0, "km_over": ko, "days_over": 0,
                                     "band": band, "interval": f"{ikm}km/{imo}mo"})
                continue
            prev = 0.0
            for rk in repl:
                band, ko, _ = classify_gap(rk - prev, 0, ikm, imo)
                if band != "OK":
                    devs.append({"type": item["item"], "from": f"{int(prev)}km", "to": f"{int(rk)}km",
                                 "gap_km": round(rk - prev), "gap_days": 0, "km_over": ko, "days_over": 0,
                                 "band": band, "interval": f"{ikm}km/{imo}mo"})
                prev = rk
            if prev > 0:
                band, ko, _ = classify_gap(ckm - prev, 0, ikm, imo)
                if band != "OK":
                    devs.append({"type": item["item"], "from": f"{int(prev)}km", "to": f"claim {int(ckm)}km",
                                 "gap_km": round(ckm - prev), "gap_days": 0, "km_over": ko, "days_over": 0,
                                 "band": band, "interval": f"{ikm}km/{imo}mo"})
        return dedup_devs(devs)

    def run(self, claim, history, docs=None):
        docs = docs or []
        resolved = self.resolve_model(claim.get("model"), claim.get("fuel_type"))
        if resolved:
            claim["model"] = resolved
        self._devs = self._detect_deviations(claim, history)
        results = []
        for fn in [self.v_check, self.a_check, self.b_check, self.c_check, self.d_check, self.m_check]:
            results.extend(fn(claim, history, docs))
        overall = self.compose(results)
        return {"claim": claim, "results": results, "overall": overall, "deviations": self._devs}

    # ---------- V: VIN identity ----------
    def v_check(self, claim, history, docs):
        from vin_decoder import decode, load_ref
        vin = claim.get("vin")
        dd = parse_date(claim.get("delivery_date"))
        ref_year = dd.year if dd else None
        d = decode(vin, ref_year)
        out = []
        if not vin:
            out.append(self._res("V1", "FAIL", "VIN not supplied"))
        elif not d["valid_format"]:
            out.append(self._res("V1", "FAIL", "; ".join(d["errors"])))
        elif d["check_digit_valid"]:
            out.append(self._res("V1", "PASS", f"VIN {d['vin']}: format valid, check digit OK"))
        elif d["check_digit_actual"] in ("0", "X"):
            out.append(self._res("V1", "REVIEW",
                                 f"VIN {d['vin']}: format valid; position-9 = {d['check_digit_actual']} (placeholder, check digit not computed) — verify manually"))
        else:
            out.append(self._res("V1", "REVIEW",
                                 f"VIN {d['vin']}: format valid; check digit {d['check_digit_actual']} ≠ computed {d['check_digit_expected']} (possible typo, or not computed by manufacturer) — verify"))

        if not vin or not d["valid_format"]:
            out.append(self._res("V2", "FAIL", "VIN cannot be decoded (see V1)"))
            return out
        issues = []
        if d["wmi"] != "MAT" and not d["manufacturer"]:
            issues.append(f"WMI {d['wmi']} is not a Tata passenger-vehicle WMI")
        if d["model_year"] is not None and dd and abs(d["model_year"] - dd.year) > 1:
            issues.append(f"VIN model year {d['model_year']} vs delivery year {dd.year} mismatch")
        ref = load_ref()["model_codes"]
        model = claim.get("model")
        model_verified = False
        if ref and model and ref.get(model):
            codes = ref[model]
            got = d["model_code"]  # positions 4-8 (full VDS)
            if got in codes or d["model_char"] in codes:
                model_verified = True
            else:
                issues.append(f"VIN model code '{got}' does not match claimed model '{model}'")
        if issues:
            out.append(self._res("V2", "FAIL", "; ".join(issues)))
        elif not model_verified:
            out.append(self._res("V2", "REVIEW",
                                 f"WMI={d['wmi']} ({d['manufacturer']}); VIN MY={d['model_year']} vs delivery {dd.year if dd else '?'}; model code '{d['model_code']}' not auto-verified (no mapping) — verify manually"))
        else:
            out.append(self._res("V2", "PASS",
                                 f"WMI={d['wmi']} ({d['manufacturer']}); VIN MY={d['model_year']} vs delivery {dd.year if dd else '?'}; model code '{d['model_char']}' matches '{model}'"))
        return out

    # ---------- A: mandatory documents ----------
    def a_check(self, claim, history, docs):
        out = []
        dmap = {d.get("doc_id"): d for d in docs}
        def st(did):
            d = dmap.get(did, {})
            return (d.get("status") or "missing").lower(), (d.get("note") or "")
        for rid, did in [("A1","A1"),("A2","A2"),("A3","A3"),("A4","A4"),("A8","A8"),("A11","A11")]:
            s, note = st(did)
            status = "PASS" if s == "present" else ("N_A" if s == "n_a" else "MISSING")
            out.append(self._res(rid, status, f"{did}: {s}" + (f" — {note}" if note else ""), {"doc_id": did}))
        # A5 video — applicability from failure_type
        s, note = st("A5")
        ft = (claim.get("failure_type") or "").lower()
        needs_video = any(k in ft for k in ("noise", "leak", "vibration", "smoke", "sound"))
        if s == "present":
            out.append(self._res("A5", "PASS", f"video present — {note or 'attached'}"))
        elif needs_video:
            out.append(self._res("A5", "MISSING", f"failure_type='{ft}' requires video evidence but none attached"))
        else:
            out.append(self._res("A5", "N_A", f"failure_type='{ft}' does not require video evidence"))
        # A7 THD — technical/complex
        s, note = st("A7")
        cat = (claim.get("failure_category") or "").lower()
        needs_thd = any(k in cat for k in ("technical", "complex"))
        if s == "present":
            out.append(self._res("A7", "PASS", f"THD present — {note or 'attached'}"))
        elif needs_thd:
            out.append(self._res("A7", "MISSING", f"failure_category='{cat}' (technical/complex) requires THD report"))
        else:
            out.append(self._res("A7", "N_A", f"failure_category='{cat}' not technical/complex; THD not mandated"))
        # A9/A10 vendor
        s9, n9 = st("A9")
        if claim.get("vendor_involved"):
            out.append(self._res("A9", "PASS" if s9 == "present" else "MISSING",
                                 f"vendor involved; inspection report/quotation {s9}" + (f" — {n9}" if n9 else "")))
        else:
            out.append(self._res("A9", "N_A", "no external vendor involved"))
        s10, n10 = st("A10")
        if claim.get("vendor_repair"):
            out.append(self._res("A10", "PASS" if s10 == "present" else "MISSING",
                                 f"vendor repair; GST invoice {s10}" + (f" — {n10}" if n10 else "")))
        else:
            out.append(self._res("A10", "N_A", "no external vendor repair"))
        # A6 service history
        s6, n6 = st("A6")
        out.append(self._res("A6", "PASS" if s6 == "present" else "MISSING",
                             f"service history {s6}; deviations highlighted={'yes' if s6=='present' else 'no'}" + (f" — {n6}" if n6 else "")))
        return out

    # ---------- B: eligibility ----------
    def b_check(self, claim, history, docs):
        out = []
        out.append(self._b1(claim))
        out.append(self._b2(claim, history))
        out.append(self._b3(claim, history))
        out.append(self._b4(claim, history))
        out.append(self._b5(claim, history))
        return out

    def _b1(self, claim):
        cd = parse_date(claim.get("claim_date"))
        es = parse_date(claim.get("ew_start_date"))
        ee = parse_date(claim.get("ew_end_date"))
        ckm = _num(claim.get("claim_odometer_km"))
        cap = _num(claim.get("ew_km_cap"))
        part = (claim.get("failed_component") or "").lower()
        window_ok = (cd and es and ee and es <= cd <= ee)
        km_ok = (ckm is not None and cap is not None and ckm <= cap)
        cov, excluded = self._part_coverage(part, ckm)
        issues = []
        if cd and es and ee and not window_ok:
            issues.append(f"date {claim.get('claim_date')} outside EW {claim.get('ew_start_date')}..{claim.get('ew_end_date')}")
        if ckm is not None and cap is not None and not km_ok:
            issues.append(f"km {ckm} exceeds cap {cap}")
        if excluded:
            issues.append(f"'{part}' is in Parts-Not-Covered")
        if issues:
            return self._res("B1", "FAIL", " | ".join(issues))
        required = {"claim date": cd, "EW start date": es, "EW end date": ee,
                    "claim odometer": ckm, "EW kilometre limit": cap,
                    "failed component": part.strip() or None}
        missing = [label for label, value in required.items() if value is None]
        if missing:
            return self._res("B1", "MISSING", "Verify " + ", ".join(missing))
        if cov == "unknown":
            return self._res("B1", "REVIEW", f"Verify coverage of '{part}' against the applicable EW terms")
        if cov == "subcap":
            return self._res("B1", "REVIEW", f"part '{part}' covered but has km sub-cap — verify {ckm} km vs cap")
        return self._res("B1", "PASS", f"in window {claim.get('ew_start_date')}..{claim.get('ew_end_date')}, km={ckm}/{cap}, part '{part}' covered")

    def _part_coverage(self, part, ckm):
        if not part:
            return "unknown", False
        excl = any(_text_match(part, k) for k in self.parts["excluded_keywords"])
        cov = any(_text_match(part, k) for k in self.parts["covered_keywords"])
        subcap = None
        for capkm, keys in self.parts["km_sub_caps"].items():
            if any(_text_match(part, k) for k in keys):
                subcap = int(capkm)
        if excl:
            return "excluded", True
        if subcap is not None and ckm is not None and ckm > subcap:
            return "subcap", False
        if cov:
            return "covered", False
        return "unknown", False

    def _b2(self, claim, history):
        s = self._sched(claim)
        if not s:
            return self._res("B2", "MISSING", f"no schedule loaded for model '{claim.get('model')}' — {self._model_hint(claim.get('model'))}")
        cd = parse_date(claim.get("claim_date")); ckm = _num(claim.get("claim_odometer_km"))
        dd = parse_date(claim.get("delivery_date"))
        if not (cd and ckm is not None and dd):
            return self._res("B2", "MISSING", "claim_date / claim_odometer_km / delivery_date required")
        recs = [r for r in history
                if _num(r.get("odometer_km") or r.get("km")) is not None
                and parse_date(r.get("service_date") or r.get("date")) is not None]
        recs = [r for r in recs if _num(r.get("odometer_km") or r.get("km")) <= ckm
                and parse_date(r.get("service_date") or r.get("date")) <= cd]
        if not recs:
            return self._res("B2", "FAIL", "no service records found in the attached history before the claim point")
        unauth = [r for r in recs if not bool(r.get("authorized", r.get("authorized_workshop", True)))]
        if unauth:
            return self._res("B2", "FAIL", f"{len(unauth)} service(s) done at a non-authorized workshop")
        devs = [d for d in getattr(self, "_devs", []) if d["type"] == "service gap"]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B2", "REVIEW", f"{len(devs)} service gap(s): {details}")
        return self._res("B2", "PASS",
                         f"{len(recs)} service visits found; all within {s['service_interval']['km']}km/{s['service_interval']['months']}mo")

    def _b3(self, claim, history):
        s = self._sched(claim)
        if not s or not s.get("oil_change"):
            fuel = (claim.get("fuel_type") or "").lower()
            if fuel == "ev" or (s and "ev" in s.get("fuel", [])):
                return self._res("B3", "N_A", f"EV model '{claim.get('model')}' — no engine oil-change schedule")
            return self._res("B3", "MISSING", f"no oil-change interval for model '{claim.get('model')}' — {self._model_hint(claim.get('model'))}")
        cd = parse_date(claim.get("claim_date")); ckm = _num(claim.get("claim_odometer_km"))
        dd = parse_date(claim.get("delivery_date"))
        if not (cd and ckm is not None and dd):
            return self._res("B3", "MISSING", "claim_date / claim_odometer_km / delivery_date required")
        oc = s["oil_change"]
        oils = [r for r in history if bool(r.get("oil_change"))]
        if not oils:
            oils = [r for r in history if bool(r.get("major_service"))]
        if not oils:
            return self._res("B3", "FAIL", "no oil-change records detected in the service history")
        devs = [d for d in getattr(self, "_devs", []) if d["type"] == "oil change"]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B3", "REVIEW", f"{len(devs)} oil-change deviation(s): {details}")
        return self._res("B3", "PASS",
                         f"{len(oils)} oil changes found; all within {oc['km']}km/{oc['months']}mo (+{OIL_DAYS_LIMIT}d/{OIL_KM_LIMIT}km)")

    def _b4(self, claim, history):
        s = self._sched(claim)
        if not s:
            return self._res("B4", "MISSING", f"no schedule for model '{claim.get('model')}' — {self._model_hint(claim.get('model'))}")
        devs = [d for d in getattr(self, "_devs", []) if d["type"] not in ("service gap", "oil change")]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B4", "REVIEW", f"{len(devs)} part/fluid replacement gap(s): {details}")
        return self._res("B4", "PASS", "all due non-oil consumables/fluids replaced on schedule")

    def _item_keywords(self, item):
        return [w for w in re.split(r"[^a-z]", item.lower()) if len(w) > 3]

    def _b5(self, claim, history):
        devs = []
        # deviations detected in B3/B4 are surfaced here via history justification
        for r in history:
            if r.get("deviation") or r.get("deviation_justification"):
                devs.append(r)
        unjust = [r for r in devs if not (r.get("deviation_justification") or claim.get("recommender_justification"))]
        if unjust:
            return self._res("B5", "FAIL", f"deviations={len(devs)}; unjustified={[r.get('service_date') for r in unjust]}")
        if devs:
            return self._res("B5", "PASS", f"{len(devs)} deviation(s) recorded & justified")
        return self._res("B5", "N_A", "no deviations detected in supplied history")

    # ---------- C: deviations ----------
    def c_check(self, claim, history, docs):
        out = []
        devs = getattr(self, "_devs", [])
        # C4: max 2 deviation instances during EW validity
        out.append(self._res("C4", "PASS" if len(devs) <= MAX_DEVIATION_INSTANCES else "FAIL",
                             f"deviation instances={len(devs)} (limit {MAX_DEVIATION_INSTANCES})"))
        shq_devs = [d for d in devs if d["band"] == "SHQ"]
        matrix_devs = [d for d in devs if d["band"] == "MATRIX"]
        # C2: beyond 3 months / 3,000 km => mandatory SHQ approval
        if shq_devs:
            out.append(self._res("C2", "FAIL", fmt_dev(shq_devs[0]) + ("…" if len(shq_devs) > 1 else "")))
        else:
            out.append(self._res("C2", "PASS", "no deviation beyond 3 months / 3,000 km"))
        # C3: 1mo/1,000km .. 3mo/3,000km band => matrix approval
        if matrix_devs:
            out.append(self._res("C3", "REVIEW", "; ".join(fmt_dev(d) for d in matrix_devs[:3]) + ("…" if len(matrix_devs) > 3 else "")))
        else:
            out.append(self._res("C3", "PASS", "no deviation in the 1mo/1,000km..3mo/3,000km band"))
        # C1: bearing on failure (needs the failed part; unrelated => case-to-case matrix)
        if devs:
            out.append(self._res("C1", "REVIEW",
                                 f"{len(devs)} deviation(s) — if unrelated to '{claim.get('failed_component')}', case-to-case per EW Approval Matrix"))
        else:
            out.append(self._res("C1", "N_A", "no deviation to classify"))
        return out

    # ---------- D: audit ----------
    def d_check(self, claim, history, docs):
        out = []
        dmap = {d.get("doc_id"): d for d in docs}
        missing = [did for did in ("A1","A2","A3","A4","A6","A8","A11") if (dmap.get(did, {}).get("status") or "missing").lower() != "present"]
        flags = claim.get("audit_flags") or []
        complete = not missing and not flags
        out.append(self._res("D1", "PASS" if complete else "FAIL",
                             f"docs complete={complete}; missing={missing}; authenticity flags={flags}"))
        out.append(self._res("D2", "FAIL" if flags else "PASS",
                             f"discrepancies/malpractice={flags or 'none'}; debit action={'yes' if flags else 'no'}"))
        scrap = dmap.get("A11", {}).get("status", "missing").lower()
        out.append(self._res("D3", "PASS" if scrap == "present" else "FAIL",
                             f"retained set incl. scrap report={scrap}"))
        return out

    # ---------- M: approval matrix ----------
    def m_check(self, claim, history, docs):
        amt = _num(claim.get("claim_amount"))
        if amt is None:
            return [self._res("M1", "MISSING", "claim_amount not supplied")]
        if amt <= 5000:
            band = "≤5,000"; init, appr = "Warranty Claim Manager", "Service Manager/GM"
        else:
            band = ">5,000"; init, appr = "Service Manager/GM", "CCM/ACCM"
        shq = self._shq_required(claim, history)
        status = "REVIEW" if shq else "PASS"
        reason = f"amount={amt} ({band}) ⇒ initiator={init}, approver={appr}; SHQ required={shq}"
        return [self._res("M1", status, reason)]

    def _shq_required(self, claim, history):
        # SHQ if: oil deviation > 3mo/3000km; a relevant scheduled part missed; a major service missed.
        if any(d.get("band") == "SHQ" for d in getattr(self, "_devs", [])):
            return True
        if claim.get("shq_required") in (True, "yes", 1, "1", "true", "True"):
            return True
        if claim.get("major_service_missed") or claim.get("scheduled_part_missed"):
            return True
        if claim.get("deviation_delta_days") is not None or claim.get("deviation_delta_km") is not None:
            ddays = _num(claim.get("deviation_delta_days")); dkm = _num(claim.get("deviation_delta_km"))
            _, b3 = classify_dev(ddays, dkm)
            if b3 and claim.get("deviation_related", True):
                return True
        return False

    # ---------- overall ----------
    def _issue(self, r):
        cat = "Other"
        if r["id"].startswith("V"):
            cat = "Vehicle ID (VIN)"
        elif r["id"].startswith("A"):
            cat = "Documents"
        elif r["id"].startswith("B"):
            cat = "Service history / coverage"
        elif r["id"].startswith("C") or r["id"] == "M1":
            cat = "Deviation / approval"
        return {"id": r["id"], "check": r["check"], "verdict": r["verdict"],
                "reason": r["reason"], "category": cat}

    def _headline(self, blocking):
        for r in blocking:
            if r["id"] == "B1":
                m = re.search(r"'([^']*)'", r["reason"])
                if "Parts-Not-Covered" in r["reason"] and m:
                    return f"Failed part “{m.group(1)}” is NOT covered under EW"
                if "outside EW" in r["reason"] or "exceeds cap" in r["reason"]:
                    return "Vehicle is outside the EW coverage window"
                return "Failure is not covered under EW"
        for r in blocking:
            if r["id"].startswith("V"):
                return "VIN / vehicle identity issue"
        b3 = next((r for r in blocking if r["id"] == "B3"), None)
        b2 = next((r for r in blocking if r["id"] == "B2"), None)
        b4 = next((r for r in blocking if r["id"] == "B4"), None)
        if b3 and (b2 or b4):
            return "Service history gaps + oil change not on schedule"
        if b3:
            return "Oil change not on schedule (deviation > 1 month / 1,000 km)"
        if b2:
            return "Scheduled service(s) missing or not at authorized workshop"
        if b4:
            return "Scheduled part/fluid replacement missed"
        return "Service history is not compliant"

    def compose(self, results):
        devs = getattr(self, "_devs", [])
        shq_devs = [d for d in devs if d["band"] == "SHQ"]
        blocking = [r for r in results if r["verdict"] == "FAIL" and (r["id"].startswith("B") or r["id"].startswith("V"))]
        missing_a = [r for r in results if r["verdict"] == "MISSING" and r["id"].startswith("A")]
        unresolved = [r for r in results if r["id"].startswith("B") and r["verdict"] in ("MISSING", "REVIEW")]
        notes = [r for r in results if r["verdict"] == "REVIEW" and r["id"].startswith("V")]

        if blocking:
            status = "NOT COVERED"
            headline = self._headline(blocking)
            issues = [self._issue(r) for r in blocking]
        elif len(devs) > MAX_DEVIATION_INSTANCES:
            status = "NOT COVERED"
            headline = f"{len(devs)} deviations — exceeds the maximum of {MAX_DEVIATION_INSTANCES} allowed"
            issues = []
        elif missing_a:
            status = "HOLD — incomplete documentation"
            headline = "Mandatory documents missing"
            issues = [self._issue(r) for r in missing_a]
        elif unresolved:
            status = "HOLD — verify eligibility"
            headline = "Coverage or service evidence requires verification"
            issues = [self._issue(r) for r in unresolved]
        elif shq_devs:
            status = "SHQ APPROVAL REQUIRED"
            headline = f"{len(shq_devs)} deviation(s) beyond 3 months / 3,000 km — SHQ approval required"
            issues = []
        elif devs:
            status = "REFER to Approval Matrix"
            headline = f"{len(devs)} service-history deviation(s) — matrix approval (C3)"
            issues = []
        else:
            status = "COVERED — recommend approval"
            headline = "No service-history deviations"
            issues = [self._issue(r) for r in notes]
        if issues:
            summary = "; ".join(x["reason"] for x in issues)
        elif status == "COVERED — recommend approval":
            summary = "all checks passed (N_A justified)"
        else:
            summary = headline
        return {"status": status, "headline": headline, "summary": summary, "issues": issues}
