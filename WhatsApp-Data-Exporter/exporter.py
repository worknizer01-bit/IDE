import csv, json, sys
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parent / "exports"
OUT.mkdir(exist_ok=True)
def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
def write_xlsx(path, sheets):
    wb = Workbook(); wb.remove(wb.active)
    for title, rows, fields in sheets:
        ws = wb.create_sheet(title[:31] or "Export")
        ws.append(fields)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="245A73")
        for row in rows: ws.append([str(row.get(k, "") or "") for k in fields])
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            width = min(48, max(12, max(len(str(c.value or "")) for c in col) + 2))
            ws.column_dimensions[get_column_letter(col[0].column)].width = width
    wb.save(path)
p = json.load(sys.stdin)
if p.get("kind") == "contacts":
    rows = p.get("contacts", []); fields = ["name","phone","jid","source","group"]
    write_csv(OUT/"whatsapp_numbers.csv", rows, fields)
    write_xlsx(OUT/"whatsapp_numbers.xlsx", [("Numbers", rows, fields)])
    print("Created whatsapp_numbers.csv and whatsapp_numbers.xlsx")
elif p.get("kind") == "chats":
    rows = p.get("messages", [])
    fields = ["chat_name","chat_jid","timestamp","sender_name","sender","direction","message_type","text"]
    write_csv(OUT/"whatsapp_messages.csv", rows, fields)
    write_xlsx(OUT/"whatsapp_chats.xlsx", [("Messages", rows, fields)])
    with (OUT/"whatsapp_chats.json").open("w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)
    print("Created CSV, XLSX and JSON conversation exports")
else: raise ValueError("Unknown export kind")
