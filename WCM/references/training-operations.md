# 2022 Warranty Operations Training Knowledge

This reference captures operational knowledge extracted from all 201 images in `Training\DAY 1 & 2` and `Training\DAY 3`. Presenter/participant information is irrelevant. The material is a January 2022 training source: preserve its process logic, but validate numeric limits, roles, screens, addresses, codes, and SLAs against current documents.

For current EW documentation, evidence, deviation, approval, DIR, attachment, scrap, and CRM/DMS rules, the 12-Oct-2026 `SU978DZ- Revised Claim Approval Matrix & Guidelines.pdf` and the current EW reference take precedence over this training summary.

For CRM/DMS behavior introduced after the training, paint/RMS handling, special-charge validation, campaign processing, ePDI, warranty activation, paid-parts warranty, and loaner-car rules, use [current-crmdms-circulars.md](current-crmdms-circulars.md). Those dated documents override conflicting 2022 screen/process instructions.

## End-to-End Model

`Vehicle/job card -> identity and policy -> complaint/diagnosis -> authorization -> repair -> claim creation/submission -> deferment/rejection handling -> GST/settlement -> failed-part dispatch or scrap -> audit and reconciliation`

## Job and Claim Creation

- Start with chassis/VIN and an open job card.
- Check invoice/sale/delivery/resale dates, TD/demo status, PDI, odometer, service history, accident/repair history, and applicable campaign.
- Service Advisor records VOC and creates the request/job card; technician verifies; Claims/Service Manager checks policy, history, diagnosis, and physical condition.
- Generate pre-authorization from the open job card when required. Vehicle data should auto-populate.
- Keep separate fields for customer complaint, investigation/root cause, and action taken. Generic wording is inadequate.
- Validate complaint code, fail code, causal/main part, job/labour code, special-charge code, quantities, rates, and approvals.
- Independent failures need separate fail codes; consequential damage follows the initiating failed part.
- Attach claim-specific evidence such as DIR, THD, estimate, diagnostic logs, emails, invoices, photographs/video, paint estimate, or vendor report.
- CRM/DMS release 22.12.01, effective 2 December 2022, makes an active invoice mandatory before generating normal/EW claims. Claim pick lists show invoiced warranty/EW lines. Existing claim lines block invoice cancellation and job-card reopening until the lines are deleted while the claim is `Created` or `Under change`.
- CRM/DMS release 25.11.01, effective 19 November 2025, validates `Spl Lab Charges <= Extra Charge` for normal warranty, EW, AMC, goodwill, updation, parts-warranty, and insurance claims. The job-card Extra Charge becomes non-editable after closure.

## Claim Routes

Maintain distinct routes for normal warranty, EW, paid spare-part warranty, Zero-KM/ZRKM, PDI/free service, campaign/updation, goodwill, AMC, insurance, and supplier/proprietary warranty.

Zero-KM training logic covered functionally defective parts received against eligible Tata spare-parts invoices; damage, breakage, and wrong-part receipt were shown as ineligible. Verify the current form, invoice rules, approval, and credit process.

## PDI and Free Service

- On vehicle receipt, inspect unloading/transit damage, verify documents, record issues, open the PDI job card, perform physical PDI, record serial numbers/observations, complete PDI data entry, and close the job card.
- Historical training showed nightly CRM/DMS-to-SAP transfer and next-day claim submission. Verify current integration timing.
- Free-service eligibility is controlled by sale date and odometer, whichever earlier. Service completion and free entitlement are different facts.
- Historical common windows were 1,000–2,000 km/2 months, 7,000–8,000 km/6 months, and 14,500–15,500 km/12 months, with training-era tolerances. Use the applicable current model policy.
- Monitor rejections for date/km limits, missing PDI transfer, PDI after sale date, late submission, wrong service type, new model setup, or missing sale date.
- ePDI Edition 2 (May 2025) is the current local operating guide for PV and EV inspections. It combines DID/ECU/routine scans with manual vehicle, exterior, underhood, interior, underbody, drive-test, and document checks. Complete every field; a `NOT OK` component requires supporting defect evidence as prompted, with at least one defect image before final submission and the inspector's on-screen signature.

## Failed-Part Chain of Custody

- Receive the complete replaced part after repair, in proper condition and packaging.
- Attach a completed warranty tag; part condition and stated claim failure must agree. Mark PCR/claim number as prescribed.
- Segregate by vehicle category and claim status; maintain the warranty register and model-wise DIR/JIR/proprietary-part folders.
- Packing-slip disposition may require dealer scrap, return to manufacturing plant, or recon return. Decode destination only from current packing-slip rules.
- Record package count, transporter, docket/consignment, challan, dispatch date, and receipt/status. Use correct labels and required documents.
- Monitor pending, acknowledgement, completed, mismatch, and shortfall states. Historical deadlines such as 30, 7, or 90 days are configuration candidates, not current defaults.

## Rejection and Debit Prevention

Training rejection categories: D1 checked and found OK; D2 tampered or incomplete; D3 spurious/non-genuine or incorrect; D4 wrong physical part versus claimed part.

Prevent rejection by preserving the complete assembly, avoiding cuts/dismantling or removed fuses/relays, using correct tags and part numbers, documenting the actual defect, packaging correctly, and reconciling every line item and box.

## Field Scrapping

- Generate/identify the scrap packing slip, segregate parts, mark ready for visit, and obtain physical verification.
- Photograph parts before and after mutilation with a legible packing-slip number.
- Record quantities and joint sign-off by current required roles.
- Update the system and retain a folder per packing slip with photos and signed records.
- Use safe category-appropriate destruction methods; human safety and environmental rules control.

## Settlement and Reconciliation

- Track status from created through submitted, deferred/rejected, accepted, settled, and credited/debited.
- Validate parts, labour, special charges, tax treatment, invoices, approvals, and formulas before submission.
- Reconcile job card -> claim/PCR -> GST/IRN invoice -> SAP settlement document -> spares ledger -> warranty register.
- Maintain an exception queue for deferments, unmatched credits/debits, duplicate claims, rejected invoices, missing documents, and overdue actions.
- Do not hard-code historical payer prefixes, report names, legacy URLs, credentials, or UI coordinates.

## Automation Controls

- Effective-dated policy registry and stale-rule warnings.
- Role-based maker/checker approvals.
- Mandatory evidence checklist by claim/component type.
- Configurable SLA timers with escalation.
- Narrative-quality and code-consistency validation.
- Failed-part barcode/QR inventory and chain of custody.
- Settlement reconciliation and zero-pendency dashboard.
- Immutable audit trail for source, input, decision, override, approver, attachments, and status history.
- Human review for diagnosis, physical-condition judgments, high-value/aggregate cases, historical conflicts, and unsupported exceptions.
