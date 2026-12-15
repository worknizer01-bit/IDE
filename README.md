# Offline AI Reporter

A portable Windows desktop application for analyzing IT procedures and generating local AI reports. Suggested report templates and custom instructions are presented side by side.

## Main capabilities
- IT documentation mind maps (Mermaid)
- Communication and responsibility matrices
- SOP / procedure summaries
- Process inventories
- Access and responsibility matrices
- Management overviews and IT support knowledge bases
- Custom reports from natural-language instructions
- Optional standalone interactive HTML output with search, collapse/expand, and print support
- Local AI reasoning and a separate quality-review stage

## Context-window handling
The bundled Qwen3-4B model has an 8,192-token context window. The reporter does not send an entire folder as one prompt. It extracts supported documents independently, masks likely credential values, splits long documents into smaller segments, summarizes each segment, and hierarchically consolidates those summaries before generating and reviewing the requested report. Each model call is token-budgeted with a safety margin to avoid context overflow.

If a file cannot be extracted, the report lists it under Files requiring attention instead of silently treating it as analyzed. Check final reports against the source documents.

## Supported source formats
.docx, .xlsx, .xlsm, .pptx, .pdf, .xml, .txt, .md, .csv, .log, .ini, .cfg, .json, .yaml, and .yml.

Image-only PDFs, OCR, embedded files, legacy .doc/.xls/.ppt, and password-protected or corrupt documents may require separate handling.

## Build a portable Windows package with GitHub Actions
1. Open the repository Actions tab.
2. Select Build Windows desktop app.
3. Select Run workflow (or wait for a push-triggered build).
4. When the workflow succeeds, download the Offline-AI-Reporter-Windows artifact.
5. Extract the ZIP and run Offline-AI-Reporter.exe.
6. Keep the extracted application folder intact; the bundled models directory is required.

The Windows executable is built on a Windows runner. Do not try to package a Windows executable from Linux Codespaces.

## Run from source
    python -m pip install -r requirements.txt
    python gui.py

Codespaces may not provide a desktop display for Tkinter. Use the Windows Actions build to create the desktop package.

## Hardware
The bundled Qwen3-4B Q4_K_M model runs on CPU and is intended for systems with 16 GB RAM and no dedicated GPU. Generation can be slow on CPU, especially for large document collections.

## Privacy and operational cautions
- The model and document extraction run locally; no AI API is used.
- Likely credential values are masked before text is passed to the local model. This masking is heuristic and is not guaranteed to detect every secret.
- Do not upload real corporate documentation to GitHub or any cloud service unless your organization has explicitly approved that location and workflow.
- The portable executable may be blocked by AppLocker, WDAC, antivirus, or other company controls. Obtain IT approval; do not bypass those controls.
- AI confidence scores are estimates, not measured accuracy. Generated content is a draft, not authoritative policy. Validate every process, owner, escalation, and technical detail against the source documents.
- This is a prototype, not a security-certified DLP or documentation-governance product.