# Owner-Manual Specification and Schedule Lookup

Use for lubricant/fluid quantity and grade, DCA/DCT/AMT/manual/automatic transmission questions, engine oil, coolant, brake fluid, DEF, service interval, scheduled replacement, and model-specific maintenance.

## Required Identification

Resolve as much as available: model, fuel/engine, transmission, production/emission phase, model year or sale date, and manual revision. A registration/chassis or job-card record may supply these. Do not use a same-model manual from a different phase when the specification may differ.

## Lookup Method

1. Search `EW_Checker\schedules\raw\` with `rg` using the component, fluid, synonym, and capacity terms.
2. Match the result to the applicable PDF in `OWNERS MANUAL\`.
3. For a quantity, distinguish system capacity, dry fill, service refill, and top-up. Do not convert `as required` into a numeric capacity.
4. Cite the manual file and page/extract lines used.

The encoded `EW_Checker\schedules\schedules.json` is a convenience index, not full authority. Some models are incomplete; the manual controls.

## DCA/DCT Example

For the Altroz BS6 Phase 2 manual `altroz_bsVI_phase2_rev_06_544258409903_12-07-23.pdf`, the searchable extract records:

- Petrol DCT/DCA lubricant: **FUCHS/TITAN Transmission Oil FFL2**.
- Manual-table quantity: **5.5 L**. The extract does not establish whether this is total/dry capacity or workshop service-refill quantity; do not label it as service refill without a repair-manual or current technical source.
- The 12-Jul-2023 Phase 2 manual schedules **DCT oil and oil filter at 120,000 km/96 months**. The 03-May-2024 extract retains **DCT oil at 120,000 km/96 months** but omits “oil filter”; report this revision discrepancy and use the manual applicable to the vehicle.

Searchable evidence is in `_sched_altroz_bsVI_phase2_rev_06_544258409903_12-07-23.txt` around manual pages 225 and 230, with the corresponding PDF in `OWNERS MANUAL`.

Treat this as an Altroz Phase 2 example, not a universal DCA gearbox quantity. Confirm the exact Altroz revision/variant and clarify whether the user wants system capacity, drain-and-refill quantity, or top-up amount.

## Schedule versus Warranty

An owner-manual replacement interval does not mean Tata pays for the item under warranty. Report separately what the manual requires, whether it is routine maintenance, whether a distinct manufacturing failure could be eligible, and whether a missed service is causally relevant to a later claim.

## Fast Response Pattern

`For [model/variant/manual revision], [fluid/item] is [quantity/grade] and the manual schedules [interval]. This is model-specific; [dry-fill/refill or phase caveat].`

If model/phase is missing but one common interpretation is likely, give the likely answer as a labelled example and ask only for the fact needed to finalize it.
