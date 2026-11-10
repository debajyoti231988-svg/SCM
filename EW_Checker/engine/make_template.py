"""Generate the blank claim input template (templates/claim_template.xlsx)."""
import os
import openpyxl
from openpyxl.styles import Font, PatternFill

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "templates", "claim_template.xlsx")
OUT = os.path.abspath(OUT)
os.makedirs(os.path.dirname(OUT), exist_ok=True)

CLAIM_ROWS = [
    ("dealer_code", "", "Workshop dealer code"),
    ("dealer_name", "", ""),
    ("reg_no", "", "Vehicle registration number"),
    ("vin", "", "17-character VIN (WMI=1-3, model year=10)"),
    ("model", "nexon_ice_2022", "Key into schedules/schedules.json (e.g. nexon_ice_2022)"),
    ("fuel_type", "diesel", "petrol / diesel / cng / ev"),
    ("delivery_date", "2023-01-15", "Date of sale / delivery"),
    ("ew_start_date", "2026-01-15", "EW coverage start"),
    ("ew_end_date", "2027-01-15", "EW coverage end"),
    ("ew_km_cap", "125000", "EW km cap (e.g. 125000 / 160000)"),
    ("claim_date", "2026-06-01", "Date of claim"),
    ("claim_odometer_km", "48000", "Odometer at claim"),
    ("failed_component", "Turbocharger", "Failed part name"),
    ("failure_category", "technical", "technical / complex / simple"),
    ("failure_type", "noise", "noise / leakage / mechanical / electrical / other"),
    ("vendor_involved", "no", "yes/no — external vendor involved"),
    ("vendor_repair", "no", "yes/no — vendor performed repair"),
    ("claim_amount", "18000", "Claim amount in INR"),
    ("recommender", "Warranty Claim Manager", ""),
    ("recommender_justification", "", "Justification text (for deviations)"),
    ("deviation_item", "", "Optional: item that deviated (for C1/C2/C3)"),
    ("deviation_delta_days", "", "Optional: deviation days"),
    ("deviation_delta_km", "", "Optional: deviation km"),
    ("deviation_related", "", "yes/no — deviation related to failed part"),
    ("shq_required", "", "yes/no — force SHQ flag"),
    ("major_service_missed", "", "yes/no"),
    ("scheduled_part_missed", "", "yes/no"),
]

DOC_ROWS = [
    ("A1", "present", "DIR — nature of defect & cause of failure"),
    ("A2", "present", "GPS photos front/rear ~5m + reg plate"),
    ("A3", "present", "GPS photos chassis + odometer"),
    ("A4", "present", "GPS photo failed part + batch code"),
    ("A5", "present", "Video evidence (noise/leakage)"),
    ("A6", "present", "Complete service history, deviations highlighted"),
    ("A7", "present", "THD report (technical/complex)"),
    ("A8", "present", "Estimate with part nos + job codes"),
    ("A9", "n_a", "Vendor inspection report + quotation"),
    ("A10", "n_a", "Vendor GST invoice"),
    ("A11", "present", "Scrap + GPS images of scrapped parts"),
]

HIST_HEADERS = ["service_date", "odometer_km", "workshop", "authorized", "oil_change",
                "major_service", "items_replaced", "operations_performed", "deviation",
                "deviation_justification"]

wb = openpyxl.Workbook()
bold = Font(bold=True)
hdr_fill = PatternFill("solid", fgColor="DDEBF7")

ws = wb.active
ws.title = "Claim"
ws.append(["field", "value", "help"])
for c in ws[1]:
    c.font = bold; c.fill = hdr_fill
for row in CLAIM_ROWS:
    ws.append(list(row))
ws.column_dimensions["A"].width = 30
ws.column_dimensions["B"].width = 28
ws.column_dimensions["C"].width = 60

ws2 = wb.create_sheet("ServiceHistory")
ws2.append(HIST_HEADERS)
for c in ws2[1]:
    c.font = bold; c.fill = hdr_fill
for i, w in enumerate([13, 12, 16, 10, 10, 13, 30, 30, 9, 30], 1):
    ws2.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

ws3 = wb.create_sheet("Documents")
ws3.append(["doc_id", "status", "note"])
for c in ws3[1]:
    c.font = bold; c.fill = hdr_fill
for row in DOC_ROWS:
    ws3.append(list(row))
ws3.column_dimensions["A"].width = 8
ws3.column_dimensions["B"].width = 12
ws3.column_dimensions["C"].width = 60

wb.save(OUT)
print("Template written:", OUT)
