"""Desktop entry point for Offline AI Reporter."""
import tkinter as tk
from modules.ai_workspace import AIWorkspace

APP_TITLE = "Offline AI Reporter"


class ReporterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1180x900")
        self.minsize(960, 720)
        self.configure(bg="#f3f5f8")
        self._configure_style()
        AIWorkspace(self).pack(fill="both", expand=True)

    def _configure_style(self):
        from tkinter import ttk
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
