from __future__ import annotations

import json
from pathlib import Path

import wx

from ui_main import MainFrameUI


class MainFrame(MainFrameUI):
    def __init__(self, layout_path: str | Path):
        super().__init__(layout_path)

    def on_preview_clicked(self, event: wx.CommandEvent) -> None:
        values = self.collect_form_values()
        preview_lines = [
            "這裡放真正的預覽或執行邏輯。",
            "",
            f"Sample ID: {values['sample_id']}",
            f"Radius: {values['radius']}",
            f"Operator: {values['operator'] or '(empty)'}",
        ]
        self.set_text_value("notes_output", "\n".join(preview_lines))

    def on_reset_clicked(self, event: wx.CommandEvent) -> None:
        for field in self.layout.get("form_fields", []):
            self.set_text_value(field["id"], field.get("default", ""))
        self.set_text_value("notes_output", "欄位已重設，按鈕功能仍然由 main_logic.py 控制。")

    def on_export_clicked(self, event: wx.CommandEvent) -> None:
        values = self.collect_form_values()
        payload = json.dumps(values, ensure_ascii=False, indent=2)
        self.set_text_value("notes_output", f"可匯出的設定:\n{payload}")
