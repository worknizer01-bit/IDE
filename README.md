# IT Documentation Analyzer

A starter Python utility that scans .xlsx, .xlsm, and .docx files for common credential-like patterns, writes sanitized copies, and produces a CSV audit report.

## Run in GitHub Codespaces

    python -m pip install -r requirements.txt
    python make_test_files.py
    python main.py

Results are written to output/ and reports/security_audit_report.csv.

## Safety and limitations

- Start with synthetic test files only.
- Do not commit or upload real corporate documents, credentials, network diagrams, or infrastructure details unless your organization has explicitly approved that processing location and workflow.
- This is a prototype, not a security-certified DLP tool. Pattern matching can miss secrets and can produce false positives.
- A zero-match result does not prove a file is clean.
- Scanning covers worksheet string cells/comments and Word paragraphs, tables, headers, and footers. It does not cover OCR/images, embedded files, Word comments, hyperlinks, metadata, or every secret format.
- Private-key detection flags the header-containing text unit; it does not guarantee removal of an entire multi-paragraph key block. Do not rely on this prototype to sanitize private keys.
- Word paragraph redaction may affect run-level formatting.

Review every sanitized output before downstream use.
