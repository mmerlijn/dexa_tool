import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from dexa_tool.config import load_config
from dexa_tool.pipeline import format_en_verstuur


class DexaApp:
    def __init__(self, root: tk.Tk, default_ini: Path) -> None:
        self.root = root
        self.root.title("Hologic DEXA - Format en verstuur")
        self.root.geometry("760x440")

        self.ini_var = tk.StringVar(value=str(default_ini))
        self.status_var = tk.StringVar(value="Gereed")
        self.log_queue: queue.Queue[str] = queue.Queue()
        self.result_queue: queue.Queue[tuple[int, int] | Exception] = queue.Queue()

        top = ttk.Frame(root, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="INI-bestand:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.ini_var, width=56).pack(side=tk.LEFT, padx=(6, 6), fill=tk.X, expand=True)
        ttk.Button(top, text="Kies...", command=self.kies_ini).pack(side=tk.LEFT)

        actions = ttk.Frame(root, padding=(10, 0, 10, 8))
        actions.pack(fill=tk.X)

        self.run_btn = ttk.Button(actions, text="Format en verstuur", command=self.start_verwerking)
        self.run_btn.pack(side=tk.LEFT)

        self.log_btn = ttk.Button(actions, text="Open log", command=self.open_log)
        self.log_btn.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(actions, textvariable=self.status_var).pack(side=tk.LEFT, padx=(12, 0))

        self.log_box = scrolledtext.ScrolledText(root, state=tk.DISABLED, wrap=tk.WORD, font=("Consolas", 9))
        self.log_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.root.after(100, self.poll_queues)

    def kies_ini(self) -> None:
        pad = filedialog.askopenfilename(
            title="Kies config.ini",
            filetypes=[("INI-bestanden", "*.ini"), ("Alle bestanden", "*.*")],
        )
        if pad:
            self.ini_var.set(pad)

    def start_verwerking(self) -> None:
        ini_path = Path(self.ini_var.get().strip())
        if not ini_path.exists():
            messagebox.showerror("Fout", f"INI-bestand niet gevonden:\n{ini_path}")
            return

        self.run_btn.config(state=tk.DISABLED)
        self.status_var.set("Bezig met formatteren en versturen...")

        def worker() -> None:
            try:
                self.result_queue.put(format_en_verstuur(ini_path, self.log_queue))
            except Exception as exc:
                self.result_queue.put(exc)

        threading.Thread(target=worker, daemon=True).start()

    def poll_queues(self) -> None:
        while not self.log_queue.empty():
            line = self.log_queue.get_nowait()
            self.log_box.config(state=tk.NORMAL)
            self.log_box.insert(tk.END, line + "\n")
            self.log_box.see(tk.END)
            self.log_box.config(state=tk.DISABLED)

        while not self.result_queue.empty():
            outcome = self.result_queue.get_nowait()
            self.run_btn.config(state=tk.NORMAL)
            if isinstance(outcome, Exception):
                self.status_var.set("Fout")
                messagebox.showerror("Verwerking mislukt", str(outcome))
            else:
                ok_count, err_count = outcome
                self.status_var.set(f"Klaar ({ok_count} ok, {err_count} fout)")

        self.root.after(100, self.poll_queues)

    def open_log(self) -> None:
        ini_path = Path(self.ini_var.get().strip())
        if not ini_path.exists():
            messagebox.showerror("Fout", f"INI-bestand niet gevonden:\n{ini_path}")
            return

        try:
            cfg = load_config(ini_path)
        except Exception as exc:
            messagebox.showerror("Fout", f"Kon configuratie niet lezen:\n{exc}")
            return

        log_file = cfg.log_dir / "dexa_gui.log"
        if not log_file.exists():
            messagebox.showinfo("Logbestand", f"Geen logbestand gevonden op:\n{log_file}")
            return

        subprocess.Popen(["notepad.exe", str(log_file)])