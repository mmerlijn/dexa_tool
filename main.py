import tkinter as tk
from pathlib import Path

from dexa_tool.gui import DexaApp

if __name__ == "__main__":
    root = tk.Tk()
    default_cfg = Path(__file__).resolve().parent / "config.ini"
    DexaApp(root, default_cfg)
    root.mainloop()