"""Offline AI Reporter: suggested reports and custom prompts, with staged context-safe reasoning."""
import html
import json
import re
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
    "IT knowledge guide & mind map": """Rewrite IT source documents into a concise, practical team knowledge guide for new joiners. This is knowledge transformation, NOT an audit or document critique.
SOURCE FIDELITY IS THE TOP PRIORITY. Work on ONE source file at a time. Keep its exact filename as the chapter source. Never combine different files into one procedure, even if topics look similar.
Write only information needed to perform or understand the documented task. Preserve the original order of steps, exact role/team names, system names, menu labels, approvals, conditions, values and exceptions. Improve grammar and clarity, but do not change meaning.
Use this compact structure only when supported: (1) Purpose — one sentence; (2) Use when — one sentence; (3) Before you start — short bullets; (4) Procedure — numbered actionable steps in source order; (5) Decision / exception — only documented branches; (6) Result — one sentence if explicit. OMIT every empty or unsupported section. Do not create generic roles, prerequisites, systems, expected outcomes, escalation paths or related-procedure sections.
Do not repeat the same instruction in multiple sections. Do not add introductions, executive summaries, conclusions, AI reasoning, confidence scores, audit findings, assumptions, recommendations, generic warnings or filler. Never invent or infer missing details. If source wording is unclear, retain the closest faithful wording and append [Clarification needed] to that exact step.
Keep separate procedures inside one source file as separate subheadings. Keep different source files as separate chapters. Cite the exact relative source path below each chapter. Exclude credential values and personal contact details. Output concise Markdown only. No chain-of-thought.""",
    "Communication matrix": "Create a communication and responsibility matrix with activity, initiating role, responsible team, stakeholder, channel, trigger, evidence, escalation and source reference. Do not infer owners or channels.",
    "SOP / procedure summary": "Create a structured SOP with purpose, scope, roles, prerequisites, numbered steps, decisions, exceptions, escalation, evidence and review checklist. Flag missing details.",
    "Process inventory": "Build a process inventory with purpose, trigger, inputs, outputs, systems, roles, dependencies, risks and source files.",
    "Access and responsibility matrix": "Create an access matrix with request type, requester, approver, implementer, validator, evidence and revocation/expiry steps. Do not infer approvals.",
    "Management overview": "Prepare an executive overview of the documented IT procedures: domains, key services, recurring workflows, dependencies, gaps, risks and recommended documentation improvements. Cite source filenames for key points.",
    "Knowledge base / FAQ": "Create a practical IT support knowledge base with topics, symptoms, documented resolution steps, prerequisites, escalation conditions and source filenames. Do not invent troubleshooting steps.",
}


def _mindmap_html(source):
    """Convert Mermaid mindmap text to nested native HTML details, with no online dependency."""
    lines = [line.rstrip() for line in source.splitlines() if line.strip() and line.strip().lower() != "mindmap"]
    root = {"label": "Mind map", "children": []}
    arrow_mode = any("->" in line for line in lines)
    if arrow_mode:
        for line in lines:
            node = root
            parts = re.split(r"\s*->\s*", line.strip().lstrip("-* "))
            for part in parts:
                part = re.sub(r"^root\s*<<root>>", "", part, flags=re.I).strip()
                if not part or part.lower() == "root":
                    continue
                part = re.sub(r"^[\w.-]+\s*:\s*", "", part).strip()
                child = next((item for item in node["children"] if item["label"] == part), None)
                if child is None:
                    child = {"label": part, "children": []}
                    node["children"].append(child)
                node = child
    else:
        stack = [(-1, root)]
        for line in lines:
            indent = len(line) - len(line.lstrip())
            label = re.sub(r"^root\s*<<root>>", "", line.strip(), flags=re.I).strip()
            if not label or label.lower() == "root":
                continue
            while len(stack) > 1 and stack[-1][0] >= indent:
                stack.pop()
            child = {"label": label.lstrip("-* ").strip(), "children": []}
            stack[-1][1]["children"].append(child)
            stack.append((indent, child))

    def render(node, depth=0):
        label = html.escape(node["label"])
        if not node["children"]:
            return '<div class="tree-leaf">' + label + '</div>'
        opened = " open" if depth < 1 else ""
        return '<details' + opened + '><summary>' + label + '</summary>' + "".join(render(c, depth + 1) for c in node["children"]) + '</details>'
    return '<section class="mindmap"><h2>Interactive mind map</h2><div class="tree">' + "".join(render(c) for c in root["children"]) + '</div></section>'


def _markdown_html(text):
    """Small safe Markdown renderer for headings, paragraphs, lists, code and mind maps."""
    def inline(value):
        value = html.escape(value)
        value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
        value = re.sub(r"\*(.+?)\*", r"<em>\1</em>", value)
        return value
    lines = text.replace("\r", "").split("\n")
    output, paragraph, list_type = [], [], None

    def flush_paragraph():
        if paragraph:
            output.append("<p>" + "<br>".join(inline(x) for x in paragraph) + "</p>")
            paragraph.clear()

    def close_list():
        nonlocal list_type
        if list_type:
            output.append("</" + list_type + ">")
            list_type = None

    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"^\s*```mermaid\b", line, re.I):
            flush_paragraph()
            close_list()
            block = []
            i += 1
            while i < len(lines) and not re.match(r"^\s*```\s*$", lines[i]):
                block.append(lines[i])
                i += 1
            output.append(_mindmap_html("\n".join(block)))
        elif re.match(r"^\s*```", line):
            flush_paragraph()
            close_list()
            block = []
            i += 1
            while i < len(lines) and not re.match(r"^\s*```\s*$", lines[i]):
                block.append(lines[i])
                i += 1
            output.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
        elif re.match(r"^#{1,4}\s+", line):
            flush_paragraph()
            close_list()
            level = len(line) - len(line.lstrip("#"))
            output.append(f"<h{level}>" + inline(re.sub(r"^#{1,4}\s+", "", line)) + f"</h{level}>")
        elif re.match(r"^\s*[-*]\s+", line):
            flush_paragraph()
            if list_type != "ul":
                close_list()
                output.append("<ul>")
                list_type = "ul"
            output.append("<li>" + inline(re.sub(r"^\s*[-*]\s+", "", line)) + "</li>")
        elif re.match(r"^\s*\d+[.)]\s+", line):
            flush_paragraph()
            if list_type != "ol":
                close_list()
                output.append("<ol>")
                list_type = "ol"
            output.append("<li>" + inline(re.sub(r"^\s*\d+[.)]\s+", "", line)) + "</li>")
        elif not line.strip():
            flush_paragraph()
            close_list()
        else:
            close_list()
            paragraph.append(line)
        i += 1
    flush_paragraph()
    close_list()
    return "\n".join(output)


def interactive_html(title, body):
    """Build a self-contained offline knowledge website with navigation and live search."""
    safe_title = html.escape(title)
    content = _markdown_html(str(body))
    # Add stable anchors to chapter headings and build a searchable navigation tree.
    heading_re = re.compile(r'<h([1-3])>(.*?)</h\1>', re.I)
    nav = []
    counts = {}
    def anchor(match):
        level, label = match.group(1), match.group(2)
        plain = re.sub(r'<[^>]+>', '', label)
        slug = re.sub(r'[^a-z0-9]+', '-', html.unescape(plain).lower()).strip('-') or 'section'
        counts[slug] = counts.get(slug, 0) + 1
        ident = slug + (f'-{counts[slug]}' if counts[slug] > 1 else '')
        nav.append((int(level), ident, plain))
        return f'<h{level} id="{ident}">{label}<a class="anchor" href="#{ident}" aria-label="Link to section">¶</a></h{level}>'
    content = heading_re.sub(anchor, content)
    nav_html = ''.join(f'<a class="nav-l{level}" href="#{ident}">{html.escape(label)}</a>' for level, ident, label in nav)
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>""" + safe_title + """</title>
<style>
:root{--ink:#182437;--muted:#64748b;--line:#dce4ee;--blue:#1769aa;--paper:#fff;--bg:#f2f5f9}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:84px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.68 "Segoe UI",Arial,sans-serif}
header{position:sticky;top:0;background:#17243a;color:#fff;padding:13px 22px;z-index:5;box-shadow:0 2px 10px #17243a22}
header strong{font-size:18px}header small{display:block;color:#cbd7e6}.layout{display:grid;grid-template-columns:270px minmax(0,1fr);gap:22px;max-width:1500px;margin:22px auto;padding:0 18px}
aside{position:sticky;top:84px;align-self:start;max-height:calc(100vh - 105px);overflow:auto;background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px}
aside h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:4px 0 12px}
aside a{display:block;color:#34506d;text-decoration:none;padding:6px 8px;border-radius:6px;font-size:13px}aside a:hover{background:#edf5fc;color:var(--blue)}.nav-l2{padding-left:18px}
main{min-width:0}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}input,button{padding:10px 13px;border:1px solid #cbd5e1;border-radius:8px;background:white;font:inherit}input{flex:1;min-width:220px}button{cursor:pointer}button:hover{border-color:var(--blue);color:var(--blue)}
.report{background:var(--paper);padding:clamp(20px,4vw,42px);border:1px solid var(--line);border-radius:12px;box-shadow:0 4px 18px #17243a0b}
h1,h2,h3{line-height:1.3;color:#17243a}h1{font-size:30px}h2{font-size:23px;border-bottom:1px solid var(--line);padding-bottom:9px;margin-top:34px}h3{font-size:18px;margin-top:24px}
p,li{max-width:90ch}li{margin:6px 0}blockquote{border-left:4px solid #8bb7dc;margin:18px 0;padding:8px 16px;background:#f5f9fd}
pre{background:#101827;color:#e5edf8;padding:16px;border-radius:8px;overflow:auto;white-space:pre-wrap}.mindmap{border:1px solid var(--line);background:#f8faff;padding:18px;border-radius:10px;margin:18px 0}
.tree details{margin:7px 0 7px 15px;border-left:2px solid #b8c9e0;padding:5px 0 5px 12px}.tree summary{cursor:pointer;font-weight:600;color:#24466e}.tree-leaf{margin:7px 0 7px 28px;padding:5px 10px;border-left:2px solid #d8e2ef}
.anchor{opacity:0;margin-left:9px;text-decoration:none;color:var(--blue)}h1:hover .anchor,h2:hover .anchor,h3:hover .anchor{opacity:1}
mark{background:#ffed9c;padding:0 2px}.hidden-by-search{display:none!important}.notice{color:var(--muted);font-size:12px}
body.dark{--ink:#e6edf7;--muted:#a8b6c8;--line:#34445a;--paper:#172438;--bg:#0e1726}body.dark h1,body.dark h2,body.dark h3{color:#e6edf7}body.dark aside,body.dark input,body.dark button{background:#172438;color:#e6edf7;border-color:#34445a}body.dark .mindmap,body.dark blockquote{background:#1c2d44}body.dark .tree summary{color:#b9d8f5}
.toolbar button{white-space:nowrap}.chapter{border:1px solid var(--line);border-radius:10px;margin:18px 0;background:var(--paper);overflow:hidden}.chapter>summary{cursor:pointer;list-style:none;padding:0 18px;background:#f4f8fc}.chapter>summary::-webkit-details-marker{display:none}.chapter>summary h2{border:0;margin:0;padding:16px 0;font-size:21px}.chapter-body{padding:0 20px 18px}.chapter[open]>summary{border-bottom:1px solid var(--line)}body.dark .chapter>summary{background:#1c2d44}.toolbar button:focus-visible,.toolbar input:focus-visible,a:focus-visible{outline:3px solid #7db8ee;outline-offset:2px}.report{font-size:15px;transition:font-size .15s}.report h2{scroll-margin-top:90px}
@media(max-width:850px){.layout{grid-template-columns:1fr}aside{position:static;max-height:230px}}
@media print{header,aside,.toolbar,.notice{display:none!important}.layout{display:block;margin:0;padding:0}.report{border:0;box-shadow:none;padding:0}body{background:white}}
</style></head><body><header><strong>""" + safe_title + """</strong><small>Offline team knowledge base • Source-separated chapters • Source fidelity required</small></header>
<div class="layout"><aside><h2>On this page</h2>""" + nav_html + """</aside><main>
<div class="toolbar"><input id="search" type="search" placeholder="Search procedures, roles, systems and steps…"><button id="expand">Expand chapters</button><button id="collapse">Collapse chapters</button><button id="fontDown" aria-label="Decrease text size">A−</button><button id="fontUp" aria-label="Increase text size">A+</button><button id="theme">Dark mode</button><button onclick="window.print()">Print / Save PDF</button></div>
<article class="report" id="report">""" + content + """</article><p class="notice">This knowledge page works offline. Search filters content; navigation jumps to chapters and sections.</p>
</main></div><script>
const search=document.getElementById('search'),report=document.getElementById('report');
/* Turn each source chapter into a real collapsible section. */
Array.from(report.querySelectorAll('h2[id]')).forEach(h=>{
  if(h.closest('.mindmap')) return;
  const details=document.createElement('details');details.className='chapter';details.open=true;
  const summary=document.createElement('summary');summary.className='chapter-title';
  const body=document.createElement('div');body.className='chapter-body';
  h.parentNode.insertBefore(details,h);details.appendChild(summary);summary.appendChild(h);details.appendChild(body);
  let node=details.nextSibling;
  while(node && !(node.nodeType===1 && /^H2$/i.test(node.tagName))){
    const next=node.nextSibling;body.appendChild(node);node=next;
  }
});
document.querySelectorAll('aside a[href^="#"]').forEach(a=>a.addEventListener('click',()=>{
  const target=document.querySelector(a.getAttribute('href'));if(target){const parent=target.closest('details.chapter');if(parent)parent.open=true;}
}));
const searchable=()=>Array.from(report.querySelectorAll('h1,h2,h3,p,li,summary,.tree-leaf'));
search.addEventListener('input',()=>{const q=search.value.trim().toLowerCase();searchable().forEach(el=>{el.classList.toggle('hidden-by-search',!!q&&!el.textContent.toLowerCase().includes(q));});report.querySelectorAll('details').forEach(d=>{if(q&&d.textContent.toLowerCase().includes(q))d.open=true;});});
document.getElementById('expand').onclick=()=>report.querySelectorAll('details').forEach(x=>x.open=true);
document.getElementById('collapse').onclick=()=>report.querySelectorAll('details').forEach(x=>x.open=false);
let fontSize=15;document.getElementById('fontUp').onclick=()=>{fontSize=Math.min(21,fontSize+1);report.style.fontSize=fontSize+'px';};
document.getElementById('fontDown').onclick=()=>{fontSize=Math.max(12,fontSize-1);report.style.fontSize=fontSize+'px';};
document.getElementById('theme').onclick=e=>{document.body.classList.toggle('dark');e.currentTarget.textContent=document.body.classList.contains('dark')?'Light mode':'Dark mode';};

</script></body></html>"""


class AIWorkspace(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=18)
        self.folder = tk.StringVar()
        self.output_folder = tk.StringVar(value=str(Path.home() / "Offline AI Reporter Output"))
        self.output_format = tk.StringVar(value="Interactive HTML webpage")
        self.selected_report = tk.StringVar(value="IT knowledge guide & mind map")
        self.status = tk.StringVar(value=f"Offline model: models/{MODEL_FILENAME} • Ready")
        self.progress = tk.DoubleVar(value=0)
        self.stop_event = threading.Event()
        self.worker_thread = None
        self._build()

    def _build(self):
        ttk.Label(self, text="Offline AI Reporter", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(self, text="Turn your team’s IT procedures into clear, searchable knowledge guides, alongside matrices, SOPs, mind maps and custom AI deliverables. Source content is processed locally; likely secrets are masked before AI processing.", wraplength=1050).pack(anchor="w", pady=(4, 12))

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

        custom = ttk.LabelFrame(self, text="Custom AI task — your own prompt and deliverable", padding=10)
        custom.pack(fill="x", expand=False, pady=(0, 8))
        ttk.Label(custom, text="Describe exactly what you want the offline AI to create (e.g. an HTML dashboard, checklist, matrix, mind map, or another deliverable). This is independent of the suggested reports above.").pack(anchor="w")
        self.custom_instruction = tk.Text(custom, height=6, wrap="word")
        self.custom_instruction.pack(fill="x", expand=False, pady=(6, 6))
        self.custom_instruction.insert("1.0", "Describe your custom deliverable, intended audience, required sections, and preferred structure…")
        self.custom_run_button = ttk.Button(custom, text="Generate custom AI task", command=lambda: self._run("custom"))
        self.custom_run_button.pack(anchor="w")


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

        ttk.Label(self, text="Generated knowledge guide / report", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 4))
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
        self.output.insert("end", "Preparing local document extraction…\n")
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
        knowledge_guides = []
        knowledge_mode = title == "IT knowledge guide & mind map"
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
                file_summaries = []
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
                    file_summaries.append(f"SOURCE: {relative} (part {part_no})\n{summary}")
                    file_had_summary = True
                    self._append_output(f"\n\n### Evidence captured: {relative} — segment {part_no}/{len(pieces)}\n{summary}\n")
                if file_had_summary:
                    processed_files += 1
                if file_had_summary and knowledge_mode:
                    while len(file_summaries) > 4:
                        reduced = []
                        for start_index in range(0, len(file_summaries), 4):
                            reduced.append(engine.run(
                                "Combine excerpts from ONE source document into a faithful outline. Preserve order, roles, systems, decisions and steps. Do not add audit commentary.",
                                "\n\n".join(file_summaries[start_index:start_index + 4]), max_tokens=500
                            ))
                        file_summaries = reduced
                    guide = engine.run(
                        "Rewrite this ONE source file as a concise, practical instruction for a new team member. Maximum 350 words unless the source genuinely requires more. Preserve the source's actual step order, exact roles, systems, labels, approvals, conditions and exceptions. Keep separate procedures within this file separate. Include only actionable source-supported details. Use at most: one-sentence purpose; numbered steps; documented decision/exception branches; one-sentence result if explicit. Omit unsupported or empty sections. Remove repeated wording, filler, generic introductions and conclusions. Do not add roles, prerequisites, systems, steps, explanations, assumptions, recommendations or audit commentary. Never guess. Mark unclear source wording [Clarification needed]. Keep the exact source filename in the chapter heading.",
                        "\n\n".join(file_summaries), max_tokens=720
                    )
                    knowledge_guides.append("## " + Path(relative).stem + "\n\n**Source file:** `" + relative + "`\n\n" + guide)
                    self._append_output("\n\n### Knowledge chapter created: " + relative + "\n" + guide + "\n")
                if was_stopped:
                    break

            if not summaries:
                raise ValueError("No document evidence was processed, so there is nothing to finalize.")
            was_stopped = was_stopped or self.stop_event.is_set()
            if knowledge_mode:
                self._set_progress(86, "Assembling source-separated team knowledge chapters…")
                combined = "# Team IT Knowledge Guide\n\n" + "\n\n---\n\n".join(knowledge_guides)
                combined += "\n\n## Source coverage\n\nEach chapter is transformed independently from its named source document. Sections are included only when supported by that source."
                if was_stopped:
                    combined += "\n\n> Partial guide: processing was stopped early; only completed source documents are included."
                if errors:
                    combined += "\n\n## Files not included\n\n" + "\n".join("- " + x for x in errors[:100])
                combined = re.sub(r"<think>.*?</think>", "", combined, flags=re.I | re.S).strip()
                self.after(0, lambda result=combined, count=processed_files, issue_count=len(errors), stopped=was_stopped:
                           self._complete(result, count, issue_count, title, stopped))
                return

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
            combined = re.sub(r"<think>.*?</think>", "", combined, flags=re.I | re.S).strip()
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
            messagebox.showerror("Output folder unavailable", f"Cannot create or access the selected output folder:\n{exc}")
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
