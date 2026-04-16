from __future__ import annotations

import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from gui_workbench.adapter import AdapterDescriptor


GUI_ADJUSTER_ROOT = Path(__file__).resolve().parents[2]
PINN_PROJECT_ROOT = Path(__file__).resolve().parents[3] / "PINN" / "fpc_hybrid_pinn_v1"
DEFAULT_LAYOUT_PATH = Path(__file__).with_name("layout.json")
PINN_SYNC_LAYOUT_DIR = PINN_PROJECT_ROOT / "gui_layouts"
PINN_SYNC_LAYOUT_PATH = PINN_SYNC_LAYOUT_DIR / "fpc_life_predictor_gui_v11_layout.json"
PINN_SYNC_LAUNCHER_PATH = PINN_PROJECT_ROOT / "fpc_life_predictor_gui_v11_workbench.py"
WORKBENCH_OUTPUT_DIR = GUI_ADJUSTER_ROOT / "outputs" / "fpc_life"
PROJECT_GUI_FILE = Path(__file__).resolve()

if str(PINN_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PINN_PROJECT_ROOT))

from src.gui_prediction_core import (  # type: ignore  # noqa: E402
    DEFAULT_CONFIG_PATH,
    compute_order_sensitive_theory_from_layers,
    predict_layers,
)
from src.utils import load_config  # type: ignore  # noqa: E402


DEFAULT_LAYOUT = {
    "shell": {
        "window_title": "GUI調整機 - FPC 壽命預測",
        "window_geometry": "1480x940",
    },
    "panels": {
        "left_weight": 5,
        "right_weight": 4,
        "show_visual_panel": True,
        "show_batch_panel": True,
        "show_notes_panel": True,
        "command_bar_position": "top",
        "command_bar_orientation": "horizontal",
        "command_button_width": 12,
        "layer_action_button_width": 8,
        "visual_title": "疊構與中性層示意",
        "result_title": "單筆結果",
        "batch_title": "批次比較結果",
        "visual_canvas_height": 220,
        "result_table_height": 10,
        "batch_table_height": 8,
    },
    "designer": {
        "enabled": True,
        "surface_width": 560,
        "surface_height": 320,
        "selected_group": "command",
        "groups": {
            "command": {
                "predict_current": {"text": "預測壽命", "x": 12, "y": 12, "w": 110, "h": 30},
                "add_current_to_batch": {"text": "加入結果清單", "x": 132, "y": 12, "w": 120, "h": 30},
                "clear_batch_results": {"text": "清空批次結果", "x": 262, "y": 12, "w": 120, "h": 30},
                "copy_batch_table": {"text": "複製批次表格", "x": 392, "y": 12, "w": 120, "h": 30},
            },
            "layer": {
                "add_layer": {"text": "新增層", "x": 12, "y": 12, "w": 78, "h": 28},
                "delete_layer": {"text": "刪除層", "x": 100, "y": 12, "w": 78, "h": 28},
                "move_up": {"text": "上移", "x": 188, "y": 12, "w": 78, "h": 28},
                "move_down": {"text": "下移", "x": 276, "y": 12, "w": 78, "h": 28},
                "reset_layers": {"text": "重設", "x": 364, "y": 12, "w": 78, "h": 28},
                "apply_row_edits": {"text": "套用到選取列", "x": 452, "y": 12, "w": 96, "h": 28},
            },
        },
    },
}


def merge_dicts(base: dict, updates: dict) -> dict:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge_dicts(base[key], value)
        else:
            base[key] = value
    return base


def load_layout_config(path: Path) -> dict:
    config = json.loads(json.dumps(DEFAULT_LAYOUT))
    if path.exists():
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        merge_dicts(config, loaded)
    return config


def save_layout_config(path: Path, config: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)


class FpcLifeAdapter:
    def __init__(self, layout_config_path: Path | None = None):
        self.layout_config_path = Path(layout_config_path) if layout_config_path else DEFAULT_LAYOUT_PATH
        self.descriptor = AdapterDescriptor(
            key="fpc_life",
            title="FPC 壽命預測",
            summary="GUI調整機 的第一個實際 adapter。這裡可以調整版面設定，並同步成 PINN 專案內可直接開啟的 GUI 版本。",
        )

    def build(self, parent: ttk.Frame) -> ttk.Frame:
        return FpcLifeWorkbench(parent, layout_config_path=self.layout_config_path)


class FpcLifeWorkbench(ttk.Frame):
    def __init__(self, parent: ttk.Frame, *, layout_config_path: Path):
        super().__init__(parent, padding=8)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.layout_config_path = layout_config_path
        self.layout_config = load_layout_config(self.layout_config_path)

        self.default_layers = [
            {"layer": 1, "type": "CVL-PI", "thickness": 12.5, "young_modulus": 3.1, "poisson_ratio": 0.34},
            {"layer": 2, "type": "CVL-AD", "thickness": 15.0, "young_modulus": 1.36, "poisson_ratio": 0.33},
            {"layer": 3, "type": "FCCL-CU", "thickness": 12.0, "young_modulus": 76.0, "poisson_ratio": 0.35},
            {"layer": 4, "type": "FCCL-PI", "thickness": 12.0, "young_modulus": 7.5, "poisson_ratio": 0.34},
        ]
        self.layers = [row.copy() for row in self.default_layers]
        self.batch_results: list[dict[str, str]] = []
        self.latest_prediction_row: dict | None = None
        self.latest_theory_snapshot: dict | None = None
        self.current_stack_text = ""
        self.predict_output_path: Path | None = None

        panels = self.layout_config["panels"]
        shell = self.layout_config["shell"]

        self.sample_id_var = tk.StringVar(value="GUI_TEST")
        self.radius_var = tk.StringVar(value="2.0")
        self.inner_side_var = tk.StringVar(value="下側")
        self.sim_stress_var = tk.StringVar(value="")
        self.config_path_var = tk.StringVar(value=str(DEFAULT_CONFIG_PATH))

        self.window_title_var = tk.StringVar(value=shell["window_title"])
        self.window_geometry_var = tk.StringVar(value=shell["window_geometry"])
        self.left_weight_var = tk.StringVar(value=str(panels["left_weight"]))
        self.right_weight_var = tk.StringVar(value=str(panels["right_weight"]))
        self.show_visual_var = tk.BooleanVar(value=bool(panels["show_visual_panel"]))
        self.show_batch_var = tk.BooleanVar(value=bool(panels["show_batch_panel"]))
        self.show_notes_var = tk.BooleanVar(value=bool(panels["show_notes_panel"]))
        self.command_bar_position_var = tk.StringVar(value=str(panels["command_bar_position"]))
        self.command_bar_orientation_var = tk.StringVar(value=str(panels["command_bar_orientation"]))
        self.command_button_width_var = tk.StringVar(value=str(panels["command_button_width"]))
        self.layer_action_button_width_var = tk.StringVar(value=str(panels["layer_action_button_width"]))
        self.visual_title_var = tk.StringVar(value=panels["visual_title"])
        self.result_title_var = tk.StringVar(value=panels["result_title"])
        self.batch_title_var = tk.StringVar(value=panels["batch_title"])
        self.visual_canvas_height_var = tk.StringVar(value=str(panels["visual_canvas_height"]))
        self.result_table_height_var = tk.StringVar(value=str(panels["result_table_height"]))
        self.batch_table_height_var = tk.StringVar(value=str(panels["batch_table_height"]))

        designer = self.layout_config["designer"]
        self.designer_enabled_var = tk.BooleanVar(value=bool(designer["enabled"]))
        self.designer_surface_width_var = tk.StringVar(value=str(designer["surface_width"]))
        self.designer_surface_height_var = tk.StringVar(value=str(designer["surface_height"]))
        self.designer_group_var = tk.StringVar(value=str(designer.get("selected_group", "command")))
        self.designer_control_var = tk.StringVar(value="")
        self.designer_text_var = tk.StringVar(value="")
        self.designer_x_var = tk.StringVar(value="0")
        self.designer_y_var = tk.StringVar(value="0")
        self.designer_w_var = tk.StringVar(value="100")
        self.designer_h_var = tk.StringVar(value="30")

        self.edit_type_var = tk.StringVar()
        self.edit_thickness_var = tk.StringVar()
        self.edit_e_var = tk.StringVar()
        self.edit_nu_var = tk.StringVar()

        self.body_frame: ttk.Frame | None = None
        self.left_panel: ttk.Frame | None = None
        self.right_panel: ttk.Frame | None = None
        self.visual_frame: ttk.LabelFrame | None = None
        self.result_container: ttk.LabelFrame | None = None
        self.batch_frame: ttk.LabelFrame | None = None
        self.notes_frame: ttk.LabelFrame | None = None
        self.visual_lower_frame: ttk.Frame | None = None
        self.command_row: ttk.Frame | None = None
        self.layer_action_row: ttk.Frame | None = None
        self.designer_frame: ttk.LabelFrame | None = None
        self.designer_sidebar: ttk.Frame | None = None
        self.designer_preview_frame: ttk.LabelFrame | None = None
        self.designer_canvas: tk.Canvas | None = None
        self.designer_control_combo: ttk.Combobox | None = None
        self.layer_tree: ttk.Treeview | None = None
        self.result_table: ttk.Treeview | None = None
        self.batch_tree: ttk.Treeview | None = None
        self.canvas: tk.Canvas | None = None
        self.notes_text: scrolledtext.ScrolledText | None = None
        self.command_buttons: list[ttk.Button] = []
        self.layer_action_buttons: list[ttk.Button] = []
        self.command_button_map: dict[str, ttk.Button] = {}
        self.layer_action_button_map: dict[str, ttk.Button] = {}
        self.apply_row_button: ttk.Button | None = None
        self.designer_active_item_id: str | None = None
        self.designer_drag_state: dict[str, float | str] | None = None
        self.designer_group_regions: dict[str, dict[str, float]] = {}

        self._build_ui()
        self._sync_designer_controls_from_layout()
        self.refresh_layer_tree()
        self.apply_layout_config()
        self.update_preview()

    def _build_ui(self) -> None:
        header = ttk.LabelFrame(self, text="專案設定", padding=10)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        for col in range(10):
            header.columnconfigure(col, weight=1 if col in (1, 3, 5, 7) else 0)

        self._labeled_entry(header, "樣品編號", self.sample_id_var, 0, 0)
        self._labeled_entry(header, "內彎半徑 r (mm)", self.radius_var, 0, 2)
        ttk.Label(header, text="內側方向").grid(row=0, column=4, sticky="w", padx=(10, 6))
        ttk.Combobox(header, state="readonly", values=["下側", "上側"], textvariable=self.inner_side_var, width=10).grid(
            row=0, column=5, sticky="w"
        )
        self._labeled_entry(header, "Sim Stress (MPa)", self.sim_stress_var, 0, 6)
        self._labeled_entry(header, "模型設定檔", self.config_path_var, 1, 0, width=52)
        ttk.Button(header, text="瀏覽", command=self.browse_config).grid(row=1, column=8, sticky="w")

        layout_frame = ttk.LabelFrame(header, text="介面設定", padding=8)
        layout_frame.grid(row=2, column=0, columnspan=10, sticky="ew", pady=(10, 0))
        for col in range(12):
            layout_frame.columnconfigure(col, weight=1 if col in (1, 3, 5, 7, 9, 11) else 0)

        self._labeled_entry(layout_frame, "視窗標題", self.window_title_var, 0, 0, width=26)
        self._labeled_entry(layout_frame, "視窗尺寸", self.window_geometry_var, 0, 2, width=16)
        self._labeled_entry(layout_frame, "左欄權重", self.left_weight_var, 0, 4, width=8)
        self._labeled_entry(layout_frame, "右欄權重", self.right_weight_var, 0, 6, width=8)
        ttk.Checkbutton(layout_frame, text="顯示疊構示意", variable=self.show_visual_var).grid(row=0, column=8, sticky="w", padx=(10, 0))
        ttk.Checkbutton(layout_frame, text="顯示批次比較", variable=self.show_batch_var).grid(row=0, column=9, sticky="w", padx=(10, 0))
        ttk.Checkbutton(layout_frame, text="顯示備註區", variable=self.show_notes_var).grid(row=0, column=10, sticky="w", padx=(10, 0))
        ttk.Button(layout_frame, text="套用介面設定", command=self.apply_layout_settings_from_ui).grid(row=0, column=11, padx=(12, 0))
        ttk.Button(layout_frame, text="同步到 PINN 專案", command=self.sync_to_pinn_project).grid(row=1, column=11, padx=(8, 0), pady=(6, 0), sticky="e")

        self._labeled_entry(layout_frame, "示意圖標題", self.visual_title_var, 1, 0, width=18)
        self._labeled_entry(layout_frame, "單筆結果標題", self.result_title_var, 1, 2, width=18)
        self._labeled_entry(layout_frame, "批次結果標題", self.batch_title_var, 1, 4, width=18)
        self._labeled_entry(layout_frame, "示意圖高度", self.visual_canvas_height_var, 1, 6, width=8)
        self._labeled_entry(layout_frame, "單筆列數", self.result_table_height_var, 1, 8, width=8)
        self._labeled_entry(layout_frame, "批次列數", self.batch_table_height_var, 1, 10, width=8)

        ttk.Label(layout_frame, text="操作列位置").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=3)
        ttk.Combobox(
            layout_frame,
            state="readonly",
            values=["top", "bottom"],
            textvariable=self.command_bar_position_var,
            width=12,
        ).grid(row=2, column=1, sticky="ew", pady=3)
        ttk.Label(layout_frame, text="操作列方向").grid(row=2, column=2, sticky="w", padx=(0, 6), pady=3)
        ttk.Combobox(
            layout_frame,
            state="readonly",
            values=["horizontal", "vertical"],
            textvariable=self.command_bar_orientation_var,
            width=12,
        ).grid(row=2, column=3, sticky="ew", pady=3)
        self._labeled_entry(layout_frame, "操作鈕寬度", self.command_button_width_var, 2, 4, width=8)
        self._labeled_entry(layout_frame, "Layer鈕寬度", self.layer_action_button_width_var, 2, 6, width=8)

        self.designer_frame = ttk.LabelFrame(header, text="簡易設計器", padding=8)
        self.designer_frame.grid(row=3, column=0, columnspan=10, sticky="ew", pady=(10, 0))
        self.designer_frame.columnconfigure(1, weight=1)
        self.designer_frame.rowconfigure(0, weight=1)

        self.designer_sidebar = ttk.Frame(self.designer_frame)
        self.designer_sidebar.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        for col in range(4):
            self.designer_sidebar.columnconfigure(col, weight=1 if col in (1, 3) else 0)

        ttk.Checkbutton(self.designer_sidebar, text="啟用按鈕設計器", variable=self.designer_enabled_var).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=(0, 6), pady=3
        )
        ttk.Label(self.designer_sidebar, text="群組").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
        ttk.Combobox(
            self.designer_sidebar,
            state="readonly",
            values=["command", "layer"],
            textvariable=self.designer_group_var,
            width=12,
        ).grid(row=1, column=1, sticky="ew", pady=3)
        ttk.Label(self.designer_sidebar, text="控制項").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=3)
        self.designer_control_combo = ttk.Combobox(
            self.designer_sidebar,
            state="readonly",
            textvariable=self.designer_control_var,
            width=18,
        )
        self.designer_control_combo.grid(row=2, column=1, columnspan=3, sticky="ew", pady=3)
        ttk.Button(self.designer_sidebar, text="套用控制項", command=self.apply_designer_control_settings).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(self.designer_sidebar, text="重設群組版面", command=self.reset_designer_group_layout).grid(row=3, column=2, columnspan=2, sticky="ew", padx=(8, 0), pady=(4, 0))

        self._labeled_entry(self.designer_sidebar, "文字", self.designer_text_var, 4, 0, width=18)
        self._labeled_entry(self.designer_sidebar, "X", self.designer_x_var, 5, 0, width=8)
        self._labeled_entry(self.designer_sidebar, "Y", self.designer_y_var, 5, 2, width=8)
        self._labeled_entry(self.designer_sidebar, "W", self.designer_w_var, 6, 0, width=8)
        self._labeled_entry(self.designer_sidebar, "H", self.designer_h_var, 6, 2, width=8)
        self._labeled_entry(self.designer_sidebar, "預覽寬", self.designer_surface_width_var, 7, 0, width=8)
        self._labeled_entry(self.designer_sidebar, "預覽高", self.designer_surface_height_var, 7, 2, width=8)

        self.designer_preview_frame = ttk.LabelFrame(self.designer_frame, text="整體 GUI 預覽", padding=6)
        self.designer_preview_frame.grid(row=0, column=1, sticky="nsew")
        self.designer_preview_frame.columnconfigure(0, weight=1)
        self.designer_preview_frame.rowconfigure(0, weight=1)

        self.designer_canvas = tk.Canvas(
            self.designer_preview_frame,
            width=int(self.designer_surface_width_var.get()),
            height=int(self.designer_surface_height_var.get()),
            bg="#F8FAFD",
            highlightthickness=1,
            highlightbackground="#D0D7E2",
        )
        self.designer_canvas.grid(row=0, column=0, sticky="nsew")
        self.designer_canvas.bind("<Button-1>", self.on_designer_canvas_down)
        self.designer_canvas.bind("<B1-Motion>", self.on_designer_canvas_drag)
        self.designer_canvas.bind("<ButtonRelease-1>", self.on_designer_canvas_up)

        self.body_frame = ttk.Frame(self)
        self.body_frame.grid(row=1, column=0, sticky="nsew")
        self.body_frame.rowconfigure(0, weight=1)

        self._build_left_panel()
        self._build_right_panel()
        self.designer_group_var.trace_add("write", lambda *_: self.on_designer_group_changed())
        self.designer_control_var.trace_add("write", lambda *_: self.on_designer_control_changed())

    def _build_left_panel(self) -> None:
        assert self.body_frame is not None
        self.left_panel = ttk.Frame(self.body_frame)
        self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.left_panel.columnconfigure(0, weight=1)
        self.left_panel.rowconfigure(0, weight=1)

        table_frame = ttk.LabelFrame(self.left_panel, text="Layer 編輯區", padding=8)
        table_frame.grid(row=0, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        tree_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL)
        self.layer_tree = ttk.Treeview(
            table_frame,
            columns=("layer", "type", "thickness", "e", "nu"),
            show="headings",
            height=14,
            yscrollcommand=tree_scroll.set,
        )
        tree_scroll.config(command=self.layer_tree.yview)
        for key, title, width, anchor in [
            ("layer", "層別", 55, tk.CENTER),
            ("type", "類型", 120, tk.CENTER),
            ("thickness", "厚度(um)", 85, tk.E),
            ("e", "E(GPa)", 85, tk.E),
            ("nu", "ν", 60, tk.E),
        ]:
            self.layer_tree.heading(key, text=title)
            self.layer_tree.column(key, width=width, anchor=anchor)
        self.layer_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll.grid(row=0, column=1, sticky="ns")
        self.layer_tree.bind("<<TreeviewSelect>>", self.on_select_layer)

        self.layer_action_row = ttk.Frame(table_frame)
        self.layer_action_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        for button_id, text, command in [
            ("add_layer", "新增層", self.add_layer),
            ("delete_layer", "刪除層", self.delete_layer),
            ("move_up", "上移", lambda: self.move_selected(-1)),
            ("move_down", "下移", lambda: self.move_selected(1)),
            ("reset_layers", "重設", self.reset_layers),
        ]:
            button = ttk.Button(self.layer_action_row, text=text, command=command)
            button.pack(side=tk.LEFT, padx=4)
            self.layer_action_buttons.append(button)
            self.layer_action_button_map[button_id] = button

        edit_frame = ttk.LabelFrame(self.left_panel, text="選取列編輯", padding=8)
        edit_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        for col in range(6):
            edit_frame.columnconfigure(col, weight=1 if col % 2 == 1 else 0)

        self._labeled_entry(edit_frame, "類型", self.edit_type_var, 0, 0)
        self._labeled_entry(edit_frame, "厚度(um)", self.edit_thickness_var, 0, 2)
        self._labeled_entry(edit_frame, "E(GPa)", self.edit_e_var, 1, 0)
        self._labeled_entry(edit_frame, "ν", self.edit_nu_var, 1, 2)
        self.apply_row_button = ttk.Button(edit_frame, text="套用到選取列", command=self.apply_row_edits)
        self.apply_row_button.grid(row=0, column=4, rowspan=2, padx=(12, 0))
        self.layer_action_button_map["apply_row_edits"] = self.apply_row_button

    def _build_right_panel(self) -> None:
        assert self.body_frame is not None
        self.right_panel = ttk.Frame(self.body_frame)
        self.right_panel.grid(row=0, column=1, sticky="nsew")
        self.right_panel.columnconfigure(0, weight=1)
        self.right_panel.rowconfigure(1, weight=1)
        self.right_panel.rowconfigure(2, weight=1)
        self.right_panel.rowconfigure(3, weight=0)

        self.command_row = ttk.Frame(self.right_panel)
        self.command_row.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        for button_id, text, command in [
            ("predict_current", "預測壽命", self.predict_current),
            ("add_current_to_batch", "加入結果清單", self.add_current_to_batch),
            ("clear_batch_results", "清空批次結果", self.clear_batch_results),
            ("copy_batch_table", "複製批次表格", self.copy_batch_table),
        ]:
            button = ttk.Button(self.command_row, text=text, command=command)
            button.pack(side=tk.LEFT, padx=4)
            self.command_buttons.append(button)
            self.command_button_map[button_id] = button

        self.visual_frame = ttk.LabelFrame(self.right_panel, text=self.layout_config["panels"]["visual_title"], padding=8)
        self.visual_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.visual_frame.columnconfigure(0, weight=1)
        self.visual_frame.rowconfigure(1, weight=1)

        self.canvas = tk.Canvas(self.visual_frame, width=360, height=220, bg="white", highlightthickness=1, highlightbackground="#D0D7E2")
        self.canvas.grid(row=0, column=0, sticky="ew")

        self.visual_lower_frame = ttk.Frame(self.visual_frame)
        self.visual_lower_frame.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        self.visual_lower_frame.columnconfigure(0, weight=1)
        self.visual_lower_frame.columnconfigure(1, weight=1)
        self.visual_lower_frame.rowconfigure(0, weight=1)

        self.result_container = ttk.LabelFrame(self.visual_lower_frame, text=self.layout_config["panels"]["result_title"], padding=6)
        self.result_container.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.result_container.columnconfigure(0, weight=1)
        self.result_container.rowconfigure(0, weight=1)

        result_scroll = ttk.Scrollbar(self.result_container, orient=tk.VERTICAL)
        self.result_table = ttk.Treeview(
            self.result_container,
            columns=("desc", "symbol", "value", "unit"),
            show="headings",
            height=10,
            yscrollcommand=result_scroll.set,
        )
        result_scroll.config(command=self.result_table.yview)
        for key, title, width, anchor in [
            ("desc", "說明", 180, tk.W),
            ("symbol", "符號", 85, tk.CENTER),
            ("value", "數值", 100, tk.E),
            ("unit", "單位", 60, tk.CENTER),
        ]:
            self.result_table.heading(key, text=title)
            self.result_table.column(key, width=width, anchor=anchor)
        self.result_table.grid(row=0, column=0, sticky="nsew")
        result_scroll.grid(row=0, column=1, sticky="ns")

        self.notes_frame = ttk.LabelFrame(self.visual_lower_frame, text="備註", padding=6)
        self.notes_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.notes_frame.columnconfigure(0, weight=1)
        self.notes_frame.rowconfigure(0, weight=1)
        self.notes_text = scrolledtext.ScrolledText(self.notes_frame, height=10, wrap=tk.WORD)
        self.notes_text.grid(row=0, column=0, sticky="nsew")

        self.batch_frame = ttk.LabelFrame(self.right_panel, text=self.layout_config["panels"]["batch_title"], padding=8)
        self.batch_frame.grid(row=2, column=0, sticky="nsew")
        self.batch_frame.columnconfigure(0, weight=1)
        self.batch_frame.rowconfigure(0, weight=1)

        batch_scroll = ttk.Scrollbar(self.batch_frame, orient=tk.VERTICAL)
        self.batch_tree = ttk.Treeview(
            self.batch_frame,
            columns=("sample", "life", "stress", "y0", "y", "stack"),
            show="headings",
            height=8,
            yscrollcommand=batch_scroll.set,
        )
        batch_scroll.config(command=self.batch_tree.yview)
        for key, title, width, anchor in [
            ("sample", "樣品", 90, tk.CENTER),
            ("life", "壽命(次)", 100, tk.E),
            ("stress", "應力(MPa)", 90, tk.E),
            ("y0", "y0(um)", 80, tk.E),
            ("y", "y(um)", 80, tk.E),
            ("stack", "疊構", 320, tk.W),
        ]:
            self.batch_tree.heading(key, text=title)
            self.batch_tree.column(key, width=width, anchor=anchor)
        self.batch_tree.grid(row=0, column=0, sticky="nsew")
        batch_scroll.grid(row=0, column=1, sticky="ns")

    def _labeled_entry(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.StringVar,
        row: int,
        column: int,
        *,
        width: int = 20,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=(0, 6), pady=3)
        ttk.Entry(parent, textvariable=variable, width=width).grid(row=row, column=column + 1, sticky="ew", pady=3)

    def browse_config(self) -> None:
        filename = filedialog.askopenfilename(
            title="選擇模型設定檔",
            initialdir=str((PINN_PROJECT_ROOT / "configs").resolve()),
            filetypes=[("YAML files", "*.yaml *.yml"), ("All files", "*.*")],
        )
        if filename:
            self.config_path_var.set(filename)

    def get_theory_options(self) -> dict:
        config_path = Path(self.config_path_var.get().strip())
        config = load_config(config_path)
        options = dict(config.get("theory", {}))
        options["cu_reference"] = "extreme_center"
        options["inner_side"] = self.inner_side_var.get().strip() or "下側"
        return options

    def _designer_groups(self) -> dict:
        designer = self.layout_config.setdefault("designer", json.loads(json.dumps(DEFAULT_LAYOUT["designer"])))
        return designer.setdefault("groups", json.loads(json.dumps(DEFAULT_LAYOUT["designer"]["groups"])))

    def _current_designer_group(self) -> str:
        group = self.designer_group_var.get().strip() or "command"
        if group not in self._designer_groups():
            group = "command"
            self.designer_group_var.set(group)
        return group

    def _button_map_for_group(self, group: str) -> dict[str, ttk.Button]:
        if group == "layer":
            return self.layer_action_button_map
        return self.command_button_map

    def _sync_designer_controls_from_layout(self) -> None:
        groups = self._designer_groups()
        group = self._current_designer_group()
        controls = list(groups.get(group, {}).keys())
        if self.designer_control_combo is not None:
            self.designer_control_combo.configure(values=controls)
        current = self.designer_control_var.get().strip()
        if current not in controls and controls:
            current = controls[0]
            self.designer_control_var.set(current)
        if not current:
            return
        cfg = groups[group][current]
        self.designer_text_var.set(str(cfg.get("text", current)))
        self.designer_x_var.set(str(int(cfg.get("x", 0))))
        self.designer_y_var.set(str(int(cfg.get("y", 0))))
        self.designer_w_var.set(str(int(cfg.get("w", 100))))
        self.designer_h_var.set(str(int(cfg.get("h", 30))))
        self.layout_config["designer"]["selected_group"] = group
        self.draw_designer_preview()

    def on_designer_group_changed(self) -> None:
        self._sync_designer_controls_from_layout()

    def on_designer_control_changed(self) -> None:
        self._sync_designer_controls_from_layout()

    def apply_designer_control_settings(self) -> None:
        group = self._current_designer_group()
        control = self.designer_control_var.get().strip()
        groups = self._designer_groups()
        if not control or control not in groups.get(group, {}):
            return
        groups[group][control] = {
            "text": self.designer_text_var.get().strip() or control,
            "x": int(float(self.designer_x_var.get())),
            "y": int(float(self.designer_y_var.get())),
            "w": max(int(float(self.designer_w_var.get())), 40),
            "h": max(int(float(self.designer_h_var.get())), 24),
        }
        self.layout_config["designer"]["enabled"] = bool(self.designer_enabled_var.get())
        self.layout_config["designer"]["surface_width"] = max(int(float(self.designer_surface_width_var.get())), 320)
        self.layout_config["designer"]["surface_height"] = max(int(float(self.designer_surface_height_var.get())), 60)
        self.apply_layout_config()
        self.draw_designer_preview()

    def reset_designer_group_layout(self) -> None:
        group = self._current_designer_group()
        self.layout_config["designer"]["groups"][group] = json.loads(json.dumps(DEFAULT_LAYOUT["designer"]["groups"][group]))
        self._sync_designer_controls_from_layout()
        self.apply_layout_config()

    def draw_designer_preview(self) -> None:
        if self.designer_canvas is None:
            return
        canvas = self.designer_canvas
        surface_width = max(int(float(self.designer_surface_width_var.get() or 560)), 320)
        surface_height = max(int(float(self.designer_surface_height_var.get() or 320)), 200)
        canvas.configure(width=surface_width, height=surface_height)
        canvas.delete("all")
        canvas.create_text(12, 12, text="左側改屬性；右側看整體 GUI。拖曳按鈕可移動，抓右下角可改大小。", anchor=tk.W, fill="#6A7480", font=("Arial", 9))

        margin = 18
        top_offset = 28
        body_x1 = margin
        body_y1 = top_offset + 12
        body_x2 = surface_width - margin
        body_y2 = surface_height - margin
        canvas.create_rectangle(body_x1, body_y1, body_x2, body_y2, outline="#B8C4D5", width=2, fill="#FFFFFF")

        left_weight = max(int(float(self.left_weight_var.get() or 5)), 1)
        right_weight = max(int(float(self.right_weight_var.get() or 4)), 1)
        total_weight = left_weight + right_weight
        gap = 14
        inner_x1 = body_x1 + 14
        inner_y1 = body_y1 + 14
        inner_x2 = body_x2 - 14
        inner_y2 = body_y2 - 14
        inner_w = inner_x2 - inner_x1
        inner_h = inner_y2 - inner_y1

        left_w = max(int(inner_w * left_weight / total_weight) - gap // 2, 180)
        right_w = inner_w - left_w - gap
        left_rect = (inner_x1, inner_y1, inner_x1 + left_w, inner_y2)
        right_rect = (left_rect[2] + gap, inner_y1, left_rect[2] + gap + right_w, inner_y2)

        canvas.create_rectangle(*left_rect, fill="#F8FBFF", outline="#C9D7E6")
        canvas.create_text(left_rect[0] + 8, left_rect[1] + 8, text="左側輸入區", anchor=tk.NW, fill="#4F657D", font=("Arial", 9, "bold"))
        canvas.create_rectangle(left_rect[0] + 10, left_rect[1] + 30, left_rect[2] - 10, left_rect[1] + int((left_rect[3] - left_rect[1]) * 0.68), fill="#FFFFFF", outline="#D7E1EC")
        canvas.create_text(left_rect[0] + 18, left_rect[1] + 36, text="Layer 編輯區", anchor=tk.NW, fill="#5A6E84", font=("Arial", 8))
        layer_region = {
            "x": left_rect[0] + 14,
            "y": left_rect[3] - 78,
            "w": max(left_rect[2] - left_rect[0] - 28, 120),
            "h": 40,
        }
        canvas.create_rectangle(layer_region["x"] - 4, layer_region["y"] - 4, layer_region["x"] + layer_region["w"] + 4, layer_region["y"] + layer_region["h"] + 4, fill="#EEF4FB", outline="#CAD6E2")
        canvas.create_text(layer_region["x"], layer_region["y"] - 8, text="Layer 操作列", anchor=tk.SW, fill="#5A6E84", font=("Arial", 8))

        canvas.create_rectangle(*right_rect, fill="#FDFEFF", outline="#C9D7E6")
        canvas.create_text(right_rect[0] + 8, right_rect[1] + 8, text="右側結果區", anchor=tk.NW, fill="#4F657D", font=("Arial", 9, "bold"))
        command_top = right_rect[1] + 28 if self.command_bar_position_var.get() != "bottom" else right_rect[3] - 70
        command_region = {
            "x": right_rect[0] + 14,
            "y": command_top,
            "w": max(right_rect[2] - right_rect[0] - 28, 120),
            "h": 44,
        }
        canvas.create_rectangle(command_region["x"] - 4, command_region["y"] - 4, command_region["x"] + command_region["w"] + 4, command_region["y"] + command_region["h"] + 4, fill="#EEF4FB", outline="#CAD6E2")
        canvas.create_text(command_region["x"], command_region["y"] - 8, text="右側操作列", anchor=tk.SW, fill="#5A6E84", font=("Arial", 8))

        visual_top = command_region["y"] + command_region["h"] + 18 if self.command_bar_position_var.get() != "bottom" else right_rect[1] + 28
        visual_height = min(max(int(float(self.visual_canvas_height_var.get() or 220)), 120), max(int((right_rect[3] - right_rect[1]) * 0.42), 120))
        if bool(self.show_visual_var.get()):
            canvas.create_rectangle(right_rect[0] + 12, visual_top, right_rect[2] - 12, visual_top + visual_height, fill="#FFFFFF", outline="#D7E1EC")
            canvas.create_text(right_rect[0] + 18, visual_top + 6, text=self.visual_title_var.get().strip() or "疊構與中性層示意", anchor=tk.NW, fill="#5A6E84", font=("Arial", 8))
            result_top = visual_top + visual_height + 12
        else:
            result_top = right_rect[1] + 28

        if bool(self.show_batch_var.get()):
            batch_h = 64
            canvas.create_rectangle(right_rect[0] + 12, right_rect[3] - batch_h - 12, right_rect[2] - 12, right_rect[3] - 12, fill="#FFFFFF", outline="#D7E1EC")
            canvas.create_text(right_rect[0] + 18, right_rect[3] - batch_h - 6, text=self.batch_title_var.get().strip() or "批次比較結果", anchor=tk.SW, fill="#5A6E84", font=("Arial", 8))
            batch_top_limit = right_rect[3] - batch_h - 22
        else:
            batch_top_limit = right_rect[3] - 12

        canvas.create_rectangle(right_rect[0] + 12, result_top, right_rect[2] - 12, batch_top_limit, fill="#FFFFFF", outline="#D7E1EC")
        canvas.create_text(right_rect[0] + 18, result_top + 6, text=self.result_title_var.get().strip() or "單筆結果", anchor=tk.NW, fill="#5A6E84", font=("Arial", 8))

        self.designer_group_regions = {
            "command": command_region,
            "layer": layer_region,
        }

        selected_group = self._current_designer_group()
        selected_control = self.designer_control_var.get().strip()
        local_surface_w = max(int(float(self.designer_surface_width_var.get() or 560)), 320)
        local_surface_h = max(int(float(self.designer_surface_height_var.get() or 90)), 60)
        for group, region in self.designer_group_regions.items():
            items = self._designer_groups().get(group, {})
            scale_x = region["w"] / local_surface_w
            scale_y = region["h"] / local_surface_h
            for control_id, cfg in items.items():
                x = region["x"] + int(cfg.get("x", 0) * scale_x)
                y = region["y"] + int(cfg.get("y", 0) * scale_y)
                w = max(int(cfg.get("w", 100) * scale_x), 26)
                h = max(int(cfg.get("h", 30) * scale_y), 18)
                active = group == selected_group and control_id == selected_control
                fill = "#DDEAFB" if not active else "#B9D8FF"
                outline = "#7AA7E0" if not active else "#2D6CDF"
                tags = (f"group:{group}", f"btn:{control_id}")
                canvas.create_rectangle(x, y, x + w, y + h, fill=fill, outline=outline, width=2, tags=tags)
                canvas.create_text(x + w / 2, y + h / 2, text=str(cfg.get("text", control_id)), font=("Arial", 8), tags=tags)
                if group == selected_group:
                    handle_tags = (f"group:{group}", f"handle:{control_id}")
                    canvas.create_rectangle(x + w - 8, y + h - 8, x + w, y + h, fill=outline, outline=outline, tags=handle_tags)

    def on_designer_canvas_down(self, event) -> None:
        if self.designer_canvas is None:
            return
        item = self.designer_canvas.find_closest(event.x, event.y)
        tags = self.designer_canvas.gettags(item)
        control_id = None
        group = None
        mode = "move"
        for tag in tags:
            if tag.startswith("group:"):
                group = tag.split(":", 1)[1]
            if tag.startswith("btn:"):
                control_id = tag.split(":", 1)[1]
                mode = "move"
            if tag.startswith("handle:"):
                control_id = tag.split(":", 1)[1]
                mode = "resize"
        if control_id is None or group is None:
            return
        self.designer_group_var.set(group)
        self.designer_control_var.set(control_id)
        cfg = self._designer_groups()[group][control_id]
        region = self.designer_group_regions.get(group, {"x": 0, "y": 0, "w": 1, "h": 1})
        local_surface_w = max(int(float(self.designer_surface_width_var.get() or 560)), 320)
        local_surface_h = max(int(float(self.designer_surface_height_var.get() or 90)), 60)
        scale_x = region["w"] / local_surface_w
        scale_y = region["h"] / local_surface_h
        self.designer_drag_state = {
            "group": group,
            "mode": mode,
            "start_x": event.x,
            "start_y": event.y,
            "orig_x": int(cfg.get("x", 0)),
            "orig_y": int(cfg.get("y", 0)),
            "orig_w": int(cfg.get("w", 100)),
            "orig_h": int(cfg.get("h", 30)),
            "scale_x": scale_x if scale_x > 0 else 1.0,
            "scale_y": scale_y if scale_y > 0 else 1.0,
        }

    def on_designer_canvas_drag(self, event) -> None:
        if not self.designer_drag_state:
            return
        group = str(self.designer_drag_state.get("group", self._current_designer_group()))
        control = self.designer_control_var.get().strip()
        if not control:
            return
        cfg = self._designer_groups()[group][control]
        dx = (event.x - int(self.designer_drag_state["start_x"])) / float(self.designer_drag_state.get("scale_x", 1.0))
        dy = (event.y - int(self.designer_drag_state["start_y"])) / float(self.designer_drag_state.get("scale_y", 1.0))
        if self.designer_drag_state["mode"] == "resize":
            cfg["w"] = max(int(self.designer_drag_state["orig_w"]) + dx, 40)
            cfg["h"] = max(int(self.designer_drag_state["orig_h"]) + dy, 24)
        else:
            cfg["x"] = max(int(self.designer_drag_state["orig_x"]) + dx, 0)
            cfg["y"] = max(int(self.designer_drag_state["orig_y"]) + dy, 0)
        self.designer_x_var.set(str(int(cfg["x"])))
        self.designer_y_var.set(str(int(cfg["y"])))
        self.designer_w_var.set(str(int(cfg["w"])))
        self.designer_h_var.set(str(int(cfg["h"])))
        self.apply_layout_config()
        self.draw_designer_preview()

    def on_designer_canvas_up(self, _event) -> None:
        self.designer_drag_state = None

    def build_layout_config_from_ui(self) -> dict:
        left_weight = int(float(self.left_weight_var.get()))
        right_weight = int(float(self.right_weight_var.get()))
        visual_canvas_height = int(float(self.visual_canvas_height_var.get()))
        result_table_height = int(float(self.result_table_height_var.get()))
        batch_table_height = int(float(self.batch_table_height_var.get()))
        command_button_width = int(float(self.command_button_width_var.get()))
        layer_action_button_width = int(float(self.layer_action_button_width_var.get()))
        designer_surface_width = int(float(self.designer_surface_width_var.get()))
        designer_surface_height = int(float(self.designer_surface_height_var.get()))
        geometry = self.window_geometry_var.get().strip()
        if "x" not in geometry.lower():
            raise ValueError("視窗尺寸請用例如 1480x940 的格式。")
        return {
            "shell": {
                "window_title": self.window_title_var.get().strip() or DEFAULT_LAYOUT["shell"]["window_title"],
                "window_geometry": geometry,
            },
            "panels": {
                "left_weight": max(left_weight, 1),
                "right_weight": max(right_weight, 1),
                "show_visual_panel": bool(self.show_visual_var.get()),
                "show_batch_panel": bool(self.show_batch_var.get()),
                "show_notes_panel": bool(self.show_notes_var.get()),
                "command_bar_position": self.command_bar_position_var.get().strip() or DEFAULT_LAYOUT["panels"]["command_bar_position"],
                "command_bar_orientation": self.command_bar_orientation_var.get().strip() or DEFAULT_LAYOUT["panels"]["command_bar_orientation"],
                "command_button_width": max(command_button_width, 6),
                "layer_action_button_width": max(layer_action_button_width, 6),
                "visual_title": self.visual_title_var.get().strip() or DEFAULT_LAYOUT["panels"]["visual_title"],
                "result_title": self.result_title_var.get().strip() or DEFAULT_LAYOUT["panels"]["result_title"],
                "batch_title": self.batch_title_var.get().strip() or DEFAULT_LAYOUT["panels"]["batch_title"],
                "visual_canvas_height": max(visual_canvas_height, 120),
                "result_table_height": max(result_table_height, 4),
                "batch_table_height": max(batch_table_height, 4),
            },
            "designer": {
                "enabled": bool(self.designer_enabled_var.get()),
                "surface_width": max(designer_surface_width, 320),
                "surface_height": max(designer_surface_height, 60),
                "selected_group": self._current_designer_group(),
                "groups": json.loads(json.dumps(self._designer_groups())),
            },
        }

    def apply_layout_config(self) -> None:
        top = self.winfo_toplevel()
        shell = self.layout_config["shell"]
        panels = self.layout_config["panels"]
        designer = self.layout_config["designer"]
        top.title(shell["window_title"])
        top.geometry(shell["window_geometry"])

        assert self.body_frame is not None and self.visual_frame is not None and self.batch_frame is not None
        assert self.result_container is not None and self.notes_frame is not None and self.visual_lower_frame is not None
        assert self.canvas is not None and self.result_table is not None and self.batch_tree is not None
        assert self.command_row is not None
        self.body_frame.columnconfigure(0, weight=int(panels["left_weight"]))
        self.body_frame.columnconfigure(1, weight=int(panels["right_weight"]))

        if panels["show_visual_panel"]:
            self.visual_frame.grid()
        else:
            self.visual_frame.grid_remove()

        if panels["show_batch_panel"]:
            self.batch_frame.grid()
        else:
            self.batch_frame.grid_remove()

        if panels["command_bar_position"] == "bottom":
            self.command_row.grid_configure(row=3, pady=(10, 0))
        else:
            self.command_row.grid_configure(row=0, pady=(0, 10))

        if panels["show_notes_panel"]:
            self.notes_frame.grid()
            self.result_container.grid_configure(column=0, columnspan=1, padx=(0, 6))
        else:
            self.notes_frame.grid_remove()
            self.result_container.grid_configure(column=0, columnspan=2, padx=(0, 0))

        self._apply_button_layout()
        self.visual_frame.configure(text=panels["visual_title"])
        self.result_container.configure(text=panels["result_title"])
        self.batch_frame.configure(text=panels["batch_title"])
        self.canvas.configure(height=int(panels["visual_canvas_height"]))
        self.result_table.configure(height=int(panels["result_table_height"]))
        self.batch_tree.configure(height=int(panels["batch_table_height"]))
        if self.designer_canvas is not None:
            self.designer_canvas.configure(
                width=int(designer["surface_width"]),
                height=int(designer["surface_height"]),
            )
            self.draw_designer_preview()

    def _apply_button_layout(self) -> None:
        panels = self.layout_config["panels"]
        designer = self.layout_config["designer"]
        orientation = panels.get("command_bar_orientation", "horizontal")
        command_width = int(panels.get("command_button_width", 12))
        layer_width = int(panels.get("layer_action_button_width", 8))
        if bool(designer.get("enabled", True)):
            self._apply_designer_buttons("command", self.command_row, self.command_button_map)
            self._apply_designer_buttons("layer", self.layer_action_row, self.layer_action_button_map)
        else:
            if self.command_row is not None:
                self.command_row.grid_propagate(True)
            if self.layer_action_row is not None:
                self.layer_action_row.grid_propagate(True)

            for button in self.command_buttons:
                button.place_forget()
                button.pack_forget()
                button.configure(width=command_width)
                if orientation == "vertical":
                    button.pack(side=tk.TOP, fill=tk.X, pady=3)
                else:
                    button.pack(side=tk.LEFT, padx=4)

            for button in self.layer_action_buttons:
                button.place_forget()
                button.pack_forget()
                button.configure(width=layer_width)
                button.pack(side=tk.LEFT, padx=4)

            if self.apply_row_button is not None:
                self.apply_row_button.configure(text=self._designer_groups()["layer"]["apply_row_edits"]["text"], width=max(layer_width + 2, 10))

    def _apply_designer_buttons(self, group: str, container: ttk.Frame | None, button_map: dict[str, ttk.Button]) -> None:
        if container is None:
            return
        groups = self._designer_groups()
        cfg_group = groups.get(group, {})
        if not cfg_group:
            return
        container.grid_propagate(False)
        surface_height = max(
            int(self.layout_config["designer"].get("surface_height", 90)),
            max(int(cfg.get("y", 0)) + int(cfg.get("h", 30)) + 12 for cfg in cfg_group.values()),
        )
        container.configure(height=surface_height)
        for button_id, button in button_map.items():
            cfg = cfg_group.get(button_id)
            button.pack_forget()
            button.place_forget()
            if cfg is None:
                continue
            button.configure(text=str(cfg.get("text", button_id)))
            button.place(
                x=int(cfg.get("x", 0)),
                y=int(cfg.get("y", 0)),
                width=int(cfg.get("w", 100)),
                height=int(cfg.get("h", 30)),
            )

    def apply_layout_settings_from_ui(self) -> None:
        try:
            self.layout_config = self.build_layout_config_from_ui()
            save_layout_config(self.layout_config_path, self.layout_config)
            self.apply_layout_config()
            messagebox.showinfo("完成", f"介面設定已儲存：\n{self.layout_config_path}")
        except Exception as exc:
            messagebox.showerror("錯誤", f"套用介面設定失敗：\n{exc}")

    def sync_to_pinn_project(self) -> None:
        try:
            self.layout_config = self.build_layout_config_from_ui()
            save_layout_config(self.layout_config_path, self.layout_config)
            save_layout_config(PINN_SYNC_LAYOUT_PATH, self.layout_config)

            launcher = f'''from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

GUI_ADJUSTER_ROOT = Path(r"{GUI_ADJUSTER_ROOT}")
if str(GUI_ADJUSTER_ROOT) not in sys.path:
    sys.path.insert(0, str(GUI_ADJUSTER_ROOT))

from gui_workbench import WorkbenchShell
from projects.fpc_life.project_gui import FpcLifeAdapter


def main() -> None:
    root = tk.Tk()
    adapter = FpcLifeAdapter(layout_config_path=Path(r"{PINN_SYNC_LAYOUT_PATH}"))
    WorkbenchShell(root, [adapter])
    root.mainloop()


if __name__ == "__main__":
    main()
'''
            PINN_SYNC_LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
            PINN_SYNC_LAUNCHER_PATH.write_text(launcher, encoding="utf-8")
            messagebox.showinfo(
                "完成",
                "已同步到 PINN 專案。\n\n"
                f"版面設定：{PINN_SYNC_LAYOUT_PATH}\n"
                f"啟動檔：{PINN_SYNC_LAUNCHER_PATH}",
            )
        except Exception as exc:
            messagebox.showerror("錯誤", f"同步到 PINN 專案失敗：\n{exc}")

    def refresh_layer_tree(self) -> None:
        assert self.layer_tree is not None
        for item in self.layer_tree.get_children():
            self.layer_tree.delete(item)
        for row in self.layers:
            self.layer_tree.insert(
                "",
                tk.END,
                iid=str(row["layer"]),
                values=(
                    row["layer"],
                    row["type"],
                    f"{float(row['thickness']):.3f}",
                    f"{float(row['young_modulus']):.3f}",
                    f"{float(row['poisson_ratio']):.3f}",
                ),
            )

    def on_select_layer(self, _event=None) -> None:
        item = self.selected_item()
        if item is None:
            return
        row = self.layers[item]
        self.edit_type_var.set(str(row["type"]))
        self.edit_thickness_var.set(str(row["thickness"]))
        self.edit_e_var.set(str(row["young_modulus"]))
        self.edit_nu_var.set(str(row["poisson_ratio"]))

    def selected_item(self) -> int | None:
        assert self.layer_tree is not None
        selection = self.layer_tree.selection()
        if not selection:
            return None
        layer_id = int(selection[0])
        for index, row in enumerate(self.layers):
            if int(row["layer"]) == layer_id:
                return index
        return None

    def renumber_layers(self) -> None:
        for idx, row in enumerate(self.layers, start=1):
            row["layer"] = idx

    def apply_row_edits(self) -> None:
        index = self.selected_item()
        if index is None:
            messagebox.showwarning("提醒", "請先在左側選取要修改的 layer。")
            return
        try:
            self.layers[index]["type"] = self.edit_type_var.get().strip()
            self.layers[index]["thickness"] = float(self.edit_thickness_var.get())
            self.layers[index]["young_modulus"] = float(self.edit_e_var.get())
            self.layers[index]["poisson_ratio"] = float(self.edit_nu_var.get())
        except ValueError as exc:
            messagebox.showerror("錯誤", f"欄位格式有誤：\n{exc}")
            return
        self.refresh_layer_tree()
        self.update_preview()

    def add_layer(self) -> None:
        self.layers.append(
            {
                "layer": len(self.layers) + 1,
                "type": "FCCL-CU",
                "thickness": 12.0,
                "young_modulus": 76.0,
                "poisson_ratio": 0.35,
            }
        )
        self.refresh_layer_tree()
        self.update_preview()

    def delete_layer(self) -> None:
        index = self.selected_item()
        if index is None:
            messagebox.showwarning("提醒", "請先選取要刪除的 layer。")
            return
        del self.layers[index]
        self.renumber_layers()
        self.refresh_layer_tree()
        self.update_preview()

    def move_selected(self, offset: int) -> None:
        index = self.selected_item()
        if index is None:
            return
        target = index + offset
        if target < 0 or target >= len(self.layers):
            return
        self.layers[index], self.layers[target] = self.layers[target], self.layers[index]
        self.renumber_layers()
        self.refresh_layer_tree()
        assert self.layer_tree is not None
        self.layer_tree.selection_set(str(self.layers[target]["layer"]))
        self.update_preview()

    def reset_layers(self) -> None:
        self.layers = [row.copy() for row in self.default_layers]
        self.refresh_layer_tree()
        self.update_preview()

    def set_result_rows(self, rows: list[tuple[str, str, str, str]]) -> None:
        assert self.result_table is not None
        for item in self.result_table.get_children():
            self.result_table.delete(item)
        for row in rows:
            self.result_table.insert("", tk.END, values=row)

    def write_notes(self, text: str) -> None:
        assert self.notes_text is not None
        self.notes_text.configure(state=tk.NORMAL)
        self.notes_text.delete("1.0", tk.END)
        self.notes_text.insert("1.0", text)
        self.notes_text.configure(state=tk.DISABLED)

    def update_preview(self) -> None:
        try:
            theory = compute_order_sensitive_theory_from_layers(
                self.layers,
                bend_radius_mm=float(self.radius_var.get()),
                use_plane_strain_modulus=bool(self.get_theory_options().get("use_plane_strain_modulus", True)),
                cu_reference="extreme_center",
                inner_side=self.inner_side_var.get(),
            )
            self.latest_theory_snapshot = theory
            self.current_stack_text = theory["stack_top_to_bottom"]
            rows = [
                ("模型銅層基準", "ref", theory["cu_reference_detail_label"], ""),
                ("內彎半徑", "r", f"{float(self.radius_var.get()):.4f}", "mm"),
                ("內側到中性層距離", "y0", f"{theory['y0_inner_mm'] * 1000:.3f}", "um"),
                ("中性層位置", "NA", f"{theory['neutral_axis_theory'] * 1000:.3f}", "um"),
                ("代表銅層到中性層距離", "y", f"{theory['cu_dist_to_na'] * 1000:.3f}", "um"),
                ("代表銅層理論應變", "eps_cu", f"{theory['cu_strain_theory'] * 100:.4f}", "%"),
                ("銅層理論應力", "sigma_cu", f"{theory['cu_stress_theory_mpa']:.2f}", "MPa"),
            ]
            self.set_result_rows(rows)
            self.write_notes(
                f"目前疊構（上 -> 下）\n{self.current_stack_text}\n\n"
                "這裡先顯示理論預覽。按下「預測壽命」後，會帶入模型輸出。"
            )
            self.draw_stack_diagram(theory)
        except Exception as exc:
            self.latest_theory_snapshot = None
            self.set_result_rows([])
            self.write_notes(f"理論預覽更新失敗：\n{exc}")
            self.draw_stack_diagram(None)

    def draw_stack_diagram(self, theory: dict | None) -> None:
        assert self.canvas is not None
        canvas = self.canvas
        canvas.delete("all")
        width = int(canvas.cget("width"))
        height = int(canvas.cget("height"))
        canvas.create_text(width / 2, 12, text="上", fill="#666666", font=("Arial", 9))
        canvas.create_text(width / 2, height - 12, text="下", fill="#666666", font=("Arial", 9))

        total_thickness_um = sum(max(float(layer["thickness"]), 0.0) for layer in self.layers)
        if total_thickness_um <= 0:
            canvas.create_text(width / 2, height / 2, text="沒有可畫的 layer", fill="#888888")
            return

        left = 36
        top = 24
        bottom = height - 24
        stack_width = 120
        scale = (bottom - top) / total_thickness_um
        colors = {
            "CVL-PI": "#A9D6F5",
            "CVL-AD": "#F9C74F",
            "FCCL-CU": "#F8961E",
            "FCCL-PI": "#BDB2FF",
            "PI": "#BDB2FF",
            "CU": "#F8961E",
            "AD": "#F9C74F",
        }
        current_top_um = 0.0
        copper_centers: list[float] = []
        for layer in self.layers:
            y1 = top + current_top_um * scale
            y2 = top + (current_top_um + float(layer["thickness"])) * scale
            fill = colors.get(str(layer["type"]), "#D9D9D9")
            canvas.create_rectangle(left, y1, left + stack_width, y2, fill=fill, outline="#666666")
            canvas.create_text(left + stack_width / 2, (y1 + y2) / 2, text=str(layer["type"]), font=("Arial", 8))
            canvas.create_text(left + stack_width + 70, (y1 + y2) / 2, text=f"{float(layer['thickness']):.1f} um", anchor=tk.W, font=("Arial", 8))
            if "CU" in str(layer["type"]).upper():
                copper_centers.append(current_top_um + float(layer["thickness"]) / 2.0)
            current_top_um += float(layer["thickness"])

        if theory:
            na_from_top_um = total_thickness_um - theory["neutral_axis_theory"] * 1000.0
            na_y = top + na_from_top_um * scale
            canvas.create_line(left - 10, na_y, left + stack_width + 90, na_y, fill="#D62828", width=2, dash=(6, 3))
            canvas.create_text(left + stack_width + 95, na_y, text="NA", fill="#D62828", anchor=tk.W, font=("Arial", 9, "bold"))
            for center_top_um in copper_centers:
                center_y = top + center_top_um * scale
                canvas.create_oval(left - 5, center_y - 5, left + 5, center_y + 5, fill="#0B6E4F", outline="#0B6E4F")
                canvas.create_text(left - 8, center_y, text="Cu", anchor=tk.E, fill="#0B6E4F", font=("Arial", 8, "bold"))
            inner_label = "內側"
            if theory.get("inner_side_label") == "上側":
                canvas.create_text(left + stack_width / 2, top - 8, text=inner_label, fill="#7A7A7A", font=("Arial", 8))
            else:
                canvas.create_text(left + stack_width / 2, bottom + 8, text=inner_label, fill="#7A7A7A", font=("Arial", 8))

    def predict_current(self) -> None:
        try:
            sample_id = self.sample_id_var.get().strip() or "GUI_TEST"
            sim_stress_raw = self.sim_stress_var.get().strip()
            sim_stress_mpa = None if sim_stress_raw == "" else float(sim_stress_raw)
            row = predict_layers(
                layers=self.layers,
                bend_radius_mm=float(self.radius_var.get()),
                sample_id=sample_id,
                config_path=self.config_path_var.get().strip(),
                sim_stress_mpa=sim_stress_mpa,
                theory_options=self.get_theory_options(),
                output_dir=WORKBENCH_OUTPUT_DIR,
            )
            self.latest_prediction_row = row
            self.current_stack_text = str(row.get("stack_top_to_bottom", " > ".join(str(layer["type"]) for layer in self.layers)))
            rows = [
                ("模型銅層基準", "ref", str(row.get("cu_reference_detail_label", "")), ""),
                ("預測 log 壽命", "log10(N)", f"{float(row['pred_log_life']):.4f}", "[-]"),
                ("預測壽命", "N", f"{float(row['pred_life_cycles']):,.2f}", "次"),
                ("內彎半徑", "r", f"{float(row['bend_radius']):.4f}", "mm"),
                ("內側到中性層距離", "y0", f"{float(row['y0_inner_mm']) * 1000:.3f}", "um"),
                ("中性層位置", "NA", f"{float(row['neutral_axis_theory'])*1000:.3f}", "um"),
                ("代表銅層到中性層距離", "y", f"{float(row['cu_dist_to_na'])*1000:.3f}", "um"),
                ("代表銅層理論應變", "eps_cu", f"{float(row['cu_strain_theory'])*100:.4f}", "%"),
                ("銅層理論應力", "sigma_cu", f"{float(row['cu_stress_theory_mpa']):.2f}", "MPa"),
            ]
            self.set_result_rows(rows)
            self.predict_output_path = Path(str(row["output_csv"]))
            self.write_notes(
                "目前疊構（上 -> 下）\n"
                f"{self.current_stack_text}\n\n"
                "[檔案]\n"
                f"ID       : {sample_id}\n"
                f"In CSV   : {row.get('input_csv', '')}\n"
                f"Out CSV  : {row.get('output_csv', '')}"
            )
        except Exception as exc:
            self.latest_prediction_row = None
            messagebox.showerror("錯誤", f"預測失敗：\n{exc}")

    def refresh_batch_tree(self) -> None:
        assert self.batch_tree is not None
        for item in self.batch_tree.get_children():
            self.batch_tree.delete(item)
        for record in self.batch_results:
            self.batch_tree.insert(
                "",
                tk.END,
                values=(record["sample"], record["life"], record["stress"], record["y0"], record["y"], record["stack"]),
            )

    def add_current_to_batch(self) -> None:
        if not self.latest_prediction_row:
            messagebox.showwarning("提醒", "請先完成一次壽命預測。")
            return
        row = self.latest_prediction_row
        self.batch_results.append(
            {
                "sample": str(row.get("sample_id", self.sample_id_var.get().strip())),
                "life": f"{float(row.get('pred_life_cycles', 0.0)):,.2f}",
                "stress": f"{float(row.get('cu_stress_theory_mpa', 0.0)):.2f}",
                "y0": f"{float(row.get('y0_inner_mm', 0.0))*1000:.3f}",
                "y": f"{float(row.get('cu_dist_to_na', 0.0))*1000:.3f}",
                "stack": self.current_stack_text,
            }
        )
        self.refresh_batch_tree()

    def clear_batch_results(self) -> None:
        self.batch_results = []
        self.refresh_batch_tree()

    def copy_batch_table(self) -> None:
        if not self.batch_results:
            messagebox.showwarning("提醒", "目前沒有批次結果可複製。")
            return
        lines = ["樣品\t壽命(次)\t應力(MPa)\ty0(um)\ty(um)\t疊構"]
        for row in self.batch_results:
            lines.append("\t".join([row["sample"], row["life"], row["stress"], row["y0"], row["y"], row["stack"]]))
        self.clipboard_clear()
        self.clipboard_append("\n".join(lines))
        self.update()
        messagebox.showinfo("完成", "批次表格已複製到剪貼簿。")
