"""Offline workspace for IT procedure documentation tasks."""
import html
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from .document_tasks import collect_folder_text
from .offline_ai import OfflineAI, MODEL_FILENAME

PRESETS = {
    "Documentation credentials detection": "Run the credential detection workflow from the main Documentation Credentials Detection page.",
    "IT documentation mind map": "Create a hierarchical mind map of IT procedures. Return valid Mermaid mindmap syntax in a fenced mermaid block. Group departments, systems, processes, roles, prerequisites, steps, exceptions and dependencies.",
    "Communication matrix": "Create a communication and responsibility matrix with activity, initiating role, responsible team, stakeholder, channel, trigger, evidence, escalation and source reference. Do not infer owners.",
    "SOP / procedure summary": "Create a structured SOP with purpose, scope, roles, prerequisites, numbered steps, decisions, exceptions, escalation, evidence and review checklist. Flag missing details.",
    "Process inventory": "Build a process inventory with purpose, trigger, inputs, outputs, systems, roles, dependencies, risks and source files.",
    "Access and responsibility matrix": "Create an access matrix with request type, requester, approver, implementer, validator, evidence and revocation/expiry steps. Do not infer approvals.",
    "Custom task": "",
}


def interactive_html(title, body):
    safe_title, safe_body = html.escape(title), html.escape(body)
    body_json = __import__("json").dumps(safe_body)
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>""" + safe_title + """</title><style>
body{font:15px Segoe UI,Arial,sans-serif;margin:0;background:#f4f6fa;color:#1e293b}
header{position:sticky;top:0;background:#17243a;color:white;padding:18px 5%;z-index:2}
main{max-width:1100px;margin:24px auto;padding:0 20px}input{padding:10px;width:min(500px,90%);border:1px solid #cbd5e1;border-radius:6px}
article{background:white;padding:24px;border-radius:10px;box-shadow:0 2px 12px #0001;white-space:pre-wrap;line-height:1.55;overflow-wrap:anywhere}
button{padding:8px 12px;margin:8px 6px 8px 0;cursor:pointer}.muted{color:#cbd5e1;font-size:12px}
</style><header><strong>""" + safe_title + """</strong><div class="muted">Generated locally • Verify before operational use</div></header>
<main><input id="q" placeholder="Search this deliverable…"><button onclick="window.print()">Print / Save PDF</button>
<button onclick="document.getElementById('content').hidden=!document.getElementById('content').hidden">Collapse / expand</button>
<article id="content">""" + safe_body + """</article></main>
<script>const original=""" + body_json + """;
document.getElementById('q').addEventListener('input',e=>{const el=document.getElementById('content');el.innerHTML=original;const q=e.target.value.toLowerCase();el.style.outline=q?(el.textContent.toLowerCase().includes(q)?'2px solid #60a5fa':'2px solid #f59e0b'):'none';});</script></html>"""


class AIWorkspace(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=18)
        self.folder=tk.StringVar(); self.task=tk.StringVar(value="IT documentation mind map")
        self.status=tk.StringVar(value=f"Model expected at models/{MODEL_FILENAME}"); self.progress=tk.DoubleVar(value=0)
        self._build()

    def _build(self):
        ttk.Label(self,text="Offline AI Documentation Workspace",font=("Segoe UI",17,"bold")).pack(anchor="w")
        ttk.Label(self,text="Generate and review IT procedure deliverables locally. Likely credentials are masked before text reaches the local model.").pack(anchor="w",pady=(4,14))
        row=ttk.Frame(self); row.pack(fill="x",pady=5)
        ttk.Label(row,text="Documentation folder").pack(side="left")
        ttk.Entry(row,textvariable=self.folder).pack(side="left",fill="x",expand=True,padx=8)
        ttk.Button(row,text="Browse…",command=self._browse).pack(side="left")
        row2=ttk.Frame(self); row2.pack(fill="x",pady=7)
        ttk.Label(row2,text="Task").pack(side="left")
        ttk.Combobox(row2,textvariable=self.task,values=list(PRESETS),state="readonly",width=38).pack(side="left",padx=8)
        ttk.Label(self,text="Describe the desired output / custom instructions").pack(anchor="w",pady=(10,4))
        self.instruction=tk.Text(self,height=5,wrap="word"); self.instruction.pack(fill="x")
        self.task.trace_add("write",self._preset_changed); self._preset_changed()
        buttons=ttk.Frame(self); buttons.pack(fill="x",pady=10)
        self.run_button=ttk.Button(buttons,text="Generate and AI-review",command=self._run); self.run_button.pack(side="left")
        ttk.Progressbar(buttons,variable=self.progress,maximum=100).pack(side="left",fill="x",expand=True,padx=12)
        ttk.Label(self,textvariable=self.status).pack(anchor="w")
        ttk.Label(self,text="AI output and review (scores are estimates, not verified accuracy)").pack(anchor="w",pady=(12,4))
        self.output=tk.Text(self,wrap="word",font=("Consolas",10)); self.output.pack(fill="both",expand=True)

    def _preset_changed(self,*_):
        self.instruction.delete("1.0","end"); self.instruction.insert("1.0",PRESETS.get(self.task.get(),""))

    def _browse(self):
        folder=filedialog.askdirectory(title="Select IT documentation folder")
        if folder:self.folder.set(folder)

    def _run(self):
        if self.task.get()=="Documentation credentials detection":
            try:self.master.master.select(0)
            except Exception:pass
            self.status.set("Use the main Documentation Credentials Detection page to run this task."); return
        folder=Path(self.folder.get()).expanduser(); instruction=self.instruction.get("1.0","end").strip()
        if not folder.is_dir() or not instruction:
            messagebox.showerror("Missing information","Select a valid folder and enter task instructions."); return
        self.run_button.configure(state="disabled"); self.progress.set(0); self.status.set("Extracting and masking source documents…")
        threading.Thread(target=self._worker,args=(folder,instruction),daemon=True).start()

    def _worker(self,folder,instruction):
        try:
            def progress(done,total,name):
                self.after(0,lambda:(self.progress.set(done*35/max(total,1)),self.status.set(f"Reading {done}/{total}: {name}")))
            source,count=collect_folder_text(folder,progress=progress)
            self.after(0,lambda:self.status.set(f"Loaded {count} files. Generating with local AI…"))
            engine=OfflineAI()
            answer=engine.run(instruction+"\nFor every table or matrix, include an 'AI confidence score (0-100)' column and evidence-based rationale. Do not invent missing facts.",source,max_tokens=2400)
            self.after(0,lambda:self.status.set("Running independent AI reasoning and quality review…"))
            review_prompt=("Review this deliverable against the source. Give an overall confidence score 0-100 (estimate, not measured accuracy), "
                "scores for each major section/table, unsupported claims, omissions, contradictions and corrections. Be conservative.\n\nSOURCE:\n"
                +source[:12000]+"\n\nDELIVERABLE:\n"+answer[:14000])
            review=engine.run("Perform a critical quality review.",review_prompt,max_tokens=1000)
            combined=answer+"\n\n---\n## Independent AI reasoning and confidence review\n\n"+review+"\n\n> Confidence scores are model estimates, not measured accuracy or a substitute for human validation."
            self.after(0,lambda:self._complete(combined,count))
        except Exception as exc:
            msg=f"{type(exc).__name__}: {exc}"; self.after(0,lambda:self._failed(msg))

    def _complete(self,answer,count):
        self.output.delete("1.0","end"); self.output.insert("1.0",answer)
        self.progress.set(100); self.status.set(f"Completed generation and AI review for {count} source files.")
        self.run_button.configure(state="normal"); self._save_output(answer)

    def _failed(self,error):
        self.run_button.configure(state="normal"); self.status.set("AI task failed.")
        messagebox.showerror("Offline AI task failed",error)

    def _save_output(self,answer):
        path=filedialog.asksaveasfilename(title="Save AI deliverable",defaultextension=".html",
            filetypes=[("Interactive HTML webpage","*.html"),("Markdown","*.md"),("Text","*.txt")])
        if not path:return
        target=Path(path)
        if target.suffix.lower() in {".html",".htm"}:
            target.write_text(interactive_html(self.task.get(),answer),encoding="utf-8")
        else:target.write_text(answer,encoding="utf-8")
        self.status.set(f"Completed. Saved: {path}")
