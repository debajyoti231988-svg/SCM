import os, sys, json, re, logging
from pypdf import PdfReader

# Suppress the "fontTools is required..." noise from pypdf.
logging.getLogger("pypdf").setLevel(logging.ERROR)
logging.getLogger("pypdf._font").setLevel(logging.ERROR)

# A page is a *schedule table* page if it contains these markers (NOT the TOC entry).
TABLE_MARKERS = [
    "change engine oil", "every service", "change coolant", "replace brake fluid",
    "replace air filter", "timing", "fead", "spark plug", "transaxle oil",
    "gear oil", "replace fuel filter", "service schedule",
]
# Header rows look like "Months 0 2 6 12 18 24 ..." — a schedule table page has this.
MONTHS_RE = re.compile(r"Months\s+\d+\s+\d+\s+\d+", re.I)

def is_schedule_table_page(text):
    low = text.lower()
    if MONTHS_RE.search(text):
        return True
    if "service schedule" in low and any(m in low for m in TABLE_MARKERS if m != "service schedule"):
        return True
    return sum(1 for m in TABLE_MARKERS if m in low) >= 2

def find_schedule_pages(reader):
    hits = []
    for i, page in enumerate(reader.pages):
        try:
            t = page.extract_text() or ""
        except Exception:
            continue
        if is_schedule_table_page(t):
            hits.append(i)
    return hits

def extract_window(reader, hits, span=10):
    if not hits:
        return ""
    start = hits[0]
    end = min(len(reader.pages), start + span + 1)
    parts = []
    for i in range(start, end):
        try:
            t = reader.pages[i].extract_text() or ""
        except Exception as e:
            t = f"[error page {i+1}: {e}]"
        parts.append(f"\n===== PAGE {i+1} =====\n{t}")
    return "".join(parts)

# Real owner manuals only — skip infotainment/connectnext/customer-info and obvious duplicates.
SKIP = re.compile(r"infotainment|connectnext|user manual|hangout|pdf-test|7-inch|8-8inch|7_inch|kite5|dark-stealth|festive|dicor|storme|osb|_txt_", re.I)

def main(base):
    folder = os.path.join(base, "OWNERS MANUAL")
    outdir = os.path.join(base, "EW_Checker", "schedules", "raw")
    os.makedirs(outdir, exist_ok=True)
    report = []
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(".pdf") or SKIP.search(fn):
            continue
        p = os.path.join(folder, fn)
        try:
            r = PdfReader(p)
        except Exception as e:
            report.append({"file": fn, "error": str(e)})
            continue
        hits = find_schedule_pages(r)
        txt = extract_window(r, hits)
        stem = os.path.splitext(fn)[0]
        out = os.path.join(outdir, "_sched_" + re.sub(r"[^A-Za-z0-9._-]+", "_", stem) + ".txt")
        if txt.strip():
            with open(out, "w", encoding="utf-8") as f:
                f.write(txt)
        report.append({"file": fn, "pages": len(r.pages), "schedule_hits": [h+1 for h in hits], "out": os.path.basename(out) if txt.strip() else None})
    with open(os.path.join(outdir, "_extract_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    for r in report:
        print(f"{r['file']:55s} pages={r.get('pages',0):4d} hits={r.get('schedule_hits',[])} out={r.get('out')}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
