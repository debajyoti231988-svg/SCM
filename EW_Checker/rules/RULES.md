# EW Claim — Point-wise Check Rules, Measures & Reasoning

**Basis:** SU978DZ (Revised EW Claim Approval Matrix & Guidelines, 12 Oct 2026) + Extended
Warranty T&C + TPEM EW Coverage + per-model Owner Manual service schedules.

**Verdict vocabulary (used on every check so there is always a recorded reason):**

| Verdict | Meaning |
|---|---|
| **PASS** | Requirement satisfied — reason recorded. |
| **FAIL** | Requirement violated — claim must be corrected / not recommendable. |
| **REVIEW** | Deviation/condition present — needs approval-authority decision (matrix / SHQ). |
| **MISSING** | Required input/document absent — cannot be verified. |
| **N_A** | Not applicable to this claim — reason recorded. |

> Every check below must produce a verdict **and** a one-line reason. Nothing is marked
> without a reason. This is the audit trail that justifies "checked → covered/not covered".

---

## A. Mandatory Documents for EW Pre-Approval

These are **document-completeness** checks (present / missing / not-applicable).

| Id | Policy point | Measure (what we check) | Reason format |
|---|---|---|---|
| A1 | Detailed DIR — Nature of Defect + Cause of Failure | DIR attached AND both fields filled | `DIR: nature={…}, cause={…}` |
| A2 | GPS photo front & rear ~5 m incl. reg plate | both photos, reg plate visible, GPS-tagged | `front/rear/plate/GPS = {…}` |
| A3 | GPS photo chassis imprint + odometer | both photos, odometer reading recorded | `chassis={…}, odo={…} km` |
| A4 | Failed part photo — affected area + batch code | photo, area highlighted, batch code | `part={…}, area={…}, batch={…}` |
| A5 | Video evidence (noise/leakage etc.) | required only if failure type = noise/leak/motion | `type={…}, video={…}` |
| A6 | Complete service history, deviations highlighted | full history attached + deviations marked | `history={…}, devs highlighted={…}` |
| A7 | THD report (technical/complex failures) | required only if failure is technical/complex | `category={…}, THD={…}` |
| A8 | Detailed estimate (Part No/Desc + Job Code/Desc) | part-level and job-level detail present | `estimate={…}, parts={…}, jobs={…}` |
| A9 | Vendor inspection report + quotation (where applicable) | required only if external vendor involved | `vendor={…}, report={…}, quote={…}` |
| A10 | Vendor GST invoice (in case of vendor repair) | required only if vendor performed repair | `vendor repair={…}, GST={…}` |
| A11 | Scrap of replaced parts + GPS images uploaded | scrap done + GPS scrapped-part images | `scrap={…}, images={…}` |

**Reasoning:** Annexure A is a hard gate for *pre-approval submission*. A `MISSING` on any
"always-applicable" item (A1–A4, A6, A8, A11) blocks the claim. `N_A` items (A5, A7, A9, A10)
must still carry the reason why they are not applicable.

---

## B. EW Claim Eligibility & Pre-Approval Conditions

| Id | Policy point | Measure | Threshold / logic | Reason format |
|---|---|---|---|---|
| B1 | Within EW coverage (age & km) + failure covered | claim date ∈ [EW start, EW end]; km ≤ EW cap; part ∈ Parts-Covered | out-of-window / km-cap-exceeded / part-excluded ⇒ **FAIL**; km sub-cap (e.g. 50k/100k) ⇒ **REVIEW** | `EW {start}..{end}; date={…}; {km}/{cap}; '{part}' ⇒ {…}` |
| B2 | All scheduled services at Authorized Workshop | every due service has a record + authorized workshop | missing service or non-authorized workshop ⇒ **FAIL**; present-but-deviated ⇒ **REVIEW** | `due={…}; done={…}; missing={…}; non-auth={…}` |
| B3 | Oil-change deviation ≤ 1 mo / 1,000 km | Δdays = \|actual − due\|; Δkm = \|actual − due km\| | Δdays > 30 **or** Δkm > 1000 ⇒ violation | `due {…}; actual {…}; Δd={…}, Δkm={…}; n={…}` |
| B4 | Scheduled replacement of filters/fluids/coolants/oils/timing kits/FEAD/others | every due consumable/kit has a performed record | missed ⇒ **FAIL/REVIEW** (→ C) | `due={…}; done={…}; missed={…}` |
| B5 | Deviations recorded & justified by Recommender | every detected deviation has a justification note | unjustified deviation ⇒ **FAIL** | `devs={…}; justified={…}; unjustified={…}` |

**Reasoning:** B1 establishes *coverage*, B2/B3/B4 establish *maintenance compliance*, B5
establishes *transparency*. B3 is the strictest numeric rule (1 month **or** 1,000 km — i.e. the
*whichever-is-higher/tighter* reading of "should not exceed"). Any B3/B4 deviation feeds C.

---

## C. Deviation Approval Guidelines

| Id | Policy point | Measure | Threshold / logic | Reason format |
|---|---|---|---|---|
| C1 | Deviation with no bearing on failure | classify deviation as related/unrelated to failed part | unrelated ⇒ case-to-case per **EW Approval Matrix** | `item={…}; bearing={…}; route={…}` |
| C2 | Related missed/delayed replacement > 3 mo / 3,000 km (whichever higher) | Δdays/Δkm of the *related* item | > max(90d, 3000km) ⇒ **mandatory SHQ approval** | `item={…}; Δd={…}, Δkm={…} ⇒ SHQ={…}` |
| C3 | Deviation between 1mo/1,000km and 3mo/3,000km | band test | 30–90 days or 1000–3000 km ⇒ per **approval authority & matrix** | `band items={…}` |
| C4 | Max 2 deviation instances in EW validity | count distinct deviation instances | > 2 ⇒ **FAIL** | `instances={…} (limit 2)` |

**Reasoning:** C is the *escalation logic*. C2/C3 decide **who** approves; C4 caps **how many**
deviations are tolerated. "Whichever is higher" for the 3-month/3,000 km test means we compare
against the *more lenient* of the two limits (a deviation is "beyond" only when it exceeds both).

---

## D. Claim Audit & Compliance

| Id | Policy point | Measure | Reason format |
|---|---|---|---|
| D1 | Complete, accurate, authentic documentation | aggregate A-completeness + no authenticity flags | `complete={…}; missing={…}; flags={…}` |
| D2 | Mismatch/missing/discrepancy/misrep/malpractice ⇒ debit | any mismatch or malpractice flag | `discrep={…}; malpractice={…}; debit={…}` |
| D3 | Dealer retains all docs incl. scrap report | full retained set + scrap report | `retained={…}; scrap={…}` |

---

## V. Vehicle Identification (VIN decode)

| Id | Policy point | Measure | Threshold / logic | Reason format |
|---|---|---|---|---|
| V1 | VIN present & valid | 17 chars, valid charset (no I/O/Q), check digit (pos 9) | invalid ⇒ **FAIL**; pos-9 = 0/X ⇒ **REVIEW** | `VIN=…, MY=…, check=…` |
| V2 | VIN decodes consistently with claim | WMI = MAT (Tata); \|VIN model year − delivery year\| ≤ 1; model code (pos 4) matches claimed model if mapped | mismatch ⇒ **FAIL**; model map unconfigured ⇒ **REVIEW** | `WMI=…, MY=… vs delivery …, code=…` |

**Reasoning:** V1/V2 establish *vehicle identity/authenticity* — they support A3 (chassis-photo
check) and feed D2 (mismatch/misrepresentation ⇒ debit). Decoded per ISO 3779: positions
**1–3 = WMI** (manufacturer, `MAT` = Tata passenger), **4–8 = VDS** (model/body/engine),
**9 = check digit**, **10 = model year**, **11 = plant**, **12–17 = serial**. A V1/V2 **FAIL**
blocks the claim (**NOT COVERED**) as an identity defect.

---

## Approval Matrix (SU978DZ)

| Claim amount (INR) | Initiator / Recommender | Approver |
|---|---|---|
| Up to 5,000 | Warranty Claim Manager | Service Manager / General Manager |
| Above 5,000 | Service Manager / General Manager | CCM / ACCM |

**SHQ approval is mandatory** when any of these occur (SU978DZ Note 1):
1. Oil-change deviation exceeds 3 months / 3,000 km.
2. Any relevant scheduled service part was missed (per owner's manual).
3. Any major service was missed completely (per schedule).

---

## Overall claim verdict (composition)

| Condition | Overall result |
|---|---|
| Any B (eligibility) **FAIL** | **NOT COVERED** (blocking) |
| Any mandatory Annexure A item **MISSING** | **HOLD — incomplete documentation** |
| Any C2 / SHQ trigger | **SHQ APPROVAL REQUIRED** |
| Any C1/C3 **REVIEW** | **REFER to Approval Matrix** |
| All PASS (with N_A justified) | **COVERED — recommend approval** |

---

## Inputs required per claim (what the checker consumes)

**Claim header**
`dealer_code, dealer_name, reg_no, model, fuel_type, delivery_date, ew_start_date,
ew_end_date, ew_km_cap, claim_date, claim_odometer_km, failed_component,
failure_category, failure_type, vendor_involved, vendor_repair, claim_amount,
recommender_justification`

**Service history (one row per service)**
`service_date, odometer_km, workshop, authorized(1/0), oil_change(1/0), major_service(1/0),
operations_performed (text), items_replaced (text), deviation_justification (text)`

**Document checklist (one row per Annexure A item)**
`doc_id (A1..A11), status (present/absent/n_a), note`

**Schedule (per model — from owner manual)**
`oil_change {km, months}`, `replacements [{item, km, months}]`, `major_service intervals`.
