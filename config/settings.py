from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
REPORT_DIR = BASE_DIR / "reports"
SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".docx"}
REDACTION_TEXT = "[REDACTED]"

for directory in (INPUT_DIR, OUTPUT_DIR, REPORT_DIR):
    directory.mkdir(parents=True, exist_ok=True)
