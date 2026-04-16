from __future__ import annotations

import tkinter as tk

from gui_workbench import WorkbenchShell
from projects import ADAPTERS


def main() -> None:
    root = tk.Tk()
    WorkbenchShell(root, ADAPTERS)
    root.mainloop()


if __name__ == "__main__":
    main()

