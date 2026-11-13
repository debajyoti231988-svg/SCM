# EW Claim Service-History Checker (Master Project)

Automated point-wise checker that decides whether an **Extended Warranty (EW) claim** can be
**covered / not covered**, by validating the vehicle's **service history** against the
**SU978DZ** guidelines (Annexures A/B/C/D), the EW Terms & Conditions, and the per-model
**Owner Manual service schedules**.

Every check produces a **verdict + an explicit reason**, so the claim file always answers
"*what was checked and why*".

CRM/DMS transaction controls are a separate submission gate. Review
`rules/OPERATIONAL_CONTROLS.md` for the 2022 invoice/reopen rules and the 2025
special-charge cap before submitting a claim. These controls are documented but are not
automatically evaluated by the current checker inputs.

---

## Folder layout

```
EW_Checker/
├── rules/
│   ├── rules.json        # machine-readable point-wise rules (measures + verdict logic)
│   ├── RULES.md          # human-readable point-wise analysis & reason templates
│   └── OPERATIONAL_CONTROLS.md # CRM/DMS submission gates outside the engine
├── schedules/
│   ├── schedules.json    # per-model maintenance schedule DB (from owner manuals)
│   └── raw/              # extracted schedule pages (source of truth)
├── config/
│   └── parts_coverage.json  # covered/excluded/km-capped part keywords (for B1)
├── engine/
│   ├── checker.py        # rules engine (all A/B/C/D + approval matrix)
│   ├── parse_service_history.py  # reads .xlsx/.csv/.pdf service history
│   ├── report.py         # writes the Excel verdict report
│   ├── run_claim.py      # CLI entry point
│   ├── extract_schedules.py     # rebuilds schedules/raw/ from the owner manuals
│   └── make_template.py  # regenerates the blank input template
├── templates/
│   └── claim_template.xlsx       # blank claim input (Claim + ServiceHistory + Documents)
├── sample/               # worked example (claim + history + generated report)
└── output/               # generated per-claim reports
```

## Web GUI (for workshop staff)

A small local web page — open it in any browser, fill the claim details, attach the
service-history file (PDF / CSV / Excel), and it shows the point-wise verdict + an
Excel report.

```powershell
$py = "C:\Users\debaj\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py "C:\Users\debaj\OneDrive\Desktop\Warranty Policy\EW_Checker\webapp\server.py"
```

Then open **http://127.0.0.1:8800** in the browser.

- Vehicle age is calculated as **claim date − delivery date** (calendar months).
- EW window can be typed from CRMDMS, or auto-calculated from delivery date + OEM years + EW years.
- PDF service history is auto-read best-effort; CSV/Excel is fully reliable.

## How to run a claim (command line)

```powershell
$py = "C:\Users\debaj\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
$base = "C:\Users\debaj\OneDrive\Desktop\Warranty Policy"

# 1) (one time) create the blank input template
& $py "$base\EW_Checker\engine\make_template.py"

# 2) fill in templates/claim_template.xlsx (Claim + ServiceHistory + Documents sheets),
#    then run:
& $py "$base\EW_Checker\engine\run_claim.py" --input "<path\to\claim.xlsx>"

# or: service-history CSV + a claim JSON sidecar
& $py "$base\EW_Checker\engine\run_claim.py" --input "service_history.csv" --claim "claim.json"

# or: attached service-history PDF (best-effort auto-parse)
& $py "$base\EW_Checker\engine\run_claim.py" --input "service_history.pdf" --claim "claim.json"
```

Outputs go to `EW_Checker/output/`:
- `<name>_result.json` — full machine-readable results
- `<name>_report.xlsx` — colour-coded point-wise report (Summary / Verdicts / ServiceHistory)

## Inputs

**Claim header** (`Claim` sheet, or `claim.json`): model key, fuel type, delivery date,
EW start/end + km cap, claim date + km, failed component, failure category/type, vendor
flags, claim amount, recommender, justification, optional deviation deltas.

**Service history** (`ServiceHistory` sheet / CSV): one row per service —
`service_date, odometer_km, workshop, authorized, oil_change, major_service,
items_replaced, operations_performed, deviation, deviation_justification`.

**Documents** (`Documents` sheet): A1..A11 with `present / absent / n_a` + a note.

## What is checked (point-wise)

| Section | Checks |
|---|---|
| **V** Vehicle identification | V1 VIN format + check digit · V2 VIN decodes consistently (WMI=Tata, model year vs delivery, model code) |
| **A** Mandatory documents | A1–A11 (DIR, GPS photos, video, service history, THD, estimate, vendor docs, scrap) |
| **B** Eligibility | B1 coverage window + part covered · B2 authorized services · B3 oil-change ≤1mo/1000km · B4 scheduled part/fluid/kit replacement · B5 deviations justified |
| **C** Deviation | C1 no-bearing → matrix · C2 related >3mo/3000km → SHQ · C3 1–3mo band → matrix · C4 ≤2 instances |
| **D** Audit | D1 complete/authentic docs · D2 mismatch/malpractice → debit · D3 dealer retains docs + scrap |
| **M** Approval matrix | amount band → initiator/approver + SHQ trigger |

See `rules/RULES.md` for the full measure + reasoning + reason-format of each point.

## Schedule database

`schedules/schedules.json` holds, per model: service interval, oil-change interval, free
services, and the `replacements` list (filters/fluids/coolant/brake fluid/transaxle oil/
timing kit/FEAD/spark plugs/etc.) with their `km`/`months`. To add a model, run
`extract_schedules.py` (it dumps each manual's schedule pages into `schedules/raw/`), read
the table, and add a `models.<key>` entry following the Nexon example.

> **Status note:** the engine and rules are tested; all 20 model schedules load and run
> end-to-end, and model labels (e.g. "Altroz", "Nexon EV") auto-resolve to schedule keys.
> Run `python engine/validate_all_models.py` to re-check all models. The Nexon (ICE) schedule
> is the reference example; the other 19 are encoded from `schedules/raw/` but have not been
> value-audited line-by-line against the source manuals, so for any borderline decision
> confirm the item against the applicable owner manual (`schedules.json` is a convenience
> index, not full authority).
