# Calibrated CRMDMS Circulars and Release Notes

Use this index for documents in `Important Documents- uploaded in CRMDMS`. Apply a rule only to the claim type and vehicle population stated in its source. A later vehicle-specific circular can supersede an item below.

## Current and Verified Controls

### Special charges — CRM/DMS release 25.11.01

- Effective on the production server from the night of **19 November 2025**.
- For normal warranty, EW, AMC, goodwill, updation, parts-warranty, and insurance claim screens, `Spl Lab Charges` cannot exceed the matching job-card `Extra Charge` for the billing/claim category.
- The hard stop reads: `Spl Lab Charges cannot exceed the Extra Charge amount entered in the Job Card`.
- The job-card `Extra Charge` field becomes non-editable after job-card closure.
- Operational consequence: enter and verify the supported extra charge before closure; claim an equal or lower amount.

### Updation campaigns — feature releases 20/22 November 2025

- CRM/DMS release: **20 November 2025**. SB+ release: **22 November 2025**.
- An SR of type `Campaign` requires an active launched campaign for the chassis. Otherwise change the SR type.
- When a campaign is active, use `Fetch Campaign` before manually adding jobs or parts. The system brings the linked mandatory/optional lines into the job card.
- To mark a campaign `Done`, mandatory jobs must be done/completed and mandatory parts shipped. Optional lines may be cancelled.
- If not completed, cancel the fetched lines as applicable, select `Not Completed`, and record the mandatory reason.
- Once marked `Done`, campaign job/part statuses cannot be reversed. If changing `Not Completed` to `Done` on the same job card, move through `In Progress` first.
- An SR kept as `Campaign` needs at least one campaign status `Done` before closure; otherwise select an appropriate non-campaign SR type.

### ePDI Edition 2 — May 2025

- Applies to PV and EV inspections using the ePDI service application and VCI.
- Run identification/diagnostic scans, routine tests, manual visual checks, drive test, and document checks.
- Complete all manual sections as `OK`, `NOT OK`, or `N/A`. Follow photo prompts for defects; at least one picture is required to submit a form containing a `NOT OK` finding. Add the inspector signature.
- The submitted report retains DID/ECU/routine results, manual inspection results, and defect images.

### Invoice and job-card control — CRM/DMS release 22.12.01

- Effective on the production server from the night of **2 December 2022**.
- At least one active part, labour, or consolidated invoice is required to generate a normal/EW warranty claim.
- Only invoiced warranty/EW job and part lines are selectable in the claim.
- A warranty claim containing lines blocks invoice cancellation and job-card reopening.
- To reopen: while the claim is `Created` or `Under change`, delete all claim lines, cancel the invoice, then reopen the job card.

### New-vehicle warranty activation — 19 September 2022

- Warranty starts from the CRM/DMS `Delivered to Customer` actual-delivery date when DTC is updated within 30 days of sales invoice.
- Update DTC on the physical delivery day and retain the signed system-generated delivery acknowledgement/gate pass.
- If DTC is not updated within 30 days, the system uses sales-invoice date. For a customer dispute where delivery was later, the dealer bears the stated corrective coverage unless documented customer-caused delay applies.
- Vehicles retailed more than two years after TML invoice do not receive OEM warranty or free services under this circular. The dealer must disclose this, perform required storage servicing/refurbishment at its cost, and bear customer-gap liability caused by non-compliance.
- Re-billed vehicles use the new sales-invoice/DTC logic after approved cancellation. Only CRM/DMS-generated customer invoices are permitted.

### Paid spare-parts warranty — SB180DZ, 31 March 2015

- Applies to eligible Tata Original Parts purchased and fitted at authorized dealers/service centres from **1 April 2015**.
- Limit: **6 months or 10,000 km from fitment, whichever earlier**.
- The owner needs the authorized purchase/fitment invoice and must use the authorized network.
- Apply the bulletin's detailed exclusions. Routine consumables, wear/ageing/cosmetic deterioration, many electrical/rubber/plastic/trim/glass/paint categories, external or unauthorized causes, and over-the-counter parts fitted outside the network are not covered.
- A vehicle-warranty replacement does not start a new paid-parts warranty; it remains subject to the original vehicle-warranty balance.

### Loaner cars — SB229DZ, 12 July 2022

- Supersedes SB209DZ and earlier loaner-car circulars for the covered ICE process.
- Warranty route: OE-warranty vehicles with downtime over two days due to aggregate failure or very typical plant-support cases, with system pre-approval.
- Goodwill route: parts-unavailability cases over three days with funds in place, or RO/SHQ escalations with prior authorization.
- Fixed daily reimbursement in this bulletin: Rs 1,200 for Tigor/Altroz/Punch and Rs 1,500 for Nexon/Harrier/Safari 2.0. Rental-car fallback is capped at Rs 1,200/day against actual receipt.
- CCM/RCCM authorization and the specified usage form, RC, insurance, register/audit records, and supporting claim documents are mandatory. Usage must fall within the complaint-to-repair period.

## Current Process Evidence with No Automatic Entitlement

### Paint special charge 980016 and post-warranty RMS

- Within OE warranty, use normal warranty claim flow: claim panel/sealant part numbers as parts, standard R/R labour codes, and eligible paint amount under special charge `980016`. Use pro-rata value for minor locations.
- First submission must include estimate, defect PPT, complete service history, and geo-tagged photographs showing panel and defect location. Paid/accident-repaired, replaced, or repainted panels are not covered by this route.
- Post-warranty paint cases go through RMS. Send the CCM recommendation request, then attach the approval email, full estimate, complete service history, and photos/PPT-in-Excel. Track the RMS resolution and quote the RMS number in claim action taken.
- RMS approval is one-time for the approved estimate. A changed repair estimate requires fresh photos, estimate, CCM approval, and a new RMS referring to the earlier request.
- This is an approval workflow, not a blanket post-warranty paint benefit. Coverage percentage/value must come from the specific RMS approval or a later applicable circular; do not reuse historical training percentages as current entitlement.
- Dealer packet preference confirmed by the user on 9 November 2026: use the standard Excel DIR format and the local paint-estimate workbook for a body rust/paint case. When reusing a same-VIN prior estimate, clear old panel, part, rate and claim rows; verify any previous estimate line against the actual job card, invoice and completed repair before assessing the current panel. A listed estimate line alone proves neither prior repair nor current eligibility. Record physical cause and exact panel before finalising repair scope or a pro-rata amount. The paint-estimate workbook is an operational form, not independent approval.
- Reuse verified vehicle fields and a current rate only when the operation and source match. Verify current job-card mileage and any pro-rata requirement independently.

- For a new paint estimate, establish the exact repair scope before pricing. If a previous workbook was supplied for format and vehicle details, carry forward the layout and verified vehicle fields. Source each current paint operation and rate from the applicable circular for the model, category and finish. When the circular has no complete-assembly line, itemise the applicable operations, flag the proposed mapping for Bodyshop confirmation, and keep unverified standard R/R labour separate from the subtotal.

### Other special-charge evidence

- `980001/980002/980003/980004/980007/980009/980011` are for supported severe loss/refill conditions, not routine service, observation-only top-up, or automatic refill after aggregate replacement. Record the defect and corrective action; top-up without a leak is not acceptable.
- `980019` handling charges require the relevant vendor/inspection evidence and invoice. Claim base amount without GST; bills must fall within complaint-to-repair dates and identify the job card or registration.
- `980025` loaner-car charges require the applicable loaner policy, approvals, forms, and period control.
- `980035` urgent-parts charges apply only when the specified plant team urgently calls the part; attach the communication and transport invoice and dispatch before claim submission.

## Operational Evidence Pending Verification

### PDI/ePDI data issue support for PDI–FSB claim rejection

Status: `user-provided/pending verification`. Received in chat on **2 November 2026**; the originating email/circular number and issue date were not supplied.

- The Warranty team has no access to the ePDI system and cannot directly support ePDI requests. Its limited alternative route concerns PDI linkage with Warranty–FSB claim submission.
- Report old-PDI-not-done cases and new ePDI-data issues causing Warranty–PDI claim rejection within **2 days of repair completion for that VIN**.
- This route is not a deviation approval for an out-of-time claim. If required data is shared after **10 days from repair completion** and the claim is rejected for submission lapse, responsibility remains with the Warranty Manager.
- Do not keep the job card open for an ePDI/PDI-data issue.
- First check `CRM/DMS > Vehicles > PDI Check Sheet`. If ePDI data appears there, do not use the blank-data fallback. If blank, enter and save the basic aggregate details available in CRM/DMS: LV battery number/make, tyre make/number, and PDI km.
- In this fallback, CRM/DMS does not allow PDI-done date, PDI-submitted tick, or PDI-template selection. After saving the available details, return the prescribed unchanged format to the Warranty team with chassis, model, service/selling dealer codes, PDI km, date of PDI, and PDI submission date.
- Model coding: `SSCAR` for Tiago/Tigor; `MMUV` for Harrier/Safari 2.0; `CCAR` for other cars; `EEV` for all EVs.
- Service dealer code must equal selling dealer code. PDI km must be below 100 (not three digits). Date of PDI must be after the TML invoice date and before dealer invoice/sale date. PDI submission date must be the current date.
- Do not alter the prescribed submission format. Current IT checks do not permit frequent manual-source data updates.

## Verified Content, Current Effective Status Unconfirmed

### Aggregate replacement thresholds — SB190DZ

The original *SB190DZ Revised Guidelines for Aggregate replacements under Warranty*, revised Clause 7.2, was circulated in the April 2024 internal training and forwarded again on 25 July 2025. The scan has a blank issue date. Confirm current applicability against the latest Tata guidance for the vehicle and aggregate.

- For a gearbox or transaxle other than C549 with a major defect requiring stripping, the matrix calls for assembly replacement below 10,000 km and affected-parts replacement above 10,000 km. C549 has its own parts-level row. The AMT row lists unit or lower-level parts replacement for a major defect and leaves the kilometre column blank.
- For an engine other than Quadra/Safire, the matrix lists bare-engine replacement below 10,000 km for a qualifying major defect requiring stripping. For qualifying block, piston, liner, or crankshaft damage, it lists a short block or reconditioned engine below 20,000 km based on extent of damage and a reconditioned engine above 20,000 km.
- Clause 7.2 requires prior intimation through CRM/DMS Authorization for listed aggregate replacements and prior Tata consent for cases outside the matrix. Confirm vehicle-specific repair scope and authorization before applying this guidance to a DCA or DMF replacement.

## Historical References

- The stockyard/PDI circular dated 30 December 2011 remains useful for storage controls and claim-route separation, but ePDI Edition 2 controls the current local electronic inspection workflow.
- The proprietary-parts policy image is Edition May 2011 and applies to legacy Cars/MUV/Nano categories. Do not use its supplier limits for a current vehicle without a later model/supplier policy.
- The test-drive policy dated 19 August 2020 is historical unless a current sales/network circular confirms it. Its warranty starts from TML invoice for test-drive vehicles and only residual OEM warranty transfers on disposal.

## Code Masters and Supporting Formats

- `FAILCODE- JOB CODE - CC LIST PV CRMDMS.xlsb` is a lookup master, not a coverage policy. It contains 986 fail-code rows and 9,693 complaint/job-code combination rows. Confirm active status and product line when selecting codes; do not infer warranty eligibility from a code's presence.
- `MR format.pdf`, digital-signature instructions, VCM-ID instructions, and PPT-in-Excel instructions are supporting operating aids. They do not create coverage.
- `Important Dates checking in CRMDMS.pdf` confirms where actual-delivery and warranty start/end dates are displayed. Read those system dates as evidence; do not auto-calculate over an available CRM/DMS date.
