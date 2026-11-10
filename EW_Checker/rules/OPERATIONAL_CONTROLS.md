# CRMDMS Operational Controls Outside the EW Eligibility Engine

The EW checker evaluates coverage, service history, evidence, deviation, and approval under SU978DZ and EW terms. It does **not** currently execute CRM/DMS transaction-state checks. Before submitting an EW claim, apply these external controls:

1. **Invoice gate (effective 2 Dec 2022):** create an active part, labour, or consolidated invoice. Only invoiced EW lines are selectable.
2. **Job-card reopen gate:** if claim lines exist, delete them while the claim is `Created` or `Under change`, cancel the invoice, then reopen the job card.
3. **Special-charge cap (effective 19 Nov 2025):** the claim's `Spl Lab Charges` must be less than or equal to the matching job-card `Extra Charge`. Enter and verify Extra Charge before job-card closure because it locks after closure.
4. **Code validation:** select fail, complaint, and job codes from the current CRMDMS master. A valid code does not itself prove coverage.
5. **CRM/DMS dates:** prefer displayed warranty start/end and actual-delivery dates over locally auto-calculated dates. Investigate mismatches through the applicable warranty-start/RMS process.

See the [WCM circular index](../../WCM/references/current-crmdms-circulars.md).
