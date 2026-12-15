import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from modules.scan_service import scan_folder
from modules.ai_workspace import AIWorkspace


APP_TITLE = "IT Procedures Documentation Analyzer"


class AnalyzerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1120x790")
        self.minsize(900, 650)
        self.configure(bg="#f3f5f8")

        self.source_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready. Select the main folder; all subfolders will be scanned.")
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_text_var = tk.StringVar(value="0%")
        self.current_file_var = tk.StringVar(value="No scan running.")
        self.summary_vars = {
            "processed": tk.StringVar(value="—"),
            "findings": tk.StringVar(value="—"),
            "failed": tk.StringVar(value="—"),
            "review": tk.StringVar(value="—"),
        }
        self.last_result = None
        self._configure_style()
        self._build_ui()
        self._load_history()

    def _configure_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f3f5f8")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("TLabel", background="#f3f5f8", foreground="#263244", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"), foreground="#17243a")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#667085")
        style.configure("CardTitle.TLabel", background="#ffffff", foreground="#667085", font=("Segoe UI", 9, "bold"))
        style.configure("Metric.TLabel", background="#ffffff", foreground="#17243a", font=("Segoe UI", 25, "bold"))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Accent.TButton", background="#2457c5", foreground="#ffffff", padding=(14, 9))
        style.map("Accent.TButton", background=[("active", "#1946a8"), ("disabled", "#aab8d3")])
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 9), background="#ffffff", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#e9edf4")
        style.configure("TNotebook", background="#f3f5f8", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 10), font=("Segoe UI", 10, "bold"))
        style.configure("Scan.Horizontal.TProgressbar", troughcolor="#e7ebf2", background="#2457c5", thickness=14)

    def _build_ui(self):
        header = ttk.Frame(self, padding=(28, 22, 28, 12))
        header.pack(fill="x")
        ttk.Label(header, text="IT Procedures Analyzer", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Local document scanning • Sanitized copies • Audit-ready reporting",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(5, 0))

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=24, pady=(8, 18))
        self.overview_tab = ttk.Frame(self.tabs, padding=20)
        self.findings_tab = ttk.Frame(self.tabs, padding=16)
        self.history_tab = ttk.Frame(self.tabs, padding=16)
        self.ai_tab = ttk.Frame(self.tabs, padding=0)
        self.tabs.add(self.overview_tab, text="Documentation Credentials Detection")
        self.tabs.add(self.findings_tab, text="Findings")
        self.tabs.add(self.history_tab, text="Scan History")
        self.tabs.add(self.ai_tab, text="Offline AI Tasks")
        self._build_overview()
        self._build_findings()
        self._build_history()
        AIWorkspace(self.ai_tab).pack(fill="both", expand=True)

        footer = ttk.Frame(self, padding=(24, 0, 24, 14))
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status_var, style="Subtitle.TLabel").pack(side="left")
        ttk.Label(footer, text="Files stay on this computer", style="Subtitle.TLabel").pack(side="right")

    def _build_overview(self):
        cards = ttk.Frame(self.overview_tab)
        cards.pack(fill="x", pady=(0, 18))
        for title, key in (("FILES PROCESSED", "processed"), ("FINDINGS", "findings"), ("REVIEW REQUIRED", "review"), ("FAILED FILES", "failed")):
            card = ttk.Frame(cards, style="Card.TFrame", padding=18)
            card.pack(side="left", fill="both", expand=True, padx=(0, 12))
            ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(card, textvariable=self.summary_vars[key], style="Metric.TLabel").pack(anchor="w", pady=(8, 0))

        panel = ttk.Frame(self.overview_tab, style="Card.TFrame", padding=20)
        panel.pack(fill="x", pady=(0, 16))
        ttk.Label(panel, text="SCAN A MAIN DOCUMENT FOLDER", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(
            panel,
            text="Choose the top-level folder. The scanner automatically searches every subfolder for supported documents.",
            style="Subtitle.TLabel",
            wraplength=950,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Label(panel, text="Main source folder").pack(anchor="w")
        source_row = ttk.Frame(panel, style="Card.TFrame")
        source_row.pack(fill="x", pady=(5, 14))
        ttk.Entry(source_row, textvariable=self.source_var).pack(side="left", fill="x", expand=True, ipady=7)
        ttk.Button(source_row, text="Browse…", command=self._choose_source).pack(side="left", padx=(8, 0))

        ttk.Label(panel, text="Output folder (sanitized files and reports)").pack(anchor="w")
        output_row = ttk.Frame(panel, style="Card.TFrame")
        output_row.pack(fill="x", pady=(5, 16))
        ttk.Entry(output_row, textvariable=self.output_var).pack(side="left", fill="x", expand=True, ipady=7)
        ttk.Button(output_row, text="Browse…", command=self._choose_output).pack(side="left", padx=(8, 0))

        actions = ttk.Frame(panel, style="Card.TFrame")
        actions.pack(fill="x")
        self.scan_button = ttk.Button(actions, text="Start Scan", style="Accent.TButton", command=self._start_scan)
        self.scan_button.pack(side="left")
        ttk.Button(actions, text="Open Output Folder", command=self._open_output).pack(side="left", padx=8)
        ttk.Button(actions, text="Open Audit Report", command=self._open_report).pack(side="left")

        progress_panel = ttk.Frame(self.overview_tab, style="Card.TFrame", padding=18)
        progress_panel.pack(fill="x", pady=(0, 16))
        progress_header = ttk.Frame(progress_panel, style="Card.TFrame")
        progress_header.pack(fill="x")
        ttk.Label(progress_header, text="SCAN PROGRESS", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(progress_header, textvariable=self.progress_text_var, style="CardTitle.TLabel").pack(side="right")
        self.progress_bar = ttk.Progressbar(
            progress_panel, mode="determinate", maximum=100,
            variable=self.progress_var, style="Scan.Horizontal.TProgressbar",
        )
        self.progress_bar.pack(fill="x", pady=(10, 10))
        ttk.Label(progress_panel, textvariable=self.current_file_var, style="Subtitle.TLabel", wraplength=950).pack(anchor="w")

        note = ttk.Frame(self.overview_tab, style="Card.TFrame", padding=18)
        note.pack(fill="both", expand=True)
        ttk.Label(note, text="IMPORTANT SAFETY NOTES", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(
            note,
            text=(
                "• Supported files: .xlsx, .xlsm, .docx, .pptx, .pdf, XML and common text/config files. Nested subfolders are included.\\n"
                "• Original documents are never changed; sanitized copies are written to the output folder.\\n"
                "• The audit report contains detected candidate values in plain text. Restrict access and protect it as sensitive data.\\n"
                "• NO_PATTERN_MATCH is not a clean bill of health. REVIEW_REQUIRED needs a human check; UNSCANNED_ERROR means the file was not inspected.\\n"
                "• PDF image-only pages, embedded objects, OCR, and legacy Office files are not covered. Review every output before use."
            ),
            justify="left",
            wraplength=950,
        ).pack(anchor="w")

    def _build_findings(self):
        top = ttk.Frame(self.findings_tab)
        top.pack(fill="x", pady=(0, 10))
        ttk.Label(top, text="Scan results", font=("Segoe UI", 15, "bold")).pack(side="left")
        ttk.Button(top, text="Refresh", command=self._refresh_findings).pack(side="right")
        columns = ("file", "candidate_location", "candidate_credential", "categories", "status", "accuracy_score", "ai_decision")
        self.findings_tree = ttk.Treeview(self.findings_tab, columns=columns, show="headings")
        headings = {
            "file": "FILE",
            "candidate_location": "EXACT CANDIDATE LOCATION",
            "candidate_credential": "CANDIDATE CREDENTIAL",
            "categories": "CATEGORY",
            "status": "STATUS", "accuracy_score": "AI CONFIDENCE", "ai_decision": "AI REASONING",
        }
        widths = {"file": 260, "candidate_location": 260, "candidate_credential": 260, "categories": 190, "status": 130, "accuracy_score": 110, "ai_decision": 170}
        for column in columns:
            self.findings_tree.heading(column, text=headings[column])
            self.findings_tree.column(column, width=widths[column], anchor="w")
        yscroll = ttk.Scrollbar(self.findings_tab, orient="vertical", command=self.findings_tree.yview)
        self.findings_tree.configure(yscrollcommand=yscroll.set)
        self.findings_tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

    def _build_history(self):
        ttk.Label(self.history_tab, text="Recent scans", font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(0, 12))
        columns = ("timestamp", "source", "processed", "findings", "failed")
        self.history_tree = ttk.Treeview(self.history_tab, columns=columns, show="headings")
        labels = {"timestamp": "DATE / TIME", "source": "SOURCE FOLDER", "processed": "PROCESSED", "findings": "FINDINGS", "failed": "FAILED"}
        widths = {"timestamp": 175, "source": 480, "processed": 100, "findings": 100, "failed": 80}
        for column in columns:
            self.history_tree.heading(column, text=labels[column])
            self.history_tree.column(column, width=widths[column], anchor="w")
        self.history_tree.pack(fill="both", expand=True)

    def _choose_source(self):
        chosen = filedialog.askdirectory(title="Select the MAIN procedures documentation folder")
        if chosen:
            self.source_var.set(chosen)
            if not self.output_var.get():
                self.output_var.set(str(Path(chosen).resolve().parent / (Path(chosen).name + "_IT_Procedure_Analyzer_Output")))

    def _choose_output(self):
        chosen = filedialog.askdirectory(title="Select where sanitized copies and reports will be saved")
        if chosen:
            self.output_var.set(chosen)

    def _start_scan(self):
        source = Path(self.source_var.get()).expanduser()
        output_text = self.output_var.get().strip()
        if not output_text:
            messagebox.showerror("Output folder required", "Choose an output folder.")
            return
        output = Path(output_text).expanduser()
        if not source.is_dir():
            messagebox.showerror("Source folder required", "Choose an existing main source folder first.")
            return
        source_resolved = source.resolve()
        output_resolved = output.resolve()
        if source_resolved == output_resolved or source_resolved in output_resolved.parents:
            messagebox.showerror(
                "Choose a separate output folder",
                "The output folder cannot be the source folder or a folder inside it. Choose a separate location to avoid scanning generated files.",
            )
            return
        if not messagebox.askyesno(
            "Start local scan?",
            "The selected main folder and all its subfolders will be scanned on this computer. Original files will not be modified. Continue?",
        ):
            return
        self.scan_button.configure(state="disabled")
        self.progress_var.set(0)
        self.progress_text_var.set("0%")
        self.current_file_var.set("Preparing file list…")
        self.status_var.set("Scanning documents in the background…")
        worker = threading.Thread(
            target=self._run_scan, args=(source_resolved, output_resolved), daemon=True
        )
        worker.start()

    def _queue_progress(self, completed, total, relative, state):
        self.after(0, lambda: self._update_progress(completed, total, relative, state))

    def _update_progress(self, completed, total, relative, state):
        percent = int((completed / total) * 100) if total else 100
        self.progress_var.set(percent)
        self.progress_text_var.set(f"{percent}%  ({completed}/{total})")
        if state == "processing":
            self.current_file_var.set(f"Processing: {relative}")
            self.status_var.set(f"Processing file {completed + 1} of {total}…")
        else:
            self.current_file_var.set(f"{'Completed' if state == 'completed' else 'Failed'}: {relative}")

    def _run_scan(self, source, output):
        try:
            def ai_review(rows):
                try:
                    from modules.offline_ai import OfflineAI
                    from modules.ai_review import review_scan_rows
                    return review_scan_rows(rows, OfflineAI())
                except Exception as exc:
                    for row in rows:
                        if row.get("status") in {"REDACTED", "REVIEW_REQUIRED"}:
                            row["accuracy_score"] = ""
                            row["ai_reasoning"] = "AI review unavailable: " + type(exc).__name__
                            row["ai_recommendation"] = "Manual verification required."
                            row["ai_decision"] = "Needs human review"
                    return rows
            result = scan_folder(
                source, output / "sanitized", output / "reports",
                progress_callback=self._queue_progress, ai_reviewer=ai_review,
            )
            self.after(0, lambda: self._scan_complete(result))
        except Exception as exc:
            error_name = type(exc).__name__
            self.after(0, lambda error=error_name: self._scan_failed(error))

    def _scan_complete(self, result):
        self.last_result = result
        self.summary_vars["processed"].set(str(result["processed"]))
        self.summary_vars["findings"].set(str(result["findings"]))
        self.summary_vars["review"].set(str(result.get("review_required", 0)))
        self.summary_vars["failed"].set(str(result["failed"]))
        self.progress_var.set(100)
        self.progress_text_var.set(f"100%  ({result['total_files']}/{result['total_files']})")
        self.current_file_var.set("Scan completed.")
        self._refresh_findings()
        self._load_history()
        self.scan_button.configure(state="normal")
        self.status_var.set(f"Completed: {result['processed']} processed, {result['failed']} failed.")
        messagebox.showinfo(
            "Scan completed",
            f"Files found: {result['total_files']}\nFiles processed: {result['processed']}\nFindings redacted: {result['findings']}\nFailed files: {result['failed']}\n\nReport: {result['report']}\n\nA zero-match result does not prove a document is clean.",
        )

    def _scan_failed(self, error_name):
        self.scan_button.configure(state="normal")
        self.current_file_var.set("Scan stopped because of an unexpected error.")
        self.status_var.set("Scan failed.")
        messagebox.showerror("Scan failed", f"The scan could not be completed ({error_name}).")

    def _refresh_findings(self):
        for item in self.findings_tree.get_children():
            self.findings_tree.delete(item)
        if self.last_result:
            for row in self.last_result["rows"]:
                self.findings_tree.insert("", "end", values=(
                    row["file"], row.get("candidate_location", row.get("location", "")),
                    row.get("candidate_credential", ""), row["categories"], row["status"],
                    row.get("accuracy_score", ""), row.get("ai_decision", ""),
                ))

    def _load_history(self):
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        report_dir = Path(self.output_var.get()).expanduser() / "reports"
        history_file = report_dir / "scan_history.json"
        if not history_file.is_file():
            return
        try:
            import json
            history = json.loads(history_file.read_text(encoding="utf-8"))
            for entry in history:
                self.history_tree.insert(
                    "", "end",
                    values=(entry.get("timestamp", ""), entry.get("source", ""), entry.get("processed", 0), entry.get("findings", 0), entry.get("failed", 0)),
                )
        except (OSError, ValueError):
            self.status_var.set("Could not read scan history.")

    def _open_output(self):
        path = Path(self.output_var.get()).expanduser()
        if not path.is_dir():
            messagebox.showinfo("Output not created", "Run a scan first, or choose a valid output folder.")
            return
        self._open_path(path)

    def _open_report(self):
        path = Path(self.output_var.get()).expanduser() / "reports" / "security_audit_report.csv"
        if not path.is_file():
            messagebox.showinfo("Report not created", "Run a scan first.")
            return
        self._open_path(path)

    @staticmethod
    def _open_path(path):
        try:
            if sys.platform == "win32":
                os.startfile(str(path))
            elif sys.platform == "darwin":
                os.system(f'open "{path}"')
            else:
                os.system(f'xdg-open "{path}"')
        except OSError as exc:
            messagebox.showerror("Could not open location", str(exc))


if __name__ == "__main__":
    app = AnalyzerApp()
    app.mainloop()
