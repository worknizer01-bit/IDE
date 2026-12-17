# Folder-to-SOP Studio

A separate Windows desktop utility in this repository for turning an entire documentation folder tree into one editable, source-traceable SOP / IT operations manual.

## What it does

- Select one main folder; scans supported files recursively through every subfolder.
- Processes each document independently rather than sending the whole folder into one prompt.
- Extracts text from DOCX, PDF, XLSX/XLSM, PPTX, text, CSV, XML, JSON, YAML and MSG (MSG requires `extract-msg`).
- Sends embedded DOCX/PPTX images, standalone image files, and rendered PDF pages to a local vision-language model so screenshots, scanned pages and diagrams can be examined.
- Saves a checkpoint after each file in `_SOP_Studio_Work/progress.json`.
- Skips unchanged completed files on Resume.
- Stop & Finalize finishes the current model request, saves the checkpoint, and consolidates completed documents only. Incomplete files are retried on Resume.
- Hierarchical consolidation avoids putting the whole repository into one context window.
- Creates one interactive HTML manual with a source register. Open it in a browser, enable editing, then save the edited HTML or print to PDF.
- Keeps source files unchanged.

## Local AI model

Default: **Gemma 4 E4B** through Ollama's local API. It accepts image inputs and runs on the user's machine. Install Ollama and download the model once while internet is available:

```text
ollama pull gemma4:e4b
```

Then start Ollama and launch this application. After the model is downloaded, document analysis runs locally; no cloud AI API is called.

**Hardware note:** Gemma 4 E4B Q4 is a plausible choice for a 16 GB RAM computer, but CPU-only inference may be slow. Test a representative folder first. This tool does not claim a speed guarantee.

## Run from source (Windows)

```text
python -m pip install -r requirements-sop-studio.txt
python sop_studio.py
```

## Download a Windows executable

Open the repository's **Actions** tab, select **Build Folder-to-SOP Studio**, run the workflow, then download the `Folder-to-SOP-Studio-Windows` artifact. The executable contains the Python application and document-extraction libraries, but not Ollama or the multi-gigabyte Gemma model. Install Ollama and pull the model separately once.

## Stop and resume

1. Select the root documentation folder.
2. Click **Start / Resume scan**.
3. Click **Stop & Finalize** whenever you want to stop. The current model call is allowed to finish; already completed documents remain saved.
4. The app consolidates the completed documents into `_SOP_Studio_Work/Consolidated_IT_SOP.html`.
5. Open the HTML, choose **Edit / lock content**, revise the draft, then **Save edited HTML**.
6. Later, select the same folder and click **Start / Resume scan** to process remaining or changed files.

## Important limitations and safeguards

- The app does not change original files. It writes work data and outputs in a new `_SOP_Studio_Work` folder under the selected root.
- Legacy binary .DOC and .XLS are listed for attention and should be converted to DOCX/XLSX working copies.
- MSG image attachments are best-effort. Password-protected, corrupt, encrypted, unusual embedded objects, and complex spreadsheet drawings may not extract correctly.
- The first version extracts spreadsheet cell values; it does not yet interpret embedded Excel charts or images.
- The PDF vision pass renders pages that contain embedded images or very little extractable text, subject to a page cap. Large documents may take time.
- AI output is a draft, not approved policy. Verify every instruction, conflict, role, approval and technical value against original documents before publication.
- Email threads, trackers, signed forms and contracts are evidence/context, not automatically authoritative procedures.
- Do not place confidential corporate data in public GitHub. Keep your source repository on your approved local storage. Only the application source belongs in GitHub.
