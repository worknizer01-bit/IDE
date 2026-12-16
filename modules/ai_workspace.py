"""Offline AI Reporter: suggested reports and custom prompts, with staged context-safe reasoning."""
import html
import json
import os
import ctypes
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from .document_tasks import SUPPORTED, extract_file
from .credential_scanner import sanitize_text
from .offline_ai import OfflineAI, MODEL_FILENAME

CUSTOM_TASK_LABEL = "Custom task — write your own prompt"

PRESETS = {
    "IT documentation mind map": "Create a hierarchical mind map of the IT procedures. Return valid Mermaid mindmap syntax in a fenced mermaid block. Group departments, systems, processes, roles, prerequisites, steps, exceptions and dependencies. Use only source-supported facts.",
    "Communication matrix": "Create a communication and responsibility matrix with activity, initiating role, responsible team, stakeholder, channel, trigger, evidence, escalation and source reference. Do not infer owners or channels.",
    "SOP / procedure summary": "Create a structured SOP with purpose, scope, roles, prerequisites, numbered steps, decisions, exceptions, escalation, evidence and review checklist. Flag missing details.",
    "Process inventory": "Build a process inventory with purpose, trigger, inputs, outputs, systems, roles, dependencies, risks and source files.",
    "Access and responsibility matrix": "Create an access matrix with request type, requester, approver, implementer, validator, evidence and revocation/expiry steps. Do not infer approvals.",
    "Management overview": "Prepare an executive overview of the documented IT procedures: domains, key services, recurring workflows, dependencies, gaps, risks and recommended documentation improvements. Cite source filenames for key points.",
    "Knowledge base / FAQ": "Create a practical IT support knowledge base with topics, symptoms, documented resolution steps, prerequisites, escalation conditions and source filenames. Do not invent troubleshooting steps.",
}


def interactive_html(title, body):
    safe_title = html.escape(title)
    safe_body = html.escape(body)
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>""" + safe_title + """</title><style>
body{font:15px Segoe UI,Arial,sans-serif;margin:0;background:#f4f6fa;color:#1e293b}
header{position:sticky;top:0;background:#17243a;color:white;padding:18px 5%;z-index:2}
main{max-width:1100px;margin:24px auto;padding:0 20px}
input{padding:10px;width:min(500px,90%);border:1px solid #cbd5e1;border-radius:6px}
article{background:white;padding:24px;border-radius:10px;box-shadow:0 2px 12px #0001;white-space:pre-wrap;line-height:1.55;overflow-wrap:anywhere}
button{padding:8px 12px;margin:8px 6px 8px 0;cursor:pointer}.muted{color:#cbd5e1;font-size:12px}
</style><header><strong>""" + safe_title + """</strong><div class="muted">Generated locally • Verify before operational use</div></header>
<main><input id="q" placeholder="Search this deliverable…"><button onclick="window.print()">Print / Save PDF</button>
<button onclick="document.getElementById('content').hidden=!document.getElementById('content').hidden">Collapse / expand</button>
<article id="content">""" + safe_body + """</article></main>
<script>const original=""" + json.dumps(safe_body) + """;
document.getElementById('q').addEventListener('input',e=>{const el=document.getElementById('content');el.textContent=original;const q=e.target.value.toLowerCase();el.style.outline=q?(el.textContent.toLowerCase().includes(q)?'2px solid #60a5fa':'2px solid #f59e0b'):'none';});</script></html>"""


class AIWorkspace(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=18)
        self.folder = tk.StringVar()
        self.output_folder = tk.StringVar(value=str(Path.home() / "Offline AI Reporter Output"))
        self.output_format = tk.StringVar(value="Interactive HTML webpage")
        self.selected_report = tk.StringVar(value="IT documentation mind map")
        self.status = tk.StringVar(value=f"Offline model: models/{MODEL_FILENAME} • Ready")
        self.progress = tk.DoubleVar(value=0)
        self.stop_event = threading.Event()
        self.worker_thread = None
        self._build()

    def _build(self):
        ttk.Label(self, text="Offline AI Reporter", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(self, text="Analyze local IT documentation and generate structured reports. Source content is processed locally; likely secrets are masked before AI analysis.", wraplength=1050).pack(anchor="w", pady=(4, 12))

        folder_row = ttk.Frame(self)
        folder_row.pack(fill="x", pady=(0, 12))
        ttk.Label(folder_row, text="Documentation root folder").pack(side="left")
        ttk.Entry(folder_row, textvariable=self.folder).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(folder_row, text="Browse…", command=self._browse).pack(side="left")

        output_row = ttk.Frame(self)
        output_row.pack(fill="x", pady=(0, 12))
        ttk.Label(output_row, text="Report output folder").pack(side="left")
        ttk.Entry(output_row, textvariable=self.output_folder).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(output_row, text="Browse…", command=self._browse_output).pack(side="left")
        ttk.Label(output_row, text="  Format").pack(side="left", padx=(12, 0))
        ttk.Combobox(output_row, textvariable=self.output_format, state="readonly", width=25,
                     values=("Interactive HTML webpage", "HTML webpage", "Markdown document", "Plain text")).pack(side="left", padx=(6, 0))

        suggested = ttk.LabelFrame(self, text="Suggested AI reports", padding=10)
        suggested.pack(fill="x", expand=False, pady=(0, 8))
        ttk.Label(suggested, text="Choose a ready-made report type.").pack(anchor="w")
        self.report_list = tk.Listbox(suggested, height=5, exportselection=False, font=("Segoe UI", 10))
        for name in PRESETS:
            self.report_list.insert("end", name)
        self.report_list.pack(fill="x", expand=False, pady=(5, 6))
        self.report_list.selection_set(0)
        self.report_list.bind("<<ListboxSelect>>", self._select_report)
        self.run_button = ttk.Button(suggested, text="Generate selected suggested report", command=lambda: self._run("suggested"))
        self.run_button.pack(anchor="w")

        custom = ttk.LabelFrame(self, text="Custom AI task — your own prompt and deliverable", padding=10)
        custom.pack(fill="x", expand=False, pady=(0, 8))
        ttk.Label(custom, text="Describe exactly what you want the offline AI to create (e.g. an HTML dashboard, checklist, matrix, mind map, or another deliverable). This is independent of the suggested reports above.").pack(anchor="w")
        self.custom_instruction = tk.Text(custom, height=6, wrap="word")
        self.custom_instruction.pack(fill="x", expand=False, pady=(6, 6))
        self.custom_instruction.insert("1.0", "Describe your custom deliverable, intended audience, required sections, and preferred structure…")
        self.custom_run_button = ttk.Button(custom, text="Generate custom AI task", command=lambda: self._run("custom"))
        self.custom_run_button.pack(anchor="w")

        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=8)
        self.stop_button = ttk.Button(actions, text="Stop & finalize partial report", command=self._stop, state="disabled")
        self.stop_button.pack(side="left")
        ttk.Progressbar(actions, variable=self.progress, maximum=100).pack(side="left", fill="x", expand=True, padx=12)
        ttk.Label(self, textvariable=self.status, wraplength=1050).pack(anchor="w")

        live = ttk.LabelFrame(self, text="Live processing", padding=8)
        live.pack(fill="x", pady=(6, 4))
        self.current_file = tk.StringVar(value="Waiting to start")
        self.processing_counts = tk.StringVar(value="0 / 0 files extracted • 0 AI segments reviewed")
        ttk.Label(live, textvariable=self.current_file, wraplength=1050).pack(anchor="w")
        ttk.Label(live, textvariable=self.processing_counts).pack(anchor="w", pady=(3, 4))
        log_frame = ttk.Frame(live)
        log_frame.pack(fill="x")
        self.activity = tk.Text(log_frame, height=5, wrap="none", state="disabled", font=("Consolas", 9))
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.activity.yview)
        self.activity.configure(yscrollcommand=log_scroll.set)
        self.activity.pack(side="left", fill="x", expand=True)
        log_scroll.pack(side="right", fill="y")

        ttk.Label(self, text="Generated report and AI reasoning", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 4))
        self.output = tk.Text(self, wrap="word", font=("Consolas", 10), height=16)
        self.output.pack(fill="both", expand=True)

    def _select_report(self, _event=None):
        selection = self.report_list.curselection()
        if not selection:
            return
        name = self.report_list.get(selection[0])
        self.selected_report.set(name)
        self.status.set(f"Suggested report selected: {name}. Use the Suggested AI Reports button to generate it. The Custom AI Task section remains independent.")

    def _browse(self):
        folder = filedialog.askdirectory(title="Select IT procedures documentation root folder")
        if folder:
            self.folder.set(folder)

    def _browse_output(self):
        folder = filedialog.askdirectory(title="Choose report output folder", initialdir=self.output_folder.get() or str(Path.home()), mustexist=True)
        if folder:
            self.output_folder.set(folder)

    def _run(self, mode="suggested"):
        folder = Path(self.folder.get()).expanduser()
        if mode == "custom":
            instruction = self.custom_instruction.get("1.0", "end").strip()
            title = "Custom AI report"
            if instruction.startswith("Describe your custom deliverable"):
                instruction = ""
        else:
            selection = self.report_list.curselection()
            selected_name = self.report_list.get(selection[0]) if selection else next(iter(PRESETS))
            instruction = PRESETS[selected_name]
            title = selected_name
        if not folder.is_dir() or not instruction:
            messagebox.showerror("Missing information", "Select a valid documentation folder and enter a custom prompt (or select a suggested report).")
            return
        self.stop_event.clear()
        self.run_button.configure(state="disabled")
        self.custom_run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.progress.set(0)
        self.current_file.set("Preparing document list…")
        self.processing_counts.set("0 / 0 files extracted • 0 AI segments reviewed")
        self.activity.configure(state="normal")
        self.activity.delete("1.0", "end")
        self.activity.configure(state="disabled")
        self.output.delete("1.0", "end")
        self.output.insert("end", "Preparing local document extraction…\\n")
        self.status.set("Starting local document extraction…")
        self.worker_thread = threading.Thread(target=self._worker, args=(folder, instruction, title), daemon=True)
        self.worker_thread.start()

    @staticmethod
    def _split_text(text, limit=2600):
        paragraphs = text.splitlines()
        chunks, current = [], ""
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            while len(paragraph) > limit:
                if current:
                    chunks.append(current)
                    current = ""
                chunks.append(paragraph[:limit])
                paragraph = paragraph[limit:]
            if len(current) + len(paragraph) + 1 > limit and current:
                chunks.append(current)
                current = paragraph
            else:
                current = (current + "\n" + paragraph).strip()
        if current:
            chunks.append(current)
        return chunks or ["(No extractable text)"]

    def _stop(self):
        if self.worker_thread and self.worker_thread.is_alive():
            self.stop_event.set()
            self.stop_button.configure(state="disabled")
            self.status.set("Stop requested — finishing the current AI segment, then generating a report from completed evidence…")
            self._log_activity("STOP REQUESTED  No new files/segments will be started; completed evidence will be finalized.")

    def _worker(self, folder, instruction, title):
        keep_awake = False
        summaries, errors = [], []
        processed_files = 0
        was_stopped = False
        try:
            # Prevent Windows system sleep while this worker is active; display may still turn off.
            if os.name == "nt":
                flags = 0x80000000 | 0x00000001
                keep_awake = bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
                if keep_awake:
                    self._log_activity("POWER  Windows sleep is being prevented while processing; display may turn off.")
            self._set_progress(1, "Loading bundled offline AI model…")
            self._log_activity("Loading bundled offline AI model")
            engine = OfflineAI(n_ctx=8192)

            files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED)
            total_files = len(files)
            if not files:
                raise ValueError("No supported files were found. Supported: DOCX, XLSX, XLSM, PPTX, PDF, XML and text/config formats.")
            total_chunks = 0
            completed_chunks = 0

            for file_index, path in enumerate(files, 1):
                if self.stop_event.is_set():
                    was_stopped = True
                    break
                relative = str(path.relative_to(folder))
                self._set_live_file(f"EXTRACTING  {relative}", f"{processed_files}/{total_files} files completed • {completed_chunks} AI segments reviewed")
                self._set_progress(2 + 18 * file_index / max(total_files, 1), f"Extracting file {file_index}/{total_files}: {relative}")
                self._log_activity(f"EXTRACT {file_index}/{total_files}  {relative}")
                try:
                    extracted = extract_file(path)
                    masked, _ = sanitize_text(extracted)
                    if not masked.strip():
                        errors.append(f"{relative}: No extractable text")
                        continue
                except Exception as exc:
                    errors.append(f"{relative}: {type(exc).__name__}: {exc}")
                    self._log_activity(f"SKIPPED  {relative} — {type(exc).__name__}: {exc}")
                    continue

                pieces = self._split_text(masked)
                total_chunks += len(pieces)
                file_had_summary = False
                for part_no, piece in enumerate(pieces, 1):
                    if self.stop_event.is_set():
                        was_stopped = True
                        break
                    completed_chunks += 1
                    self._set_progress(20 + 55 * min(completed_chunks / max(total_chunks, completed_chunks), 1),
                                       f"AI analysis: {relative} (segment {part_no}/{len(pieces)})")
                    self._set_live_file(f"AI ANALYZING  {relative} (segment {part_no}/{len(pieces)})",
                                        f"{processed_files}/{total_files} files completed • {completed_chunks} AI segments reviewed")
                    self._log_activity(f"AI  {relative}  segment {part_no}/{len(pieces)}")
                    prompt = (
                        "Extract a concise, faithful evidence summary from this document segment. Preserve process steps, "
                        "roles, systems, decisions, exceptions, prerequisites and constraints. Do not infer missing facts. "
                        "Include source filename and useful headings. "
                        f"Document: {relative} | Segment {part_no}/{len(pieces)}"
                    )
                    summary = engine.run(prompt, piece, max_tokens=420)
                    summaries.append(f"SOURCE: {relative} (part {part_no})\n{summary}")
                    file_had_summary = True
                    self._append_output(f"\n\n### Evidence captured: {relative} — segment {part_no}/{len(pieces)}\n{summary}\n")
                if file_had_summary:
                    processed_files += 1
                if was_stopped:
                    break

            if not summaries:
                raise ValueError("No document evidence was processed, so there is nothing to finalize.")
            was_stopped = was_stopped or self.stop_event.is_set()
            self._set_progress(78, "Consolidating processed evidence…")
            self._append_output("\n\n---\n## Generating final deliverable from processed evidence\n")
            while len(summaries) > 4:
                reduced = []
                for start_index in range(0, len(summaries), 4):
                    batch = summaries[start_index:start_index + 4]
                    reduced.append(engine.run(
                        "Consolidate these evidence summaries. Preserve source filenames, process distinctions, roles, "
                        "decisions and exceptions. Remove duplication; never invent facts.",
                        "\n\n".join(batch), max_tokens=560
                    ))
                summaries = reduced
            evidence = "\n\n".join(summaries)
            self._set_progress(86, "Generating report from processed evidence…")
            answer = engine.run(
                instruction + "\n\nUse only evidence below. Cite source filenames. Clearly label unknowns. "
                "For tables include evidence strength where meaningful. Never present estimates as verified accuracy.",
                evidence, max_tokens=1500, on_token=self._append_output
            )
            self._set_progress(94, "Running AI reasoning and quality review…")
            self._append_output("\n\n---\n## AI reasoning and quality review\n\n")
            review = engine.run(
                "Critically review the deliverable against supplied evidence. Return confidence estimate (0-100), "
                "unsupported statements, omissions, contradictions, source coverage limits and corrections. Be conservative.",
                "EVIDENCE SUMMARIES:\n" + evidence + "\n\nPROPOSED REPORT:\n" + answer,
                max_tokens=700, on_token=self._append_output
            )
            combined = answer + "\n\n---\n## AI reasoning and quality review\n\n" + review
            combined += "\n\n> Confidence values are model estimates, not measured accuracy. Verify source documents before operational use."
            if was_stopped:
                combined += "\n\n## Processing stopped early\nThis report uses only documents and segments successfully processed before Stop was requested. It is a partial report, not a claim of full-folder coverage."
            if errors:
                combined += "\n\n## Files requiring attention\n" + "\n".join("- " + x for x in errors[:100])
            self.after(0, lambda result=combined, count=processed_files, issue_count=len(errors), stopped=was_stopped:
                       self._complete(result, count, issue_count, title, stopped))
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            self.after(0, lambda msg=message: self._failed(msg))
        finally:
            if keep_awake and os.name == "nt":
                try:
                    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
                except Exception:
                    pass

    def _set_progress(self, value, message):
        self.after(0, lambda v=value, m=message: (self.progress.set(v), self.status.set(m)))

    def _set_live_file(self, current, counts):
        self.after(0, lambda c=current, n=counts: (self.current_file.set(c), self.processing_counts.set(n)))

    def _log_activity(self, message):
        def append():
            self.activity.configure(state="normal")
            self.activity.insert("end", message + "\n")
            self.activity.see("end")
            self.activity.configure(state="disabled")
        self.after(0, append)

    def _append_output(self, chunk):
        """Append streamed model output safely from the background worker thread."""
        if not chunk:
            return
        def append():
            self.output.insert("end", chunk)
            self.output.see("end")
        try:
            self.after(0, append)
        except RuntimeError:
            pass

    def _complete(self, answer, count, errors, title, stopped=False):
        self.output.delete("1.0", "end")
        self.output.insert("1.0", answer)
        self.current_file.set("COMPLETE — report generated")
        self.processing_counts.set(f"{count} files processed • {errors} extraction issues • AI reasoning complete")
        self._log_activity(f"COMPLETE  {count} files processed; {errors} extraction issues")
        self.progress.set(100)
        self.status.set(f"Completed: analyzed {count} files; {errors} extraction issues. Choose where to save the report.")
        self.run_button.configure(state="normal")
        self.custom_run_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self._save_output(answer, title)

    def _failed(self, error):
        self.run_button.configure(state="normal")
        self.custom_run_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.current_file.set("FAILED — see error message")
        self._log_activity("FAILED  " + error)
        self.status.set("Report generation failed. No report was saved.")
        messagebox.showerror("Offline AI Reporter failed", error)

    def _save_output(self, answer, title):
        output_dir = Path(self.output_folder.get()).expanduser()
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Output folder unavailable", f"Cannot create or access the selected output folder:\\n{exc}")
            return
        safe_name = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in title).strip() or "AI report"
        format_name = self.output_format.get()
        extensions = {
            "Interactive HTML webpage": (".html", [("Interactive HTML webpage", "*.html")]),
            "HTML webpage": (".html", [("HTML webpage", "*.html")]),
            "Markdown document": (".md", [("Markdown document", "*.md")]),
            "Plain text": (".txt", [("Plain text", "*.txt")]),
        }
        default_ext, selected_types = extensions.get(format_name, extensions["Interactive HTML webpage"])
        path = filedialog.asksaveasfilename(
            title="Save AI report",
            initialdir=str(output_dir),
            initialfile=safe_name + default_ext,
            defaultextension=default_ext,
            filetypes=selected_types + [("All files", "*.*")],
        )
        if not path:
            self.status.set("Report generated and displayed; saving was cancelled.")
            return
        target = Path(path)
        if target.suffix.lower() in {".html", ".htm"}:
            if format_name == "HTML webpage":
                target.write_text("<!doctype html><meta charset=\"utf-8\"><title>" + html.escape(title) + "</title><pre>" + html.escape(answer) + "</pre>", encoding="utf-8")
            else:
                target.write_text(interactive_html(title, answer), encoding="utf-8")
        else:
            target.write_text(answer, encoding="utf-8")
        self.output_folder.set(str(target.parent))
        self.status.set(f"Report generated and saved: {path}")
