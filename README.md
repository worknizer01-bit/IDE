# IT Procedures Documentation Analyzer

A local Windows desktop utility that recursively scans IT procedure documentation for credential-like content, writes sanitized copies where supported, and produces a CSV audit report.

## Desktop application

The app has an Overview & Scan dashboard, a Findings table, Scan History, and an Offline AI Tasks workspace. It uses Python's built-in Tkinter UI, so no separate UI framework is required.

### Build a Windows executable with GitHub Actions

1. Open the repository's **Actions** tab.
2. Select **Build Windows desktop app**.
3. Select **Run workflow** and confirm.
4. When the workflow finishes, open its run and download the **IT-Procedure-Scanner-Offline-AI-Windows** artifact. This ZIP contains the application and the Qwen3-4B Q4_K_M model.
5. Extract the downloaded ZIP. Run `IT-Procedure-Scanner.exe` from the extracted folder. Keep the complete extracted folder together; the model is bundled in `models/`.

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
   - `reports/security_audit_report.csv` — audit results, including exact candidate location and the detected candidate value.
   - `reports/scan_history.json` — recent scan summaries.
3. Click **Start Scan**. Original files are not modified.

Supported file types: `.xlsx`, `.xlsm`, `.docx`, `.pptx`, `.pdf`, `.xml`, `.txt`, `.csv`, `.tsv`, `.json`, `.yaml`, `.yml`, `.ini`, `.conf`, `.config`, `.properties`, `.log`, `.md`, `.html`, `.sql`, `.ps1`, `.bat`, `.cmd`, `.sh`, `.env`, `.toml`, `.java`, `.py`, `.js`, `.ts`, `.cs`, `.vbs`, `.reg`, and `.rdp`. Subfolders are included.

Detection uses tolerant credential labels (including credential/cred./password/passphrase/secret/token/key variants), known token formats, connection-string patterns, and a complexity/entropy heuristic for possible standalone secrets. Complex standalone strings are flagged for manual review to limit false positives.

## Safety and limitations

- Use synthetic test files in GitHub Codespaces and GitHub Actions.
- Do not commit or upload real corporate documents, credentials, network diagrams, or infrastructure details unless your organization has explicitly approved that processing location and workflow.
- The desktop app processes selected files locally. Still follow your organization's rules for local software and data handling. Legacy Word files mislabeled as `.docx` are converted locally using LibreOffice (if installed) or Microsoft Word via Windows COM (if Word is installed). If neither converter is available, the file remains explicitly unscanned.
- A portable executable may be blocked by AppLocker, WDAC, antivirus, or other company controls. Obtain IT approval; do not attempt to bypass those controls.
- This is a prototype, not a security-certified DLP tool. Pattern matching can miss secrets and can produce false positives. `NO_PATTERN_MATCH` means only that no configured rule matched; it does not mean the file is clean. `REVIEW_REQUIRED` needs human validation. `UNSCANNED_ERROR` means the file was not scanned.
- A zero-match result does not prove a file is clean.
- Excel scanning covers cell text and comments; Word scanning covers paragraphs, tables, headers and footers; PowerPoint scanning covers slide text and tables; PDF scanning covers selectable text spans; text/XML scanning covers text lines. OCR/images, embedded files, comments, hyperlinks, metadata, and every secret format are not covered. Scanned/image-only PDFs need OCR and are not inspected.
- Private-key headers and complex standalone strings require manual review. The scanner does not guarantee safe removal of complete multi-line private-key blocks.
- Word paragraph redaction may affect run-level formatting.

Legacy binary Office formats (`.doc`, `.xls`, `.ppt`), macro-enabled PowerPoint, archives, and image OCR are not supported in this build. Corrupt, password-protected, or unsupported files are recorded as `UNSCANNED_ERROR`, never as clean.

The CSV now includes `candidate_location` and `candidate_credential` columns. The latter contains the detected value in plain text: treat the report as highly sensitive, store it in an access-controlled folder, and do not share it casually. Candidate locations are reported as paragraph/cell/page/line plus character offsets where available.

Review every sanitized output before downstream use.


## Offline AI workspace

The **Offline AI Tasks** tab uses a bundled Qwen3-4B Q4_K_M GGUF model through llama.cpp CPU inference. It is intended for 16 GB RAM systems without a dedicated GPU. First model initialization and generation may take time.

Built-in tasks include:
- IT procedure mind maps (Mermaid output)
- Communication and responsibility matrices
- SOP / procedure summaries
- Process inventories
- Access and responsibility matrices
- Custom natural-language tasks

The model runs locally; document text is not sent to an API. The application extracts supported documents locally and passes extracted text to the local model. Large collections are bounded to a text budget, so select a focused folder for each task. Image-only PDFs, OCR, embedded objects, and some legacy formats require separate handling.

The model is distributed under the model publisher's license. Review the Qwen model card and applicable license before organizational deployment. Generated content is a draft: validate every process, owner, escalation, and technical detail before operational use. Never use AI-generated output as proof that documents are free of credentials.
