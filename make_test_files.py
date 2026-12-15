from pathlib import Path
from openpyxl import Workbook
from docx import Document

input_dir = Path(__file__).resolve().parent / "input"
input_dir.mkdir(exist_ok=True)
wb = Workbook()
ws = wb.active
ws.title = "Synthetic Inventory"
ws.append(["System", "Owner", "Notes"])
ws.append(["Demo App", "Example Team", "password=FakePassword123!"])
ws.append(["Test API", "Example Team", "api_key=FAKE-KEY-DO-NOT-USE"])
wb.save(input_dir / "sample_inventory.xlsx")
doc = Document()
doc.add_heading("Synthetic IT Operations Note", 0)
doc.add_paragraph("Environment: TRAINING ONLY")
doc.add_paragraph("Example configuration: client_secret=FAKE-SECRET-ONLY")
doc.add_paragraph("Example host: 192.0.2.10 (documentation-only address)")
doc.save(input_dir / "sample_operations.docx")
print("Created synthetic test files in input/.")
