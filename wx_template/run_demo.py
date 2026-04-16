from __future__ import annotations

from pathlib import Path

import wx

from main_logic import MainFrame


def main() -> None:
    app = wx.App(False)
    layout_path = Path(__file__).with_name("layout.json")
    frame = MainFrame(layout_path)
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
