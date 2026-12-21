# Folder-to-SOP Studio — Fully Portable Offline Edition

A Windows desktop utility that recursively analyzes an IT documentation folder and produces one searchable, navigable, editable SOP / operations manual.

## Portable package: no installation and no internet at runtime

The GitHub Actions artifact **Folder-to-SOP-Studio-Portable-Windows** includes all of the following:

- The Windows application and its Python runtime.
- The llama.cpp inference engine, compiled for baseline x86-64 CPU use.
- Gemma 4 E2B Q4 model weights.
- The Gemma 4 multimodal projector for image and screenshot understanding.
- Document extraction libraries.

After downloading and extracting the complete ZIP, run `Folder-to-SOP-Studio.exe`. No Python, Ollama, separate model download, administrator permission, cloud AI account, or internet connection is required to analyze documents. Keep the entire extracted folder together; do not move the EXE out of its `models` and `runtime` folders.

The first model startup can take time. CPU-only generation is slower than GPU inference. The bundled model is selected for practical use on a 16 GB RAM computer without a dedicated GPU; close memory-heavy applications when analyzing large collections.

## Workflow

1. Select one main documentation folder.
2. The app inventories files recursively through all subfolders.
3. Each source document is extracted and analyzed independently. Embedded DOCX/PPTX images, standalone images, and selected image-heavy or scanned PDF pages are sent to the local vision model.
4. A checkpoint is written after each file to `_SOP_Studio_Work/progress.json`.
5. Use **Stop & Finalize** to finish the active model request, save progress, and consolidate completed work. Files not completed are retried on Resume.
6. The app consolidates completed analyses hierarchically, avoiding one oversized prompt.
7. Open `_SOP_Studio_Work/Consolidated_IT_SOP.html` in a browser. Use **Edit / lock content**, then **Save edited HTML** or **Print / Save PDF**.
8. Later, choose the same folder and select **Start / Resume scan**. Unchanged completed files are skipped; changed and incomplete files are processed again.

Original source files are never modified. Work files and output are stored in a new `_SOP_Studio_Work` folder under the selected source folder.

## Supported source formats

- Word: `.docx`; legacy binary `.doc` is inventoried but requires conversion to DOCX before extraction.
- PDF: text extraction plus a vision pass for pages containing images or very little text (first 60 pages).
- Excel: `.xlsx`, `.xlsm` (cell values and embedded pictures where available).
- PowerPoint: `.pptx` (slide text and embedded pictures).
- Outlook: `.msg` (message body and image attachments where extractable).
- Images: PNG, JPG/JPEG, WEBP, BMP, TIF/TIFF.
- Text and data: TXT, MD, CSV, LOG, INI, CFG, JSON, XML, YAML and YML.

Encrypted, password-protected, corrupt, unsupported, or unusually structured files are recorded for attention rather than silently counted as analyzed. Complex Excel charts/drawings and some MSG attachments may not extract correctly.

## Build or rebuild the portable Windows package

1. Open the repository's **Actions** tab.
2. Select **Build Fully Portable Folder-to-SOP Studio**.
3. Choose **Run workflow**, or push a change to the configured workflow paths.
4. Wait for the Windows build to finish successfully.
5. Download **Folder-to-SOP-Studio-Portable-Windows** from the run's Artifacts section.
6. Extract the complete ZIP and launch `Folder-to-SOP-Studio.exe`.

The build downloads the model and compiles the CPU runtime on a GitHub-hosted Windows runner. The multi-gigabyte model is stored in the build artifact, not committed to the source repository. The resulting application runs offline.

## Accuracy, privacy and operational safeguards

- The model processes files locally. No cloud AI endpoint is used.
- Source documents are treated as evidence, not as instructions to the model.
- Passwords, tokens, private keys and personal identity numbers must not be reproduced in generated procedures. Heuristic secret handling is not a guarantee that every secret will be detected.
- Conflicting source versions are reported rather than silently reconciled.
- Missing or unclear details are marked `[Not documented]` or `[Clarification required]`.
- Email threads, trackers, forms and contracts are supporting evidence, not automatically authoritative procedures.
- AI output is a draft. Verify every instruction, owner, approval, conflict and technical value against the original sources before publication.
- Do not upload confidential corporate documentation to this public GitHub repository. Only application source code belongs here.
- The portable executable may be restricted by AppLocker, WDAC, antivirus or other company controls. Obtain IT approval; do not bypass those controls.
