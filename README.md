# IT Procedures Documentation Analyzer

A local Windows desktop utility that scans procedure-related Word and Excel documents for common credential-like patterns, writes sanitized copies, and produces a CSV audit report.

## Desktop application

The app has an Overview & Scan dashboard, a Findings table, and Scan History. It uses Python's built-in Tkinter UI, so no separate UI framework is required.

### Build a Windows executable with GitHub Actions

1. Open the repository's **Actions** tab.
2. Select **Build Windows desktop app**.
3. Select **Run workflow** and confirm.
4. When the workflow finishes, open its run and download the **IT-Procedure-Scanner-Windows** artifact.
5. Extract the downloaded ZIP. Run `IT-Procedure-Scanner.exe` from the extracted folder.

The executable is built on a Windows runner. Do not try to package a Windows executable from the Linux Codespaces environment.

### Run from source in GitHub Codespaces

    python -m pip install -r requirements.txt
    python make_test_files.py
    python main.py

To launch the graphical interface in a desktop environment:

    python gui.py

Codespaces may not provide a desktop display for Tkinter. The Windows Actions build is the intended way to produce the desktop executable.

## Using the desktop app

1. Select the folder containing your procedures documentation.
2. Select a separate output folder. The app creates:
   - `sanitized/` — copies of supported documents with detected text redacted.
   - `reports/security_audit_report.csv` — audit results.
   - `reports/scan_history.json` — recent scan summaries.
3. Click **Start Scan**. Original files are not modified.

Supported file types: `.xlsx`, `.xlsm`, and `.docx`. Subfolders are included.

## Safety and limitations

- Use synthetic test files in GitHub Codespaces and GitHub Actions.
- Do not commit or upload real corporate documents, credentials, network diagrams, or infrastructure details unless your organization has explicitly approved that processing location and workflow.
- The desktop app processes selected files locally. Still follow your organization's rules for local software and data handling.
- A portable executable may be blocked by AppLocker, WDAC, antivirus, or other company controls. Obtain IT approval; do not attempt to bypass those controls.
- This is a prototype, not a security-certified DLP tool. Pattern matching can miss secrets and can produce false positives.
- A zero-match result does not prove a file is clean.
- Scanning covers worksheet string cells/comments and Word paragraphs, tables, headers, and footers. It does not cover OCR/images, embedded files, Word comments, hyperlinks, metadata, or every secret format.
- Private-key detection flags the header-containing text unit; it does not guarantee removal of an entire multi-paragraph key block. Do not rely on this prototype to sanitize private keys.
- Word paragraph redaction may affect run-level formatting.

Review every sanitized output before downstream use.
