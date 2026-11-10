"""
Parse a claim input file into {claim, history, docs}.

Supported:
  .xlsx — expected sheets: "Claim" (field/value pairs), "ServiceHistory" (rows),
          optional "Documents" (doc_id/status/note).
  .csv  — service-history rows with a header row (flexible column mapping).
  .pdf  — best-effort extraction of service records (date + km) from text.
"""
import os, re, csv, json
from datetime import datetime, date

CLAIM_FIELDS = [
    "dealer_code", "dealer_name", "reg_no", "vin", "model", "fuel_type", "delivery_date",
    "ew_start_date", "ew_end_date", "ew_km_cap", "claim_date", "claim_odometer_km",
    "failed_component", "failure_category", "failure_type", "vendor_involved",
    "vendor_repair", "claim_amount", "recommender", "recommender_justification",
    "deviation_item", "deviation_delta_days", "deviation_delta_km", "deviation_related",
    "shq_required", "major_service_missed", "scheduled_part_missed",
]

COL_ALIASES = {
    "service_date": ["service_date", "date", "service date", "date of service", "srv date"],
    "odometer_km": ["odometer_km", "odometer", "km", "kms", "odometer reading", "odo"],
    "workshop": ["workshop", "dealer", "service center", "asc"],
    "authorized": ["authorized", "authorized_workshop", "auth", "tata"],
    "oil_change": ["oil_change", "oil change", "engine oil"],
    "major_service": ["major_service", "major service"],
    "items_replaced": ["items_replaced", "items replaced", "parts replaced", "replaced"],
    "operations_performed": ["operations_performed", "operations", "work done", "job"],
    "deviation": ["deviation", "deviated"],
    "deviation_justification": ["deviation_justification", "justification", "remarks", "notes", "note"],
}

def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())

def _map_columns(headers):
    hmap = {}
    for i, h in enumerate(headers):
        key = _norm(h)
        for canon, aliases in COL_ALIASES.items():
            if key in [_norm(a) for a in aliases] and canon not in hmap:
                hmap[canon] = i
    return hmap

def _to_bool(v):
    if v in (None, ""):
        return False
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "yes", "y", "true", "t", "x", "✓", "authorized", "authorised", "yes*")

def parse_date_cell(v):
    if v in (None, ""):
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()

def parse_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    claim, history, docs = {}, [], []
    if "Claim" in wb.sheetnames:
        ws = wb["Claim"]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row and row[0]:
                k = _norm(row[0])
                v = row[1] if len(row) > 1 else ""
                claim[k] = parse_date_cell(v)
    if "ServiceHistory" in wb.sheetnames:
        ws = wb["ServiceHistory"]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return claim, history, docs
        headers = [str(h) if h else "" for h in rows[0]]
        hmap = _map_columns(headers)
        for row in rows[1:]:
            if not row or all(c in (None, "") for c in row):
                continue
            rec = {}
            for canon, idx in hmap.items():
                v = row[idx] if idx < len(row) else ""
                if canon in ("authorized", "oil_change", "major_service", "deviation"):
                    rec[canon] = _to_bool(v)
                elif canon == "odometer_km":
                    rec[canon] = v
                else:
                    rec[canon] = str(v).strip() if v not in (None, "") else ""
            rec["service_date"] = parse_date_cell(rec.get("service_date"))
            history.append(rec)
    if "Documents" in wb.sheetnames:
        ws = wb["Documents"]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row and row[0]:
                docs.append({"doc_id": str(row[0]).strip().upper(),
                             "status": str(row[1]).strip().lower() if len(row) > 1 and row[1] else "missing",
                             "note": str(row[2]).strip() if len(row) > 2 and row[2] else ""})
    return claim, history, docs

def parse_csv(path):
    claim, history, docs = {}, [], []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = list(csv.reader(f))
    if not reader:
        return claim, history, docs
    headers = [h.strip() for h in reader[0]]
    hmap = _map_columns(headers)
    for row in reader[1:]:
        if not row or all(c in (None, "") for c in row):
            continue
        rec = {}
        for canon, idx in hmap.items():
            v = row[idx] if idx < len(row) else ""
            if canon in ("authorized", "oil_change", "major_service", "deviation"):
                rec[canon] = _to_bool(v)
            else:
                rec[canon] = str(v).strip() if v not in (None, "") else ""
        rec["service_date"] = parse_date_cell(rec.get("service_date"))
        history.append(rec)
    return claim, history, docs

DATE_RE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b")
KM_RE = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d{4,6})\s*(?:km|kms)?\b", re.I)
# Tata CRM "Service History" export: each record is a "SH-Int-…" block; the km sits
# immediately before the Service-Type label on its line.
SERVICE_TYPE_RE = re.compile(
    r"(\d[\d,]*)\s*(Running\s+Repairs|Paid\s+Service|First\s+Free\s+Service|Second\s+Free\s+Service|Third\s+Free\s+Service|Campaign|Emergency\s+Breakdown|Accident|Breakdown)\b",
    re.I)
SH_RE = re.compile(r"SH-Int-\S*")
OIL_RE = re.compile(r"0w20|5w30|10w40|15w40|engine oil|oil change|oil\s*&\s*filter|oil filter|major service|serv sch kit|synthetic", re.I)
ITEM_RE = re.compile(r"coolant|brake fluid|brake oil|clutch fluid|air filter|cabin filter|polan filter|ac filter|fuel filter|diesel filter|pollen filter|pm2\.5|pm 2\.5|spark plug|timing|fead|accessory belt|auxiliary belt|gear oil|transaxle|atf|gearbox oil|transmission oil|engine oil|oil filter|serv sch kit|filtering element|glow plug", re.I)

def _mk_date(m):
    y = int(m.group(3)); y = y + 2000 if y < 100 else y
    try:
        return date(y, int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None

def parse_pdf(path):
    """Parse a service-history PDF.

    Handles the Tata CRM "Service History" export (SH-Int- blocks) first; falls back to
    a generic date+odometer scan for other PDFs. Scanned/image PDFs yield no records.
    """
    from pypdf import PdfReader
    import logging
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    r = PdfReader(path)
    full = "\n".join((p.extract_text() or "") for p in r.pages)

    records = []
    shs = list(SH_RE.finditer(full))
    if shs:
        for i, m in enumerate(shs):
            end = shs[i + 1].start() if i + 1 < len(shs) else len(full)
            block = full[m.start():end]
            d = DATE_RE.search(block)
            t = SERVICE_TYPE_RE.search(block)
            if not (d and t):
                continue
            dd = _mk_date(d)
            if dd is None:
                continue
            km = t.group(1).replace(",", "")
            low = block.lower()
            records.append({
                "service_date": dd.isoformat(), "odometer_km": km, "workshop": "",
                "authorized": True, "oil_change": bool(OIL_RE.search(low)),
                "major_service": ("major service" in low),
                "service_type": t.group(2),
                "items_replaced": ", ".join(sorted(set(x.title() for x in ITEM_RE.findall(low)))),
                "operations_performed": block[:200], "deviation": False, "deviation_justification": "",
            })

    if not records:
        # generic fallback: remove the date before hunting the odometer (year != km)
        lines = full.splitlines()
        date_hits, km_hits = [], []
        for i, line in enumerate(lines):
            cleaned = line
            for m in DATE_RE.finditer(line):
                dd = _mk_date(m)
                if dd:
                    date_hits.append((dd, i))
                    cleaned = cleaned.replace(m.group(0), " ", 1)
            for m in KM_RE.finditer(cleaned):
                val = m.group(1).replace(",", "")
                if val.isdigit() and len(val) >= 4:
                    km_hits.append((int(val), i, cleaned))
        used = set()
        for d, di in date_hits:
            best = None
            for k, ki, kline in km_hits:
                if ki in used:
                    continue
                dist = abs(ki - di)
                if dist <= 2 and (best is None or dist < best[0]):
                    best = (dist, k, ki, kline)
            if best:
                dist, k, ki, kline = best
                used.add(ki)
                ctx = (lines[di] + " " + kline) if 0 <= di < len(lines) else kline
                records.append({
                    "service_date": d.isoformat(), "odometer_km": k, "workshop": "",
                    "authorized": True, "oil_change": bool(OIL_RE.search(ctx)),
                    "major_service": False, "service_type": "",
                    "items_replaced": ", ".join(sorted(set(x.title() for x in ITEM_RE.findall(ctx)))),
                    "operations_performed": ctx.strip()[:200], "deviation": False, "deviation_justification": "",
                })

    records.sort(key=lambda x: (x["service_date"], int(x["odometer_km"]) if str(x["odometer_km"]).isdigit() else 0))
    seen, out = set(), []
    for rec in records:
        key = (rec["service_date"], rec["odometer_km"])
        if key in seen:
            continue
        seen.add(key)
        out.append(rec)
    return {}, out, []

def parse_input(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return parse_xlsx(path)
    if ext == ".csv":
        return parse_csv(path)
    if ext == ".pdf":
        return parse_pdf(path)
    raise ValueError(f"unsupported input type: {ext}")
