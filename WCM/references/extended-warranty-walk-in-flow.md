# Extended-warranty walk-in and claim flow

Read this reference when standard warranty has expired or reached its kilometre limit, the vehicle may have active extended warranty, the customer asks whether a walk-in repair or oil-service visit is covered under EW, or an EW recommendation email/DIR is required.

## Authoritative project files

- EW terms and conditions from the authorized dealer library.
- EW rates and model/component coverage from the authorized dealer library.
- EW claim guideline from the authorized dealer library.
- EW claim module procedure from the authorized dealer library.
- Official `DIR and Claim Intimation form v1.xls` from the authorized dealer library.
- Official EW sample mail format from the authorized dealer library.

Prefer the latest applicable effective policy when project documents conflict; never infer authority from filesystem modification dates. Identify a conflict rather than silently combining incompatible old and new limits.

## Walk-in decision flow

1. Identify the vehicle by registration and chassis. Verify owner, model, production/emission phase, sale date, current job-card date, current odometer, and walk-in purpose.
2. Calculate the standard-warranty expiry from the verified sale date and the applicable model/phase warranty. For a verified three-year policy, compare the complaint date with the exact three-year anniversary; also enforce the standard-warranty kilometre limit.
3. If standard warranty is active, decide the component claim under standard warranty and stop the EW branch.
4. If standard warranty has expired by time or kilometre, obtain vehicle-specific EW proof: policy number, product/plan, start date, end date, and kilometre limit. EW ordinarily begins in continuity after standard warranty expires.
5. Confirm the vehicle is inside both the EW time and kilometre limits on the complaint/job-card date. Do not infer EW purchase from a general brochure, rate sheet, or policy document.
6. Review the complete service history. Compare every scheduled oil-change service with the applicable owner-manual schedule. The current EW terms allow at most one month or 1,000 km deviation unless a documented approval applies. Check the relevant job-card and invoice parts lines for engine oil and oil-filter replacement, including the contents of any service kit. A scheduled-service label alone does not establish which items were replaced. Record the last evidenced replacement for each applicable item with date and odometer. Show the elapsed time and distance against the applicable schedule, identify gaps in the available records, and assess whether the deviation is related to the diagnosed failure.
7. Classify the visit:
   - `Routine maintenance only`: oil, filters, fluids, lubricants, adjustments, and other scheduled-service items are normally excluded from EW. The correct verdict is that EW may be active, but the oil-change service itself is not covered.
   - `Maintenance plus reported/discovered failure`: assess the failed component separately. A covered manufacturing/material failure can be eligible even though it was found during an oil-change visit.
   - `Breakdown/defect`: verify diagnosis, root cause, part number, part description, side/location, quantity, job code, labour hours, and whether repair has already started.
8. Check the exact component against the applicable EW covered-parts list, exclusions, and special kilometre caps. Do not treat a symptom as a confirmed failed part. Examples of limited coverage in project material include some clutch, brake, and suspension items capped at 50,000 km; always verify the current model-specific document.
9. Exclude accident or external damage, normal wear/deterioration, water ingress, contamination, corrosion, misuse, non-approved modification/repair, continued operation after a fault, odometer tampering, and other listed causes when supported by evidence.
10. State one preliminary verdict:
    - `Standard warranty active; assess under standard warranty.`
    - `Standard warranty expired; EW is active and the diagnosed failure is covered, subject to claim approval.`
    - `EW is active, but the oil-change/routine-maintenance cost is not covered.`
    - `EW is active, but this component/cause is excluded or beyond its special kilometre limit.`
    - `EW cannot yet be confirmed`, followed only by the missing vehicle-specific proof or diagnosis.
    - `Neither standard warranty nor EW covers the repair`; consider goodwill separately.

## EW claim value and approval

Calculate the total claim value inclusive of parts, labour, external services, and applicable taxes before selecting the approval level. Use the current project guideline:

- Current/verified: SU978DZ dated 12 October 2026, effective immediately, applies to ICE and EV EW claims.
- Up to Rs. 5,000: WCM initiates/recommends; Service Manager/General Manager approves.
- Above Rs. 5,000: Service Manager/General Manager initiates/recommends; CCM/ACCM approves.
- SHQ approval is mandatory under page 1 for oil-change deviation exceeding 3 months or 3,000 km, a missed relevant scheduled service part, or a completely missed major service.
- Annexure C allows intermediate service deviations through the matrix and describes causally related missed/delayed replacements using the wording "beyond 3 months or 3,000 km, whichever is higher". Preserve this wording conflict with page 1 and obtain clarification for borderline cases; do not silently relax the SHQ requirement. Maximum service-interval deviations: two instances during EW validity.
- The earlier Rs. 15,000/RSPMM, Rs. 25,000/RCCM, and Rs. 40,000/SHQ value ladder is superseded for this EW scope.

If a service deviation requires exceptional approval, obtain the applicable approval before claim submission and attach it. If a newer circular changes titles, thresholds, or authority, use the newer circular and report the change.

## Official DIR and Claim Intimation form

Use the separate official Excel form; do not replace it with the goodwill format. Preserve its layout and populate verified data only.

The `DIR` tab includes:

- EW policy number; servicing dealer code/name/location
- Chassis, engine, registration, model, sale date, current mileage
- Preparer/contact, DIR date, job-card number, complaint date
- THD and CLT references and prior EW claim count
- Customer complaint in the customer's own words
- Workshop observation/verification conditions
- Investigation, tests, diagnostic findings, screenshots, and root-cause evidence
- Diagnosis summary and corrective action
- Part number, description, defect, rate, quantity, job code, labour hours, GST, and total

Complete the `ServiceRecord` and accident-history sections from evidence. The workbook also contains dedicated areas for get-in records, THD, DTC/freeze-frame data, ECU versions, logs, and photographic evidence. Required photographs should show the vehicle, odometer, chassis number, failed component, and other complaint-specific evidence with location/date/time where requested. For AC complaints, follow the form's VECU/FATC log requirements; for ECU or EV complaints, provide the complaint-specific diagnostic records requested by the form.

Never invent DIR, THD, CLT, job-card, current-odometer, diagnostic, part-side, or root-cause details. Mark genuinely missing fields for workshop completion.

## Attachments and CRMDMS

- Attach approval mail and vendor invoices as PDF; an email may be attached directly as `.msg` when appropriate.
- Keep the DIR in Excel format.
- Name the approval attachment `Approval mail for EW`.
- For third-party work, attach the vendor invoice. Claim the taxable amount before GST as directed by the EW guideline and reconcile it with the estimate.
- SU978DZ requires scrapping replaced parts and uploading GPS-enabled scrap images for all EW claims. The earlier Rs. 15,000-only scrap trigger is superseded. Retain the supporting scrap report for audit.
- Enter the accepted claim through the EW route in CRM DMS. Where those fields remain current, use billing type `EXTDWARRANTY` and the prescribed Premium rate type. Do not submit it as a standard-warranty or goodwill claim.

## First EW intimation

For the initial dealer intimation, use the authorized EW intimation format and keep the email brief. Summarise the complaint, failure date and odometer, Workshop findings, any evidenced root cause, affected part, maintenance deviation, accident history where relevant, and estimated claim value. Include a short service-history table and a repair estimate summary. Mark any finding or decision still pending.

Attach the completed EW intimation form, the separate Excel DIR, and the supporting service history. Before sending, check every worksheet in each workbook for leftover sample or previous-vehicle entries. Reconcile the vehicle identifiers, sale date, complaint and job-card dates, failure and current odometers, part details, tax rate, and claim total across the email and attachments. Use the full recommendation below when requested for technical review or approval.

## EW recommendation email

Use this exact subject structure from the uploaded sample:

`EW Claim recommendation | Dealer Code | Vehicle Regn No | Chassis No | Model | Claim Value`

The body must include:

- Dealer name and code
- Vehicle model, registration, chassis, sale date, and current odometer
- Job-card number and status
- DIR and THD references
- Customer concern
- Technical findings and diagnosis
- Evidence-supported root cause
- Parts requested under EW, including exact part number, description, side/location, quantity, rate, labour, taxes, and total claim value as applicable
- Dealer recommendation and requested approver action

Ensure the mail, DIR, estimate, part description, failed side/location, odometer, and claim value agree. Draft the email without sending or saving it unless the user explicitly requests that external action.
