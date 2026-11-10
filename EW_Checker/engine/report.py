"""Generate the Excel claim report from checker output."""
import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

VERDICT_FILL = {
    "PASS": PatternFill("solid", fgColor="C6EFCE"),
    "FAIL": PatternFill("solid", fgColor="FFC7CE"),
    "REVIEW": PatternFill("solid", fgColor="FFEB9C"),
    "MISSING": PatternFill("solid", fgColor="D9D9D9"),
    "N_A": PatternFill("solid", fgColor="F2F2F2"),
}

def generate_report(result, out_path):
    wb = openpyxl.Workbook()
    claim = result.get("claim", {})
    results = result.get("results", [])
    overall = result.get("overall", {})

    # ---- Summary ----
    ws = wb.active
    ws.title = "Summary"
    bold = Font(bold=True)
    ws["A1"] = "EW Claim Service-History Check — Summary"; ws["A1"].font = Font(bold=True, size=13)
    order = ["reg_no", "model", "fuel_type", "dealer_name", "failed_component",
             "delivery_date", "ew_start_date", "ew_end_date", "ew_km_cap",
             "claim_date", "claim_odometer_km", "claim_amount"]
    r = 3
    for k in order:
        ws.cell(r, 1, k.replace("_", " ").title()).font = bold
        ws.cell(r, 2, claim.get(k, ""))
        r += 1
    r += 1
    ws.cell(r, 1, "OVERALL VERDICT").font = bold
    c = ws.cell(r, 2, overall.get("status", ""))
    c.font = Font(bold=True, size=12)
    if overall.get("status", "").startswith(("COVERED",)):
        c.fill = VERDICT_FILL["PASS"]
    elif "SHQ" in overall.get("status", ""):
        c.fill = VERDICT_FILL["REVIEW"]
    elif overall.get("status", "").startswith(("NOT", "HOLD")):
        c.fill = VERDICT_FILL["FAIL"]
    else:
        c.fill = VERDICT_FILL["REVIEW"]
    r += 1
    ws.cell(r, 1, "Summary").font = bold
    ws.cell(r, 2, overall.get("summary", ""))

    # ---- Verdicts ----
    ws2 = wb.create_sheet("Verdicts")
    headers = ["Id", "Section", "Check", "Verdict", "Reason"]
    ws2.append(headers)
    for h in headers:
        ws2.cell(1, headers.index(h) + 1).font = bold
    for res in results:
        ws2.append([res["id"], res["section"], res["check"], res["verdict"], res["reason"]])
        row = ws2.max_row
        ws2.cell(row, 4).fill = VERDICT_FILL.get(res["verdict"], PatternFill())
    widths = [6, 34, 46, 14, 80]
    for i, w in enumerate(widths, 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    for row in ws2.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    # ---- Service history echo ----
    ws3 = wb.create_sheet("ServiceHistory")
    ws3.append(["service_date", "odometer_km", "workshop", "authorized", "oil_change",
                "major_service", "items_replaced", "operations_performed", "deviation", "justification"])
    for h in ws3[1]:
        h.font = bold
    for rec in result.get("_history", []):
        ws3.append([rec.get("service_date", ""), rec.get("odometer_km", ""), rec.get("workshop", ""),
                    "Y" if rec.get("authorized") else "N", "Y" if rec.get("oil_change") else "",
                    "Y" if rec.get("major_service") else "", rec.get("items_replaced", ""),
                    rec.get("operations_performed", ""), "Y" if rec.get("deviation") else "",
                    rec.get("deviation_justification", "")])
    for i, w in enumerate([13, 12, 16, 10, 10, 13, 30, 30, 9, 30], 1):
        ws3.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

    wb.save(out_path)
    return out_path
