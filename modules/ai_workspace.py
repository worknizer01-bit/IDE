"""Tkinter tab for general-purpose offline documentation tasks."""
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .document_tasks import collect_folder_text
from .offline_ai import OfflineAI, MODEL_FILENAME

PRESETS = {
    "IT documentation mind map": "Create a hierarchical mind map of the documented IT procedures. Return valid Mermaid mindmap syntax in a fenced mermaid block, followed by a concise explanation. Group by department, system, process, roles, prerequisites, steps, exceptions, and dependencies where supported by the source.",
    "Communication matrix": "Create a communication and responsibility matrix. Use columns: process/activity, initiating role, responsible team, recipient/stakeholder, communication channel, trigger/frequency, required information/evidence, escalation path, and source reference. Do not infer missing owners.",
    "SOP / procedure summary": "Create a structured SOP with purpose, scope, roles, prerequisites, numbered steps, decision points, exceptions, escalation, evidence, and review checklist. Clearly flag missing details.",
    "Process inventory": "Build an inventory of processes and sub-processes with purpose, trigger, inputs, outputs, systems, roles, dependencies, risks, and source files.",
    "Access and responsibility matrix": "Create a matrix of access request types, requester, approver, implementer, validation owner, required evidence, and revocation/expiry steps. Do not infer approvals.",
    "Custom task": "",
}


class AIWorkspace(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=18)
        self.folder = tk.StringVar()
        self.task = tk.StringVar(value="IT documentation mind map")
        self.status = tk.StringVar(value=f"Model expected at models/{MODEL_FILENAME}")
        self.progress = tk.DoubleVar(value=0)
        self._build()

    def _build(self):
        ttk.Label(self, text="Offline AI Documentation Workspace", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(self, text="Generate mind maps, communication matrices, SOPs, inventories, and other custom deliverables locally. Source files stay on this computer.").pack(anchor="w", pady=(4, 14))
        row = ttk.Frame(self); row.pack(fill="x", pady=5)
        ttk.Label(row, text="Documentation folder").pack(side="left")
        ttk.Entry(row, textvariable=self.folder).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Browse…", command=self._browse).pack(side="left")
        row2 = ttk.Frame(self); row2.pack(fill="x", pady=7)
        ttk.Label(row2, text="Task").pack(side="left")
        ttk.Combobox(row2, textvariable=self.task, values=list(PRESETS), state="readonly", width=32).pack(side="left", padx=8)
        ttk.Label(self, text="Describe the desired output / custom instructions").pack(anchor="w", pady=(10, 4))
        self.instruction = tk.Text(self, height=5, wrap="word")
        self.instruction.pack(fill="x")
        self.task.trace_add("write", self._preset_changed)
        self._preset_changed()
        buttons = ttk.Frame(self); buttons.pack(fill="x", pady=10)
        self.run_button = ttk.Button(buttons, text="Generate with Offline AI", command=self._run)
        self.run_button.pack(side="left")
        ttk.Progressbar(buttons, variable=self.progress, maximum=100).pack(side="left", fill="x", expand=True, padx=12)
        ttk.Label(self, textvariable=self.status).pack(anchor="w")
        ttk.Label(self, text="AI output (review before operational use)").pack(anchor="w", pady=(12, 4))
        self.output = tk.Text(self, wrap="word", font=("Consolas", 10))
        self.output.pack(fill="both", expand=True)

    def _preset_changed(self, *_):
        text = PRESETS.get(self.task.get(), "")
        self.instruction.delete("1.0", "end")
        self.instruction.insert("1.0", text)

    def _browse(self):
        folder = filedialog.askdirectory(title="Select IT documentation folder")
        if folder:
            self.folder.set(folder)

    def _run(self):
        folder = Path(self.folder.get()).expanduser()
        instruction = self.instruction.get("1.0", "end").strip()
        if not folder.is_dir() or not instruction:
            messagebox.showerror("Missing information", "Select a valid folder and enter task instructions.")
            return
        self.run_button.configure(state="disabled")
        self.progress.set(0)
        self.status.set("Extracting documents…")
        threading.Thread(target=self._worker, args=(folder, instruction), daemon=True).start()

    def _worker(self, folder, instruction):
        try:
            def progress(done, total, name):
                self.after(0, lambda: (self.progress.set(done * 40 / max(total, 1)), self.status.set(f"Reading {done}/{total}: {name}")))
            source, count = collect_folder_text(folder, progress=progress)
            self.after(0, lambda: self.status.set(f"Loaded {count} files. Starting local model…"))
            engine = OfflineAI()
            answer = engine.run(instruction, source)
            self.after(0, lambda: self._complete(answer, count))
        except Exception as exc:
            name = f"{type(exc).__name__}: {exc}"
            self.after(0, lambda: self._failed(name))

    def _complete(self, answer, count):
        self.output.delete("1.0", "end")
        self.output.insert("1.0", answer)
        self.progress.set(100)
        self.status.set(f"Completed offline analysis of {count} source files.")
        self.run_button.configure(state="normal")
        self._save_output(answer)

    def _failed(self, error):
        self.run_button.configure(state="normal")
        self.status.set("AI task failed.")
        messagebox.showerror("Offline AI task failed", error)

    def _save_output(self, answer):
        path = filedialog.asksaveasfilename(
            title="Save AI deliverable", defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("Text", "*.txt"), ("All files", "*.*")],
        )
        if path:
            Path(path).write_text(answer, encoding="utf-8")
            self.status.set(f"Completed. Saved: {path}")
