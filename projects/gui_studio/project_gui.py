from __future__ import annotations

import copy
import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from gui_workbench.adapter import AdapterDescriptor
from projects.gui_studio.studio_export import export_project_bundle
from projects.gui_studio.studio_rules import RULE_GUIDELINES, summarize_results, validate_project
from projects.gui_studio.studio_schema import (
    CONTROL_LIBRARY,
    DEFAULT_PROJECT_PATH,
    add_control,
    add_section,
    clone_default_project,
    duplicate_selected,
    find_control,
    find_section,
    load_project,
    next_identifier,
    project_display_name,
    remove_selected,
    save_project,
)


GUI_STUDIO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAVE_DIR = GUI_STUDIO_ROOT / "outputs" / "gui_studio"
ICON_ASSET_DIR = Path(__file__).resolve().parent / "assets" / "icons"


class HoverTip:
    def __init__(self, widget: tk.Widget, text: str):
        self.widget = widget
        self.text = text
        self.tip_window: tk.Toplevel | None = None
        widget.bind("<Enter>", self.show_tip, add="+")
        widget.bind("<Leave>", self.hide_tip, add="+")
        widget.bind("<ButtonPress>", self.hide_tip, add="+")

    def show_tip(self, _event: tk.Event | None = None) -> None:
        if self.tip_window is not None or not self.text:
            return
        x = self.widget.winfo_rootx() + 14
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        self.tip_window = tk.Toplevel(self.widget)
        self.tip_window.wm_overrideredirect(True)
        self.tip_window.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            self.tip_window,
            text=self.text,
            bg="#162032",
            fg="#ffffff",
            relief="solid",
            bd=1,
            padx=8,
            pady=5,
            font=("Segoe UI", 9),
        )
        label.pack()

    def hide_tip(self, _event: tk.Event | None = None) -> None:
        if self.tip_window is not None:
            self.tip_window.destroy()
            self.tip_window = None


class GuiStudioAdapter:
    def __init__(self) -> None:
        self.descriptor = AdapterDescriptor(
            key="gui_studio",
            title="GUI Studio",
            summary="Visual editor for compact internal tools with live laptop-safe validation and clean export separation.",
        )

    def build(self, parent: ttk.Frame) -> ttk.Frame:
        return GuiStudioWorkbench(parent)


class GuiStudioWorkbench(ttk.Frame):
    CANVAS_WIDTH = 760
    CANVAS_HEIGHT = 520
    MAX_HISTORY = 80

    def __init__(self, parent: ttk.Frame):
        super().__init__(parent, padding=8)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.project = clone_default_project()
        self.project_path: Path | None = None
        self.selected_kind: str | None = None
        self.selected_id: str | None = None
        self.scale = 1.0
        self.canvas_origin = (20, 20)
        self.canvas_lookup: dict[int, tuple[str, str]] = {}
        self.drag_state: dict[str, object] | None = None
        self.validation_results = validate_project(self.project)
        self.icon_images: dict[tuple[str, int], tk.PhotoImage] = {}
        self.hover_tips: list[HoverTip] = []
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self.design_clipboard: dict | None = None

        self.project_path_var = tk.StringVar(value=str(DEFAULT_PROJECT_PATH))
        self.project_name_var = tk.StringVar()
        self.window_title_var = tk.StringVar()
        self.window_width_var = tk.StringVar()
        self.window_height_var = tk.StringVar()
        self.header_title_var = tk.StringVar()
        self.header_subtitle_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")
        self.summary_var = tk.StringVar()
        self.selection_kind_var = tk.StringVar(value="none")
        self.selection_id_var = tk.StringVar(value="")
        self.selection_text_var = tk.StringVar(value="")
        self.selection_parent_var = tk.StringVar(value="")
        self.selection_action_var = tk.StringVar(value="")
        self.selection_role_var = tk.StringVar(value="")
        self.selection_x_var = tk.StringVar(value="0")
        self.selection_y_var = tk.StringVar(value="0")
        self.selection_w_var = tk.StringVar(value="100")
        self.selection_h_var = tk.StringVar(value="32")

        self._load_icons()
        self._build_ui()
        self._bind_shortcuts()
        self._load_project_into_vars()
        self._refresh_everything()

    def _build_ui(self) -> None:
        header_bar = ttk.Frame(self, style="Card.TFrame", padding=(12, 8))
        header_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header_bar.columnconfigure(0, weight=1)
        header_bar.columnconfigure(1, weight=0)

        title_row = ttk.Frame(header_bar, style="Card.TFrame")
        title_row.grid(row=0, column=0, sticky="w")
        ttk.Label(title_row, text="GUI Studio", style="SectionTitle.TLabel").pack(side="left")
        ttk.Label(
            title_row,
            text="Compact internal GUI editor with live validation and safe export boundaries.",
            style="ShellMeta.TLabel",
        ).pack(side="left", padx=(12, 0))

        summary_card = ttk.Frame(header_bar, style="InfoCard.TFrame", padding=(10, 6))
        summary_card.grid(row=0, column=1, sticky="e")
        ttk.Label(summary_card, text="Self-check", style="InfoTitle.TLabel").pack(side="left")
        ttk.Label(summary_card, textvariable=self.summary_var, style="InfoValue.TLabel").pack(side="left", padx=(8, 0))

        body = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        body.grid(row=1, column=0, sticky="nsew")

        left, left_content, left_canvas = self._create_scrollable_side(body, padding=(0, 0, 8, 0))
        center = ttk.Frame(body, style="Surface.TFrame", padding=(0, 0, 8, 0))
        right, right_content, right_canvas = self._create_scrollable_side(body)
        body.add(left, weight=25)
        body.add(center, weight=45)
        body.add(right, weight=30)

        self._build_left_panel(left_content)
        self._build_center_panel(center)
        self._build_right_panel(right_content)
        self._bind_scrollable_descendants(left_content, left_canvas)
        self._bind_scrollable_descendants(right_content, right_canvas)

    def _create_scrollable_side(
        self,
        parent: ttk.Panedwindow,
        *,
        padding: tuple[int, int, int, int] = (0, 0, 0, 0),
    ) -> tuple[ttk.Frame, ttk.Frame, tk.Canvas]:
        outer = ttk.Frame(parent, style="Surface.TFrame", padding=padding)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        canvas = tk.Canvas(
            outer,
            background="#eef3f9",
            highlightthickness=0,
            borderwidth=0,
            relief="flat",
        )
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        content = ttk.Frame(canvas, style="Surface.TFrame")
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")

        def sync_scrollregion(_event: tk.Event | None = None) -> None:
            bbox = canvas.bbox("all")
            if bbox is not None:
                canvas.configure(scrollregion=bbox)

        def sync_window_width(event: tk.Event) -> None:
            canvas.itemconfigure(window_id, width=event.width)

        content.bind("<Configure>", sync_scrollregion, add="+")
        canvas.bind("<Configure>", sync_window_width, add="+")
        return outer, content, canvas

    def _bind_scrollable_descendants(self, widget: tk.Widget, canvas: tk.Canvas) -> None:
        widget.bind("<MouseWheel>", lambda event, target=canvas: self._on_scrollable_mousewheel(event, target), add="+")
        widget.bind("<Button-4>", lambda event, target=canvas: self._on_scrollable_mousewheel(event, target), add="+")
        widget.bind("<Button-5>", lambda event, target=canvas: self._on_scrollable_mousewheel(event, target), add="+")
        for child in widget.winfo_children():
            self._bind_scrollable_descendants(child, canvas)

    def _pointer_inside_widget(self, widget: tk.Widget) -> bool:
        try:
            pointer_x, pointer_y = widget.winfo_pointerxy()
            left = widget.winfo_rootx()
            top = widget.winfo_rooty()
            right = left + widget.winfo_width()
            bottom = top + widget.winfo_height()
            return left <= pointer_x < right and top <= pointer_y < bottom
        except tk.TclError:
            return False

    def _on_scrollable_mousewheel(self, event: tk.Event, canvas: tk.Canvas) -> str | None:
        if not self._pointer_inside_widget(canvas):
            return None

        delta = getattr(event, "delta", 0)
        if delta:
            units = -1 if delta > 0 else 1
        else:
            event_num = getattr(event, "num", None)
            if event_num == 4:
                units = -1
            elif event_num == 5:
                units = 1
            else:
                return None

        canvas.yview_scroll(units, "units")
        return "break"

    def _load_icons(self) -> None:
        for size in (24, 32):
            size_dir = ICON_ASSET_DIR / str(size)
            if not size_dir.exists():
                continue
            for image_path in size_dir.glob("*.png"):
                self.icon_images[(image_path.stem, size)] = tk.PhotoImage(file=str(image_path))

    def _get_icon(self, icon_key: str, size: int) -> tk.PhotoImage | None:
        return self.icon_images.get((icon_key, size))

    def _attach_tooltip(self, widget: tk.Widget, text: str) -> None:
        self.hover_tips.append(HoverTip(widget, text))

    def _bind_shortcuts(self) -> None:
        top = self.winfo_toplevel()
        top.bind("<Control-c>", self._on_copy_shortcut)
        top.bind("<Control-v>", self._on_paste_shortcut)
        top.bind("<Control-d>", self._on_duplicate_shortcut)
        top.bind("<Control-z>", self._on_undo_shortcut)
        top.bind("<Control-y>", self._on_redo_shortcut)
        top.bind("<Control-Shift-Z>", self._on_redo_shortcut)
        top.bind("<Delete>", self._on_delete_shortcut)
        top.bind("<Left>", lambda event: self._on_nudge_shortcut(event, -8, 0))
        top.bind("<Right>", lambda event: self._on_nudge_shortcut(event, 8, 0))
        top.bind("<Up>", lambda event: self._on_nudge_shortcut(event, 0, -8))
        top.bind("<Down>", lambda event: self._on_nudge_shortcut(event, 0, 8))
        top.bind("<Shift-Left>", lambda event: self._on_nudge_shortcut(event, -24, 0))
        top.bind("<Shift-Right>", lambda event: self._on_nudge_shortcut(event, 24, 0))
        top.bind("<Shift-Up>", lambda event: self._on_nudge_shortcut(event, 0, -24))
        top.bind("<Shift-Down>", lambda event: self._on_nudge_shortcut(event, 0, 24))
        top.bind("<Control-Left>", lambda event: self._on_resize_shortcut(event, -16, 0))
        top.bind("<Control-Right>", lambda event: self._on_resize_shortcut(event, 16, 0))
        top.bind("<Control-Up>", lambda event: self._on_resize_shortcut(event, 0, -12))
        top.bind("<Control-Down>", lambda event: self._on_resize_shortcut(event, 0, 12))
        top.bind("<Control-s>", self._on_save_shortcut)
        top.bind("<Control-o>", self._on_open_shortcut)
        top.bind("<Control-comma>", self._on_project_settings_shortcut)
        top.bind("<F5>", self._on_preview_shortcut)
        top.bind("<Control-e>", self._on_export_shortcut)

    def _focus_is_text_input(self, event: tk.Event | None = None) -> bool:
        widget = event.widget if event is not None else self.focus_get()
        if widget is None:
            return False
        try:
            widget_class = widget.winfo_class()
        except tk.TclError:
            return False
        return widget_class in {"Entry", "TEntry", "Text", "Spinbox", "TCombobox", "Combobox"}

    def _focus_is_dialog(self, event: tk.Event | None = None) -> bool:
        widget = event.widget if event is not None else self.focus_get()
        if widget is None:
            return False
        try:
            return widget.winfo_toplevel() is not self.winfo_toplevel()
        except tk.TclError:
            return False

    def _focus_is_preview_canvas(self, event: tk.Event | None = None) -> bool:
        widget = event.widget if event is not None else self.focus_get()
        return widget is self.preview_canvas

    def _capture_state(self) -> dict:
        return {
            "project": copy.deepcopy(self.project),
            "project_path": str(self.project_path) if self.project_path is not None else None,
            "selected_kind": self.selected_kind,
            "selected_id": self.selected_id,
        }

    def _push_history(self, stack: list[dict], snapshot: dict) -> None:
        stack.append(snapshot)
        if len(stack) > self.MAX_HISTORY:
            del stack[0]

    def _remember_for_undo(self) -> dict:
        return self._capture_state()

    def _commit_undo_snapshot(self, snapshot: dict) -> None:
        self._push_history(self.undo_stack, snapshot)
        self.redo_stack.clear()

    def _restore_state(self, snapshot: dict, status_message: str) -> None:
        self.project = copy.deepcopy(snapshot["project"])
        path_value = snapshot.get("project_path")
        self.project_path = Path(path_value) if path_value else None
        self.project_path_var.set(path_value or str(DEFAULT_PROJECT_PATH))
        self.selected_kind = snapshot.get("selected_kind")
        self.selected_id = snapshot.get("selected_id")
        self._load_project_into_vars()
        self._refresh_everything()
        self.status_var.set(status_message)

    def _selection_exists(self) -> bool:
        if self.selected_kind == "section":
            return find_section(self.project, self.selected_id or "") is not None
        if self.selected_kind == "control":
            return find_control(self.project, self.selected_id or "") is not None
        return False

    def _selected_control(self) -> dict | None:
        if self.selected_kind != "control":
            return None
        return find_control(self.project, self.selected_id or "")

    def _selected_section(self) -> dict | None:
        if self.selected_kind == "section":
            return find_section(self.project, self.selected_id or "")
        control = self._selected_control()
        if control is not None:
            return find_section(self.project, control["section_id"])
        return None

    def _copy_selection_payload(self) -> dict | None:
        if self.selected_kind == "section":
            section = find_section(self.project, self.selected_id or "")
            if section is None:
                return None
            controls = [
                copy.deepcopy(control)
                for control in self.project.get("controls", [])
                if control["section_id"] == section["id"]
            ]
            return {"kind": "section", "section": copy.deepcopy(section), "controls": controls}
        if self.selected_kind == "control":
            control = find_control(self.project, self.selected_id or "")
            if control is None:
                return None
            return {"kind": "control", "control": copy.deepcopy(control)}
        return None

    def _on_copy_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.copy_selected_item()
        return "break"

    def _on_paste_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.paste_copied_item()
        return "break"

    def _on_duplicate_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.duplicate_selected_item()
        return "break"

    def _on_delete_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.delete_selected_item()
        return "break"

    def _on_undo_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.undo_last_edit()
        return "break"

    def _on_redo_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event):
            return None
        self.redo_last_edit()
        return "break"

    def _on_nudge_shortcut(self, event: tk.Event, dx: int, dy: int) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event) or not self._focus_is_preview_canvas(event):
            return None
        self.nudge_selected(dx, dy)
        return "break"

    def _on_resize_shortcut(self, event: tk.Event, dw: int, dh: int) -> str | None:
        if self._focus_is_text_input(event) or self._focus_is_dialog(event) or not self._focus_is_preview_canvas(event):
            return None
        self.resize_selected(dw, dh)
        return "break"

    def _on_save_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_dialog(event):
            return None
        self.save_project_file()
        return "break"

    def _on_open_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_dialog(event):
            return None
        self.load_project_file()
        return "break"

    def _on_project_settings_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_dialog(event):
            return None
        self.open_project_settings_dialog()
        return "break"

    def _on_preview_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_dialog(event):
            return None
        self.open_live_preview()
        return "break"

    def _on_export_shortcut(self, event: tk.Event) -> str | None:
        if self._focus_is_dialog(event):
            return None
        self.export_bundle()
        return "break"

    def _create_icon_tile(
        self,
        parent: ttk.Frame,
        *,
        icon_key: str,
        label: str,
        tooltip: str,
        command,
        row: int,
        column: int,
    ) -> None:
        image = self._get_icon(icon_key, 32)
        button = ttk.Button(
            parent,
            text=label,
            command=command,
            style="IconTile.TButton",
            compound="top",
            image=image,
        )
        button.grid(row=row, column=column, sticky="nsew", padx=(0 if column == 0 else 6), pady=6)
        self._attach_tooltip(button, tooltip)

    def _create_toolbar_icon(
        self,
        parent: ttk.Frame,
        *,
        icon_key: str,
        tooltip: str,
        command,
        side: str = "left",
        padx: tuple[int, int] = (0, 4),
    ) -> None:
        image = self._get_icon(icon_key, 24)
        button = ttk.Button(parent, image=image, command=command, style="IconTool.TButton")
        button.pack(side=side, padx=padx)
        self._attach_tooltip(button, tooltip)

    def _build_left_panel(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)

        library_card = ttk.LabelFrame(parent, text="Library", padding=12)
        library_card.grid(row=0, column=0, sticky="ew")
        library_card.columnconfigure(0, weight=1)
        library_card.columnconfigure(1, weight=1)
        ttk.Label(
            library_card,
            text="Click icons to add new building blocks.",
            style="Subtle.TLabel",
            wraplength=250,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        library_specs = [
            ("add_section", "Section", "Add Section", self.add_section_item),
            ("add_label", "Label", "Add Label", lambda: self.add_control_item("label")),
            ("add_entry", "Entry", "Add Entry", lambda: self.add_control_item("entry")),
            ("add_button", "Button", "Add Button", lambda: self.add_control_item("button")),
            ("add_combobox", "Combo", "Add Combobox", lambda: self.add_control_item("combobox")),
            ("add_textbox", "Textbox", "Add Textbox", lambda: self.add_control_item("textbox")),
            ("add_table", "Table", "Add Table", lambda: self.add_control_item("table")),
        ]
        for index, (icon_key, label, tooltip, command) in enumerate(library_specs):
            row = 1 + index // 2
            column = index % 2
            self._create_icon_tile(
                library_card,
                icon_key=icon_key,
                label=label,
                tooltip=tooltip,
                command=command,
                row=row,
                column=column,
            )

        structure_card = ttk.LabelFrame(parent, text="Structure", padding=12)
        structure_card.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        structure_card.columnconfigure(0, weight=1)
        structure_card.rowconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        self.structure_tree = ttk.Treeview(structure_card, show="tree")
        self.structure_tree.grid(row=0, column=0, sticky="nsew")
        self.structure_tree.bind("<<TreeviewSelect>>", self.on_tree_select)

        tree_actions = ttk.Frame(structure_card, style="Card.TFrame")
        tree_actions.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(tree_actions, text="Duplicate", command=self.duplicate_selected_item, style="Secondary.TButton").pack(side="left")
        ttk.Button(tree_actions, text="Delete", command=self.delete_selected_item, style="Danger.TButton").pack(side="left", padx=6)

    def _build_center_panel(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(parent, style="Card.TFrame", padding=10)
        toolbar.grid(row=0, column=0, sticky="ew")
        ttk.Label(toolbar, text="Canvas tools", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(toolbar, text="Move", style="Muted.TLabel").pack(side="left", padx=(12, 6))
        self._create_toolbar_icon(toolbar, icon_key="nudge_left", tooltip="Nudge Left", command=lambda: self.nudge_selected(-8, 0))
        self._create_toolbar_icon(toolbar, icon_key="nudge_up", tooltip="Nudge Up", command=lambda: self.nudge_selected(0, -8))
        self._create_toolbar_icon(toolbar, icon_key="nudge_down", tooltip="Nudge Down", command=lambda: self.nudge_selected(0, 8))
        self._create_toolbar_icon(toolbar, icon_key="nudge_right", tooltip="Nudge Right", command=lambda: self.nudge_selected(8, 0))

        ttk.Label(toolbar, text="Size", style="Muted.TLabel").pack(side="left", padx=(16, 6))
        self._create_toolbar_icon(toolbar, icon_key="resize_w_plus", tooltip="Increase Width", command=lambda: self.resize_selected(16, 0))
        self._create_toolbar_icon(toolbar, icon_key="resize_w_minus", tooltip="Decrease Width", command=lambda: self.resize_selected(-16, 0))
        self._create_toolbar_icon(toolbar, icon_key="resize_h_plus", tooltip="Increase Height", command=lambda: self.resize_selected(0, 12))
        self._create_toolbar_icon(toolbar, icon_key="resize_h_minus", tooltip="Decrease Height", command=lambda: self.resize_selected(0, -12))

        ttk.Label(toolbar, text="Preview", style="Muted.TLabel").pack(side="right", padx=(0, 6))
        self._create_toolbar_icon(
            toolbar,
            icon_key="open_preview",
            tooltip="Open Preview",
            command=self.open_live_preview,
            side="right",
            padx=(4, 0),
        )

        preview_card = ttk.LabelFrame(parent, text="Scaled Preview", padding=12)
        preview_card.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        preview_card.columnconfigure(0, weight=1)
        preview_card.rowconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            preview_card,
            width=self.CANVAS_WIDTH,
            height=self.CANVAS_HEIGHT,
            background="#edf2fb",
            highlightthickness=0,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_canvas.bind("<Button-1>", self.on_canvas_down)
        self.preview_canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.preview_canvas.bind("<ButtonRelease-1>", self.on_canvas_up)

        preview_meta = ttk.Frame(parent, style="Card.TFrame", padding=(10, 8))
        preview_meta.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        preview_meta.columnconfigure(1, weight=1)
        ttk.Label(preview_meta, text="Project file", style="Muted.TLabel").grid(row=0, column=0, sticky="nw", padx=(0, 10))
        ttk.Label(preview_meta, textvariable=self.project_path_var, style="Subtle.TLabel", wraplength=680).grid(row=0, column=1, sticky="w")

    def _build_right_panel(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        parent.rowconfigure(2, weight=1)

        selection_card = ttk.LabelFrame(parent, text="Selection", padding=12)
        selection_card.grid(row=0, column=0, sticky="ew")
        selection_card.columnconfigure(1, weight=1)

        self._labeled_entry(selection_card, "Kind", self.selection_kind_var, 0, state="readonly")
        self._labeled_entry(selection_card, "ID", self.selection_id_var, 1)
        self._labeled_entry(selection_card, "Text / Title", self.selection_text_var, 2)
        self._labeled_entry(selection_card, "Parent", self.selection_parent_var, 3)
        self._labeled_entry(selection_card, "Role", self.selection_role_var, 4)
        self._labeled_entry(selection_card, "Action", self.selection_action_var, 5)
        self._labeled_entry(selection_card, "X", self.selection_x_var, 6, width=10)
        self._labeled_entry(selection_card, "Y", self.selection_y_var, 7, width=10)
        self._labeled_entry(selection_card, "W", self.selection_w_var, 8, width=10)
        self._labeled_entry(selection_card, "H", self.selection_h_var, 9, width=10)

        selection_actions = ttk.Frame(selection_card, style="Card.TFrame")
        selection_actions.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(selection_actions, text="Apply Selection", command=self.apply_selection_changes).pack(side="left")
        ttk.Button(selection_actions, text="Center In Parent", command=self.center_selected_in_parent, style="Secondary.TButton").pack(side="left", padx=6)

        rules_card = ttk.LabelFrame(parent, text="Rules & Audit", padding=12)
        rules_card.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        rules_card.columnconfigure(0, weight=1)
        rules_card.rowconfigure(1, weight=1)
        ttk.Label(
            rules_card,
            text="The studio keeps checking these rules after every meaningful change.",
            style="Subtle.TLabel",
            wraplength=280,
        ).grid(row=0, column=0, sticky="w")

        self.rule_list = tk.Listbox(rules_card, height=12, activestyle="none", borderwidth=0, highlightthickness=0)
        self.rule_list.grid(row=1, column=0, sticky="nsew", pady=(10, 0))

        export_card = ttk.LabelFrame(parent, text="Export", padding=12)
        export_card.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        export_card.columnconfigure(0, weight=1)
        ttk.Label(
            export_card,
            text="Export writes a safe split between generated UI and manual logic.",
            style="Subtle.TLabel",
            wraplength=280,
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(export_card, text="Export Bundle", command=self.export_bundle).grid(row=1, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(export_card, text="Copy Project JSON", command=self.copy_project_json, style="Secondary.TButton").grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(export_card, textvariable=self.status_var, style="Muted.TLabel", wraplength=280).grid(row=3, column=0, sticky="w", pady=(10, 0))

    def _labeled_entry(
        self,
        parent: ttk.Frame,
        text: str,
        variable: tk.StringVar,
        row: int,
        *,
        width: int = 24,
        state: str = "normal",
    ) -> None:
        ttk.Label(parent, text=text, style="Muted.TLabel").grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
        entry = ttk.Entry(parent, textvariable=variable, width=width, state=state)
        entry.grid(row=row, column=1, sticky="ew", pady=3)

    def _load_project_into_vars(self) -> None:
        cfg = self.project["project"]
        header = self.project["header"]
        self.project_name_var.set(cfg["name"])
        self.window_title_var.set(cfg["window_title"])
        self.window_width_var.set(str(cfg["window_width"]))
        self.window_height_var.set(str(cfg["window_height"]))
        self.header_title_var.set(header["title"])
        self.header_subtitle_var.set(header["subtitle"])

    def _refresh_everything(self) -> None:
        self._refresh_tree()
        self.render_preview()
        self.run_validation()
        self.sync_selection_fields()

    def _refresh_tree(self) -> None:
        self.structure_tree.delete(*self.structure_tree.get_children())
        for section in self.project.get("sections", []):
            section_iid = f"section::{section['id']}"
            self.structure_tree.insert("", "end", iid=section_iid, text=f"Section  {section['title']}")
            for control in self.project.get("controls", []):
                if control["section_id"] == section["id"]:
                    control_iid = f"control::{control['id']}"
                    self.structure_tree.insert(section_iid, "end", iid=control_iid, text=f"{control['type']}  {control['id']}")

        if self.selected_kind and self.selected_id:
            iid = f"{self.selected_kind}::{self.selected_id}"
            if self.structure_tree.exists(iid):
                self.structure_tree.selection_set(iid)

    def run_validation(self) -> None:
        self.validation_results = validate_project(self.project)
        passes, warnings, errors = summarize_results(self.validation_results)
        self.summary_var.set(f"{passes} pass / {warnings} warning / {errors} error")

        self.rule_list.delete(0, tk.END)
        for rule in RULE_GUIDELINES:
            self.rule_list.insert(tk.END, f"Rule: {rule['title']}")
            self.rule_list.insert(tk.END, f"  {rule['detail']}")

        for result in self.validation_results:
            self.rule_list.insert(tk.END, f"[{result.severity.upper()}] {result.title}")
            self.rule_list.insert(tk.END, f"  {result.detail}")

    def render_preview(self) -> None:
        canvas = self.preview_canvas
        canvas.delete("all")
        self.canvas_lookup.clear()

        project_cfg = self.project["project"]
        window_w = int(project_cfg["window_width"])
        window_h = int(project_cfg["window_height"])
        scale_x = (self.CANVAS_WIDTH - 40) / max(window_w, 1)
        scale_y = (self.CANVAS_HEIGHT - 40) / max(window_h, 1)
        self.scale = min(scale_x, scale_y)
        draw_w = int(window_w * self.scale)
        draw_h = int(window_h * self.scale)
        origin_x = (self.CANVAS_WIDTH - draw_w) // 2
        origin_y = (self.CANVAS_HEIGHT - draw_h) // 2
        self.canvas_origin = (origin_x, origin_y)

        for grid in range(0, draw_w, max(8, int(16 * self.scale))):
            canvas.create_line(origin_x + grid, origin_y, origin_x + grid, origin_y + draw_h, fill="#dde4ef")
        for grid in range(0, draw_h, max(8, int(16 * self.scale))):
            canvas.create_line(origin_x, origin_y + grid, origin_x + draw_w, origin_y + grid, fill="#dde4ef")

        canvas.create_rectangle(origin_x, origin_y, origin_x + draw_w, origin_y + draw_h, fill="#f8fbff", outline="#bdc9dc", width=2)
        hero_h = int(64 * self.scale)
        canvas.create_rectangle(
            origin_x + int(16 * self.scale),
            origin_y + int(16 * self.scale),
            origin_x + draw_w - int(16 * self.scale),
            origin_y + int(16 * self.scale) + hero_h,
            fill="#ffffff",
            outline="#d7e0ec",
        )
        canvas.create_text(
            origin_x + int(30 * self.scale),
            origin_y + int(30 * self.scale),
            anchor="nw",
            text=self.project["header"]["title"],
            fill="#142033",
            font=("Segoe UI", max(9, int(14 * self.scale)), "bold"),
        )

        for section in self.project.get("sections", []):
            self._draw_section(section)

    def _draw_section(self, section: dict) -> None:
        canvas = self.preview_canvas
        origin_x, origin_y = self.canvas_origin
        sx = origin_x + int(int(section["x"]) * self.scale)
        sy = origin_y + int(int(section["y"]) * self.scale)
        sw = max(40, int(int(section["w"]) * self.scale))
        sh = max(32, int(int(section["h"]) * self.scale))

        is_selected = self.selected_kind == "section" and self.selected_id == section["id"]
        outline = "#2563eb" if is_selected else "#c7d2e3"
        width = 3 if is_selected else 1
        rect_id = canvas.create_rectangle(sx, sy, sx + sw, sy + sh, fill="#ffffff", outline=outline, width=width)
        self.canvas_lookup[rect_id] = ("section", section["id"])
        title_id = canvas.create_text(
            sx + int(10 * self.scale),
            sy + int(10 * self.scale),
            anchor="nw",
            text=section["title"],
            fill="#0f172a",
            font=("Segoe UI", max(8, int(10 * self.scale)), "bold"),
        )
        self.canvas_lookup[title_id] = ("section", section["id"])

        for control in self.project.get("controls", []):
            if control["section_id"] == section["id"]:
                self._draw_control(section, control)

    def _draw_control(self, section: dict, control: dict) -> None:
        canvas = self.preview_canvas
        origin_x, origin_y = self.canvas_origin
        sec_x = int(section["x"]) + int(control["x"])
        sec_y = int(section["y"]) + int(control["y"])
        sx = origin_x + int(sec_x * self.scale)
        sy = origin_y + int(sec_y * self.scale)
        sw = max(20, int(int(control["w"]) * self.scale))
        sh = max(14, int(int(control["h"]) * self.scale))

        control_type = control["type"]
        is_selected = self.selected_kind == "control" and self.selected_id == control["id"]
        outline = "#1d4ed8" if is_selected else "#aebcd0"
        fill = {
            "button": "#dbeafe",
            "entry": "#f8fafc",
            "combobox": "#f8fafc",
            "textbox": "#eff6ff",
            "table": "#eef2ff",
            "label": "#ffffff",
        }.get(control_type, "#ffffff")
        rect_id = canvas.create_rectangle(sx, sy, sx + sw, sy + sh, fill=fill, outline=outline, width=2 if is_selected else 1)
        self.canvas_lookup[rect_id] = ("control", control["id"])
        preview_text = control["text"] if control_type != "entry" else f"[{control['text']}]"
        text_id = canvas.create_text(
            sx + 6,
            sy + sh / 2,
            anchor="w",
            text=preview_text[:28],
            fill="#334155",
            font=("Segoe UI", max(7, int(9 * self.scale))),
        )
        self.canvas_lookup[text_id] = ("control", control["id"])

    def on_tree_select(self, _event: tk.Event | None = None) -> None:
        selection = self.structure_tree.selection()
        if not selection:
            return
        kind, item_id = selection[0].split("::", 1)
        self.selected_kind = kind
        self.selected_id = item_id
        self.sync_selection_fields()
        self.render_preview()

    def on_canvas_down(self, event: tk.Event) -> None:
        self.preview_canvas.focus_set()
        items = self.preview_canvas.find_overlapping(event.x, event.y, event.x, event.y)
        selected = None
        for item_id in reversed(items):
            if item_id in self.canvas_lookup:
                selected = self.canvas_lookup[item_id]
                break
        if selected is None:
            return
        self.selected_kind, self.selected_id = selected
        self.drag_state = {
            "start_x": event.x,
            "start_y": event.y,
            "undo_snapshot": self._remember_for_undo(),
            "moved": False,
        }
        self.sync_selection_fields()
        iid = f"{self.selected_kind}::{self.selected_id}"
        if self.structure_tree.exists(iid):
            self.structure_tree.selection_set(iid)
        self.render_preview()

    def on_canvas_drag(self, event: tk.Event) -> None:
        if not self.drag_state or not self.selected_kind or not self.selected_id:
            return
        dx = int((event.x - int(self.drag_state["start_x"])) / max(self.scale, 0.001))
        dy = int((event.y - int(self.drag_state["start_y"])) / max(self.scale, 0.001))
        if dx == 0 and dy == 0:
            return
        self.drag_state["start_x"] = event.x
        self.drag_state["start_y"] = event.y
        self.drag_state["moved"] = True
        self._move_selected(dx, dy)

    def on_canvas_up(self, _event: tk.Event) -> None:
        if self.drag_state and self.drag_state.get("moved"):
            undo_snapshot = self.drag_state.get("undo_snapshot")
            if isinstance(undo_snapshot, dict):
                self._commit_undo_snapshot(undo_snapshot)
            self.status_var.set("Selection moved.")
        self.drag_state = None

    def _move_selected(self, dx: int, dy: int) -> None:
        if self.selected_kind == "section":
            section = find_section(self.project, self.selected_id or "")
            if section is None:
                return
            window_w = int(self.project["project"]["window_width"])
            window_h = int(self.project["project"]["window_height"])
            section["x"] = max(16, min(window_w - int(section["w"]) - 16, int(section["x"]) + dx))
            section["y"] = max(80, min(window_h - int(section["h"]) - 16, int(section["y"]) + dy))
        elif self.selected_kind == "control":
            control = find_control(self.project, self.selected_id or "")
            if control is None:
                return
            section = find_section(self.project, control["section_id"])
            if section is None:
                return
            control["x"] = max(12, min(int(section["w"]) - int(control["w"]) - 12, int(control["x"]) + dx))
            control["y"] = max(18, min(int(section["h"]) - int(control["h"]) - 12, int(control["y"]) + dy))

        self.sync_selection_fields()
        self.render_preview()
        self.run_validation()

    def sync_selection_fields(self) -> None:
        if self.selected_kind == "section":
            section = find_section(self.project, self.selected_id or "")
            if section is None:
                return
            self.selection_kind_var.set("section")
            self.selection_id_var.set(section["id"])
            self.selection_text_var.set(section["title"])
            self.selection_parent_var.set("")
            self.selection_role_var.set(section.get("role", ""))
            self.selection_action_var.set("")
            self.selection_x_var.set(str(section["x"]))
            self.selection_y_var.set(str(section["y"]))
            self.selection_w_var.set(str(section["w"]))
            self.selection_h_var.set(str(section["h"]))
            return

        if self.selected_kind == "control":
            control = find_control(self.project, self.selected_id or "")
            if control is None:
                return
            self.selection_kind_var.set(control["type"])
            self.selection_id_var.set(control["id"])
            self.selection_text_var.set(control["text"])
            self.selection_parent_var.set(control["section_id"])
            self.selection_role_var.set("")
            self.selection_action_var.set(control.get("action", ""))
            self.selection_x_var.set(str(control["x"]))
            self.selection_y_var.set(str(control["y"]))
            self.selection_w_var.set(str(control["w"]))
            self.selection_h_var.set(str(control["h"]))
            return

        self.selection_kind_var.set("none")
        self.selection_id_var.set("")
        self.selection_text_var.set("")
        self.selection_parent_var.set("")
        self.selection_role_var.set("")
        self.selection_action_var.set("")
        self.selection_x_var.set("0")
        self.selection_y_var.set("0")
        self.selection_w_var.set("100")
        self.selection_h_var.set("32")

    def apply_project_settings(self) -> bool:
        undo_snapshot = self._remember_for_undo()
        try:
            width = max(1040, int(float(self.window_width_var.get())))
            height = max(680, int(float(self.window_height_var.get())))
        except ValueError:
            messagebox.showerror("Invalid size", "Width and height must be numeric.")
            return False

        project_cfg = self.project["project"]
        header = self.project["header"]
        project_cfg["name"] = self.project_name_var.get().strip() or project_cfg["name"]
        project_cfg["window_title"] = self.window_title_var.get().strip() or project_cfg["window_title"]
        project_cfg["window_width"] = width
        project_cfg["window_height"] = height
        header["title"] = self.header_title_var.get().strip() or header["title"]
        header["subtitle"] = self.header_subtitle_var.get().strip() or header["subtitle"]

        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Project settings applied.")
        self._refresh_everything()
        return True

    def apply_selection_changes(self) -> None:
        undo_snapshot = self._remember_for_undo()
        if self.selected_kind == "section":
            section = find_section(self.project, self.selected_id or "")
            if section is None:
                return
            proposed_id = self.selection_id_var.get().strip()
            if proposed_id != self.selected_id and find_section(self.project, proposed_id):
                messagebox.showerror("Duplicate id", "Section id already exists.")
                return
            previous_id = section["id"]
            section["id"] = proposed_id or section["id"]
            section["title"] = self.selection_text_var.get().strip() or section["title"]
            section["role"] = self.selection_role_var.get().strip() or section.get("role", "form")
            try:
                section["x"] = int(float(self.selection_x_var.get()))
                section["y"] = int(float(self.selection_y_var.get()))
                section["w"] = max(180, int(float(self.selection_w_var.get())))
                section["h"] = max(100, int(float(self.selection_h_var.get())))
            except ValueError:
                messagebox.showerror("Invalid geometry", "X, Y, W, and H must be numeric.")
                return

            if section["id"] != previous_id:
                for control in self.project["controls"]:
                    if control["section_id"] == previous_id:
                        control["section_id"] = section["id"]
                self.selected_id = section["id"]

        elif self.selected_kind == "control":
            control = find_control(self.project, self.selected_id or "")
            if control is None:
                return
            proposed_id = self.selection_id_var.get().strip()
            if proposed_id != self.selected_id and find_control(self.project, proposed_id):
                messagebox.showerror("Duplicate id", "Control id already exists.")
                return
            parent_section = self.selection_parent_var.get().strip() or control["section_id"]
            if not find_section(self.project, parent_section):
                messagebox.showerror("Missing section", "Parent section does not exist.")
                return
            control["id"] = proposed_id or control["id"]
            control["text"] = self.selection_text_var.get()
            control["section_id"] = parent_section
            control["action"] = self.selection_action_var.get().strip()
            try:
                control["x"] = int(float(self.selection_x_var.get()))
                control["y"] = int(float(self.selection_y_var.get()))
                control["w"] = max(60, int(float(self.selection_w_var.get())))
                control["h"] = max(20, int(float(self.selection_h_var.get())))
            except ValueError:
                messagebox.showerror("Invalid geometry", "X, Y, W, and H must be numeric.")
                return
            self.selected_id = control["id"]

        if not self._selection_exists():
            return
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Selection changes applied.")
        self._refresh_everything()

    def add_section_item(self) -> None:
        undo_snapshot = self._remember_for_undo()
        section = add_section(self.project)
        self.selected_kind = "section"
        self.selected_id = section["id"]
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set(f"Added section {section['id']}.")
        self._refresh_everything()

    def add_control_item(self, control_type: str) -> None:
        undo_snapshot = self._remember_for_undo()
        target_section_id = self.selected_id if self.selected_kind == "section" else None
        if self.selected_kind == "control":
            target_section_id = self.selection_parent_var.get().strip() or None
        try:
            control = add_control(self.project, control_type, target_section_id)
        except ValueError as exc:
            messagebox.showerror("Cannot add control", str(exc))
            return
        self.selected_kind = "control"
        self.selected_id = control["id"]
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set(f"Added {control_type} control.")
        self._refresh_everything()

    def duplicate_selected_item(self) -> None:
        if not self.selected_kind or not self.selected_id:
            return
        undo_snapshot = self._remember_for_undo()
        duplicated = duplicate_selected(self.project, self.selected_kind, self.selected_id)
        if duplicated is None:
            return
        self.selected_id = duplicated["id"]
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set(f"Duplicated {self.selected_kind} {self.selected_id}.")
        self._refresh_everything()

    def delete_selected_item(self) -> None:
        if not self.selected_kind or not self.selected_id:
            return
        undo_snapshot = self._remember_for_undo()
        remove_selected(self.project, self.selected_kind, self.selected_id)
        self.selected_kind = None
        self.selected_id = None
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Selection removed.")
        self._refresh_everything()

    def nudge_selected(self, dx: int, dy: int) -> None:
        if not self.selected_kind or not self.selected_id:
            return
        undo_snapshot = self._remember_for_undo()
        self._move_selected(dx, dy)
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Selection nudged.")

    def resize_selected(self, dw: int, dh: int) -> None:
        if not self.selected_kind or not self.selected_id:
            return
        undo_snapshot = self._remember_for_undo()
        if self.selected_kind == "section":
            section = find_section(self.project, self.selected_id or "")
            if section is None:
                return
            section["w"] = max(180, int(section["w"]) + dw)
            section["h"] = max(100, int(section["h"]) + dh)
        elif self.selected_kind == "control":
            control = find_control(self.project, self.selected_id or "")
            if control is None:
                return
            control["w"] = max(60, int(control["w"]) + dw)
            control["h"] = max(20, int(control["h"]) + dh)
        self.sync_selection_fields()
        self.render_preview()
        self.run_validation()
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Selection resized.")

    def center_selected_in_parent(self) -> None:
        if self.selected_kind != "control":
            return
        undo_snapshot = self._remember_for_undo()
        control = find_control(self.project, self.selected_id or "")
        if control is None:
            return
        section = find_section(self.project, control["section_id"])
        if section is None:
            return
        control["x"] = max(12, (int(section["w"]) - int(control["w"])) // 2)
        self.sync_selection_fields()
        self.render_preview()
        self.run_validation()
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set("Centered control inside parent.")

    def copy_selected_item(self) -> None:
        payload = self._copy_selection_payload()
        if payload is None:
            self.status_var.set("Nothing selected to copy.")
            return
        self.design_clipboard = payload
        copied_kind = "section" if payload["kind"] == "section" else payload["control"]["type"]
        self.status_var.set(f"Copied {copied_kind}.")

    def paste_copied_item(self) -> None:
        if self.design_clipboard is None:
            self.status_var.set("Clipboard is empty.")
            return

        undo_snapshot = self._remember_for_undo()
        clipboard_kind = self.design_clipboard["kind"]
        if clipboard_kind == "section":
            section_payload = copy.deepcopy(self.design_clipboard["section"])
            existing_section_ids = {section["id"] for section in self.project.get("sections", [])}
            section_payload["id"] = next_identifier(existing_section_ids, "sec")
            section_payload["title"] = f"{section_payload['title']} Copy"
            window_w = int(self.project["project"]["window_width"])
            window_h = int(self.project["project"]["window_height"])
            section_payload["x"] = max(16, min(window_w - int(section_payload["w"]) - 16, int(section_payload["x"]) + 24))
            section_payload["y"] = max(80, min(window_h - int(section_payload["h"]) - 16, int(section_payload["y"]) + 24))
            self.project.setdefault("sections", []).append(section_payload)

            existing_control_ids = {control["id"] for control in self.project.get("controls", [])}
            for control in self.design_clipboard.get("controls", []):
                new_control = copy.deepcopy(control)
                new_control["id"] = next_identifier(existing_control_ids, new_control["type"])
                existing_control_ids.add(new_control["id"])
                new_control["section_id"] = section_payload["id"]
                self.project.setdefault("controls", []).append(new_control)

            self.selected_kind = "section"
            self.selected_id = section_payload["id"]
            self._commit_undo_snapshot(undo_snapshot)
            self.status_var.set(f"Pasted section {section_payload['id']}.")
            self._refresh_everything()
            return

        control_payload = copy.deepcopy(self.design_clipboard["control"])
        target_section = self._selected_section() or find_section(self.project, control_payload["section_id"])
        if target_section is None:
            self.status_var.set("No valid target section for paste.")
            return

        existing_control_ids = {control["id"] for control in self.project.get("controls", [])}
        control_payload["id"] = next_identifier(existing_control_ids, control_payload["type"])
        control_payload["section_id"] = target_section["id"]
        control_payload["x"] = max(12, min(int(target_section["w"]) - int(control_payload["w"]) - 12, int(control_payload["x"]) + 12))
        control_payload["y"] = max(18, min(int(target_section["h"]) - int(control_payload["h"]) - 12, int(control_payload["y"]) + 12))
        self.project.setdefault("controls", []).append(control_payload)
        self.selected_kind = "control"
        self.selected_id = control_payload["id"]
        self._commit_undo_snapshot(undo_snapshot)
        self.status_var.set(f"Pasted {control_payload['type']} {control_payload['id']}.")
        self._refresh_everything()

    def undo_last_edit(self) -> None:
        if not self.undo_stack:
            self.status_var.set("Nothing to undo.")
            return
        snapshot = self.undo_stack.pop()
        self._push_history(self.redo_stack, self._capture_state())
        self._restore_state(snapshot, "Undo complete.")

    def redo_last_edit(self) -> None:
        if not self.redo_stack:
            self.status_var.set("Nothing to redo.")
            return
        snapshot = self.redo_stack.pop()
        self._push_history(self.undo_stack, self._capture_state())
        self._restore_state(snapshot, "Redo complete.")

    def show_shortcuts_dialog(self) -> None:
        shortcuts = [
            "Ctrl+Z  Undo",
            "Ctrl+Y / Ctrl+Shift+Z  Redo",
            "Ctrl+C  Copy selected item",
            "Ctrl+V  Paste copied item",
            "Ctrl+D  Duplicate selected item",
            "Delete  Remove selected item",
            "Arrow keys  Nudge selection",
            "Shift+Arrow  Larger nudge",
            "Ctrl+Arrow  Resize selection",
            "Ctrl+S  Save project",
            "Ctrl+O  Open project",
            "Ctrl+,  Project settings",
            "F5  Live preview",
            "Ctrl+E  Export bundle",
        ]
        messagebox.showinfo("Keyboard Shortcuts", "\n".join(shortcuts))

    def save_project_file(self) -> None:
        if self.project_path is None:
            candidate = filedialog.asksaveasfilename(
                title="Save GUI Studio project",
                defaultextension=".json",
                filetypes=[("JSON files", "*.json")],
                initialdir=str(DEFAULT_SAVE_DIR),
                initialfile=f"{project_display_name(self.project)}.json",
            )
            if not candidate:
                return
            self.project_path = Path(candidate)
        save_project(self.project_path, self.project)
        self.project_path_var.set(str(self.project_path))
        self.status_var.set(f"Saved project to {self.project_path}.")

    def load_project_file(self) -> None:
        candidate = filedialog.askopenfilename(
            title="Load GUI Studio project",
            filetypes=[("JSON files", "*.json")],
            initialdir=str(DEFAULT_SAVE_DIR if DEFAULT_SAVE_DIR.exists() else DEFAULT_PROJECT_PATH.parent),
        )
        if not candidate:
            return
        self.project = load_project(candidate)
        self.project_path = Path(candidate)
        self.project_path_var.set(candidate)
        self.selected_kind = None
        self.selected_id = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._load_project_into_vars()
        self.status_var.set(f"Loaded project from {candidate}.")
        self._refresh_everything()

    def reset_project(self) -> None:
        self.project = clone_default_project()
        self.project_path = None
        self.project_path_var.set(str(DEFAULT_PROJECT_PATH))
        self.selected_kind = None
        self.selected_id = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._load_project_into_vars()
        self.status_var.set("Reset to starter project.")
        self._refresh_everything()

    def export_bundle(self) -> None:
        output_dir = export_project_bundle(self.project, DEFAULT_SAVE_DIR)
        self.status_var.set(f"Exported bundle to {output_dir}.")
        messagebox.showinfo("Export complete", f"Exported bundle to:\n{output_dir}")

    def copy_project_json(self) -> None:
        payload = json.dumps(self.project, ensure_ascii=False, indent=2)
        self.clipboard_clear()
        self.clipboard_append(payload)
        self.status_var.set("Copied project JSON to clipboard.")

    def open_project_settings_dialog(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Project Settings")
        dialog.transient(self.winfo_toplevel())
        dialog.resizable(False, False)
        dialog.configure(background="#eef3f9")
        dialog.columnconfigure(0, weight=1)

        card = ttk.Frame(dialog, style="Card.TFrame", padding=14)
        card.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        card.columnconfigure(1, weight=1)

        ttk.Label(card, text="Project Settings", style="SectionTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            card,
            text="Edit the project file identity, preview window size, and header copy here.",
            style="Subtle.TLabel",
            wraplength=360,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 10))

        project_name_var = tk.StringVar(value=self.project_name_var.get())
        window_title_var = tk.StringVar(value=self.window_title_var.get())
        window_width_var = tk.StringVar(value=self.window_width_var.get())
        window_height_var = tk.StringVar(value=self.window_height_var.get())
        header_title_var = tk.StringVar(value=self.header_title_var.get())
        header_subtitle_var = tk.StringVar(value=self.header_subtitle_var.get())

        fields = [
            ("Project name", project_name_var, 2, 28),
            ("Window title", window_title_var, 3, 28),
            ("Width", window_width_var, 4, 10),
            ("Height", window_height_var, 5, 10),
            ("Hero title", header_title_var, 6, 28),
            ("Hero subtitle", header_subtitle_var, 7, 28),
        ]
        for label_text, variable, row, width in fields:
            ttk.Label(card, text=label_text, style="Muted.TLabel").grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
            ttk.Entry(card, textvariable=variable, width=width).grid(row=row, column=1, sticky="ew", pady=3)

        action_row = ttk.Frame(card, style="Card.TFrame")
        action_row.grid(row=8, column=0, columnspan=2, sticky="e", pady=(12, 0))

        def apply_and_close() -> None:
            self.project_name_var.set(project_name_var.get())
            self.window_title_var.set(window_title_var.get())
            self.window_width_var.set(window_width_var.get())
            self.window_height_var.set(window_height_var.get())
            self.header_title_var.set(header_title_var.get())
            self.header_subtitle_var.set(header_subtitle_var.get())
            if self.apply_project_settings():
                dialog.destroy()

        ttk.Button(action_row, text="Cancel", command=dialog.destroy, style="Secondary.TButton").pack(side="left")
        ttk.Button(action_row, text="Apply", command=apply_and_close).pack(side="left", padx=(6, 0))

        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.bind("<Return>", lambda _event: apply_and_close())
        dialog.grab_set()
        dialog.focus_set()

    def open_live_preview(self) -> None:
        preview = tk.Toplevel(self)
        preview.title(f"Preview - {self.project['project']['window_title']}")
        preview.geometry(f"{self.project['project']['window_width']}x{self.project['project']['window_height']}")
        preview.configure(background=self.project["project"]["surface"])

        hero = tk.Frame(preview, bg=self.project["project"]["card"], highlightthickness=0)
        hero.place(x=16, y=16, width=int(self.project["project"]["window_width"]) - 32, height=64)
        tk.Label(hero, text=self.project["header"]["eyebrow"], bg=self.project["project"]["card"], fg="#4b5563", font=("Segoe UI", 9, "bold")).place(x=14, y=8)
        tk.Label(hero, text=self.project["header"]["title"], bg=self.project["project"]["card"], fg="#142033", font=("Segoe UI", 18, "bold")).place(x=14, y=24)

        for section in self.project["sections"]:
            frame = ttk.LabelFrame(preview, text=section["title"])
            frame.place(x=int(section["x"]), y=int(section["y"]), width=int(section["w"]), height=int(section["h"]))
            for control in self.project["controls"]:
                if control["section_id"] != section["id"]:
                    continue
                self._create_preview_widget(frame, control)

    def _create_preview_widget(self, parent: ttk.LabelFrame, control: dict) -> None:
        control_type = control["type"]
        if control_type == "label":
            widget = ttk.Label(parent, text=control["text"])
        elif control_type == "entry":
            widget = ttk.Entry(parent)
            widget.insert(0, control["text"])
        elif control_type == "combobox":
            options = [option.strip() for option in control["text"].split(",") if option.strip()] or ["option_a", "option_b"]
            widget = ttk.Combobox(parent, values=options, state="readonly")
            widget.current(0)
        elif control_type == "textbox":
            widget = tk.Text(parent, wrap="word", relief="flat", borderwidth=1)
            widget.insert("1.0", control["text"])
        elif control_type == "table":
            widget = ttk.Treeview(parent, columns=("value",), show="headings", height=4)
            widget.heading("value", text=control["text"])
            widget.insert("", "end", values=("Preview row",))
        else:
            widget = ttk.Button(parent, text=control["text"], command=lambda text=control["text"]: messagebox.showinfo("Preview action", text))

        widget.place(x=int(control["x"]), y=int(control["y"]), width=int(control["w"]), height=int(control["h"]))
