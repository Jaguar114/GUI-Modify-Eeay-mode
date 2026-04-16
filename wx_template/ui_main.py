from __future__ import annotations

import json
from pathlib import Path

import wx


def load_layout(path: str | Path) -> dict:
    layout_path = Path(path)
    with layout_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class MainFrameUI(wx.Frame):
    def __init__(self, layout_path: str | Path):
        self.layout_path = Path(layout_path)
        self.layout = load_layout(self.layout_path)

        frame_cfg = self.layout["frame"]
        width, height = frame_cfg.get("size", [980, 640])
        super().__init__(None, title=frame_cfg.get("title", "wxPython UI"), size=(width, height))

        self.controls: dict[str, wx.Window] = {}
        self.panel = wx.Panel(self)
        self._build_ui()
        self.Centre()

    def _build_ui(self) -> None:
        content_cfg = self.layout.get("content", {})
        padding = int(content_cfg.get("padding", 16))
        row_gap = int(content_cfg.get("row_gap", 10))
        button_gap = int(content_cfg.get("button_gap", 8))

        root_sizer = wx.BoxSizer(wx.VERTICAL)

        field_box = wx.StaticBox(self.panel, label="基本欄位")
        field_sizer = wx.StaticBoxSizer(field_box, wx.VERTICAL)
        for index, field in enumerate(self.layout.get("form_fields", [])):
            row = wx.BoxSizer(wx.HORIZONTAL)

            label = wx.StaticText(self.panel, label=field["label"])
            label.SetMinSize((120, -1))
            row.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

            text_ctrl = wx.TextCtrl(self.panel, value=field.get("default", ""))
            text_ctrl.SetName(field["id"])
            row.Add(text_ctrl, 1, wx.EXPAND)
            self.controls[field["id"]] = text_ctrl

            bottom_gap = row_gap if index < len(self.layout.get("form_fields", [])) - 1 else 0
            field_sizer.Add(row, 0, wx.EXPAND | wx.BOTTOM, bottom_gap)

        button_row = wx.BoxSizer(wx.HORIZONTAL)
        for index, button_cfg in enumerate(self.layout.get("buttons", [])):
            button = wx.Button(self.panel, label=button_cfg["label"])
            button.SetName(button_cfg["id"])

            min_size = button_cfg.get("min_size")
            if min_size:
                button.SetMinSize(tuple(min_size))

            handler_name = button_cfg["handler"]
            button.Bind(wx.EVT_BUTTON, getattr(self, handler_name))
            self.controls[button_cfg["id"]] = button

            right_gap = button_gap if index < len(self.layout.get("buttons", [])) - 1 else 0
            button_row.Add(button, 0, wx.RIGHT, right_gap)

        notes_cfg = self.layout.get("notes", {})
        notes_box = wx.StaticBox(self.panel, label=notes_cfg.get("label", "輸出"))
        notes_sizer = wx.StaticBoxSizer(notes_box, wx.VERTICAL)

        notes_output = wx.TextCtrl(
            self.panel,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
        )
        notes_output.SetName(notes_cfg.get("id", "notes_output"))
        self.controls[notes_cfg.get("id", "notes_output")] = notes_output
        notes_sizer.Add(notes_output, 1, wx.EXPAND)

        root_sizer.Add(field_sizer, 0, wx.EXPAND | wx.ALL, padding)
        root_sizer.Add(button_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, padding)
        root_sizer.Add(notes_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, padding)

        self.panel.SetSizer(root_sizer)

    def collect_form_values(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for field in self.layout.get("form_fields", []):
            values[field["id"]] = self.get_text_value(field["id"])
        return values

    def get_text_value(self, control_id: str) -> str:
        control = self.controls[control_id]
        if not isinstance(control, wx.TextCtrl):
            raise TypeError(f"{control_id} is not a text control")
        return control.GetValue()

    def set_text_value(self, control_id: str, value: str) -> None:
        control = self.controls[control_id]
        if not isinstance(control, wx.TextCtrl):
            raise TypeError(f"{control_id} is not a text control")
        control.SetValue(value)

    def on_preview_clicked(self, event: wx.CommandEvent) -> None:
        event.Skip()

    def on_reset_clicked(self, event: wx.CommandEvent) -> None:
        event.Skip()

    def on_export_clicked(self, event: wx.CommandEvent) -> None:
        event.Skip()
