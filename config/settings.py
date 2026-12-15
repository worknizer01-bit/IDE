import sys
from pathlib import Path

# In a packaged Windows build, keep working folders beside the executable.
# In source mode, keep them in the repository root.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
REPORT_DIR = BASE_DIR / "reports"
SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".docx"}
REDACTION_TEXT = "[REDACTED]"

for directory in (INPUT_DIR, OUTPUT_DIR, REPORT_DIR):
    directory.mkdir(parents=True, exist_ok=True)
