"""Desktop entry point for Offline AI Reporter with a scrollable workspace."""
import tkinter as tk
from tkinter import ttk
from modules.ai_workspace import AIWorkspace

APP_TITLE = "Offline AI Reporter"


class ReporterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1180x900")
        self.minsize(960, 650)
        self.configure(bg="#f3f5f8")
        self._configure_style()
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0, background="#f3f5f8")
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        content = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))
        AIWorkspace(content).pack(fill="both", expand=True)

    def _configure_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f3f5f8")
        style.configure("TLabelframe", background="#f3f5f8")
        style.configure("TLabelframe.Label", background="#f3f5f8", foreground="#17243a", font=("Segoe UI", 10, "bold"))
        style.configure("TLabel", background="#f3f5f8", foreground="#263244", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(10, 7))
        style.configure("TProgressbar", thickness=13)
        style.configure("TEntry", padding=5)


if __name__ == "__main__":
    ReporterApp().mainloop()
