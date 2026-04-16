from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from gui_workbench.adapter import ProjectAdapter


class WorkbenchShell:
    def __init__(self, root: tk.Tk, adapters: list[ProjectAdapter]):
        self.root = root
        self.adapters = {adapter.descriptor.key: adapter for adapter in adapters}
        self.adapter_order = [adapter.descriptor.key for adapter in adapters]
        self.current_adapter_key = tk.StringVar(value=self.adapter_order[0] if self.adapter_order else "")
        self.current_frame: ttk.Frame | None = None
        self.edit_menu: tk.Menu | None = None
        self.project_menu: tk.Menu | None = None
        self.help_menu: tk.Menu | None = None

        self._configure_theme()
        self.root.title("Codex GUI Workbench")
        screen_w = max(960, self.root.winfo_screenwidth())
        screen_h = max(640, self.root.winfo_screenheight())
        window_w = min(1260, max(940, screen_w - 80))
        window_h = min(740, max(600, screen_h - 100))
        window_w = min(window_w, screen_w - 24)
        window_h = min(window_h, screen_h - 48)
        self.root.geometry(f"{window_w}x{window_h}")
        self.root.minsize(min(window_w, 1020), min(window_h, 620))

        self._build_shell()
        self._load_current_adapter()

    def _configure_theme(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")

        self.root.configure(background="#eef3f9")
        style.configure("Surface.TFrame", background="#eef3f9")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("AccentCard.TFrame", background="#0f4c81")
        style.configure("InfoCard.TFrame", background="#eaf2ff")
        style.configure("HeroTitle.TLabel", background="#ffffff", foreground="#162032", font=("Segoe UI", 20, "bold"))
        style.configure("ShellTitle.TLabel", background="#ffffff", foreground="#162032", font=("Segoe UI", 15, "bold"))
        style.configure("SectionTitle.TLabel", background="#ffffff", foreground="#162032", font=("Segoe UI", 14, "bold"))
        style.configure("Subtle.TLabel", background="#ffffff", foreground="#53627a", font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background="#ffffff", foreground="#5b6578", font=("Segoe UI", 9))
        style.configure("ShellMeta.TLabel", background="#ffffff", foreground="#64748b", font=("Segoe UI", 9))
        style.configure("CardTitle.TLabel", background="#ffffff", foreground="#162032", font=("Segoe UI", 11, "bold"))
        style.configure("AccentEyebrow.TLabel", background="#0f4c81", foreground="#c7e2ff", font=("Segoe UI", 9, "bold"))
        style.configure("AccentValue.TLabel", background="#0f4c81", foreground="#ffffff", font=("Segoe UI", 12, "bold"))
        style.configure("InfoTitle.TLabel", background="#eaf2ff", foreground="#36506b", font=("Segoe UI", 8, "bold"))
        style.configure("InfoValue.TLabel", background="#eaf2ff", foreground="#162032", font=("Segoe UI", 10, "bold"))
        style.configure("InfoBody.TLabel", background="#eaf2ff", foreground="#475569", font=("Segoe UI", 9))
        style.configure("InfoAccent.TLabel", background="#eaf2ff", foreground="#1d4ed8", font=("Segoe UI", 9, "bold"))

        style.configure("TLabelFrame", background="#ffffff", bordercolor="#d3dde8", relief="solid")
        style.configure("TLabelFrame.Label", background="#ffffff", foreground="#162032", font=("Segoe UI", 10, "bold"))
        style.configure("TLabel", background="#ffffff", foreground="#162032")
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=4)
        style.configure("Treeview", rowheight=24)

        style.configure(
            "TButton",
            padding=(12, 8),
            background="#2563eb",
            foreground="#ffffff",
            borderwidth=0,
            focusthickness=0,
            font=("Segoe UI", 10, "bold"),
        )
        style.map("TButton", background=[("active", "#1d4ed8"), ("pressed", "#1e40af")])

        style.configure(
            "Secondary.TButton",
            padding=(12, 8),
            background="#e8edf5",
            foreground="#162032",
            borderwidth=0,
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Secondary.TButton", background=[("active", "#d8e1ee"), ("pressed", "#cbd6e6")])

        style.configure(
            "Danger.TButton",
            padding=(12, 8),
            background="#dc2626",
            foreground="#ffffff",
            borderwidth=0,
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Danger.TButton", background=[("active", "#b91c1c"), ("pressed", "#991b1b")])

        style.configure(
            "Slim.TButton",
            padding=(8, 5),
            background="#e8edf5",
            foreground="#162032",
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Slim.TButton", background=[("active", "#d8e1ee"), ("pressed", "#cbd6e6")])

        style.configure(
            "IconTile.TButton",
            padding=(10, 10),
            background="#f8fbff",
            foreground="#162032",
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
            anchor="center",
        )
        style.map("IconTile.TButton", background=[("active", "#e8f0ff"), ("pressed", "#dbeafe")])

        style.configure(
            "IconTool.TButton",
            padding=(7, 7),
            background="#ffffff",
            foreground="#162032",
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map("IconTool.TButton", background=[("active", "#edf4ff"), ("pressed", "#dbeafe")])

    def _build_shell(self) -> None:
        self._build_menu_bar()

        root_frame = ttk.Frame(self.root, style="Surface.TFrame", padding=10)
        root_frame.pack(fill=tk.BOTH, expand=True)
        root_frame.columnconfigure(0, weight=1)
        root_frame.rowconfigure(0, weight=1)

        self.content_host = ttk.Frame(root_frame, style="Surface.TFrame")
        self.content_host.grid(row=0, column=0, sticky="nsew")
        self.content_host.columnconfigure(0, weight=1)
        self.content_host.rowconfigure(0, weight=1)

    def _build_menu_bar(self) -> None:
        menu_bar = tk.Menu(self.root)

        file_menu = tk.Menu(menu_bar, tearoff=False)
        file_menu.add_command(label="Reload Current Workspace", command=self._load_current_adapter)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menu_bar.add_cascade(label="File", menu=file_menu)

        self.edit_menu = tk.Menu(menu_bar, tearoff=False)
        menu_bar.add_cascade(label="Edit", menu=self.edit_menu)
        self._rebuild_edit_menu()

        self.project_menu = tk.Menu(menu_bar, tearoff=False)
        menu_bar.add_cascade(label="Project", menu=self.project_menu)
        self._rebuild_project_menu()

        workspace_menu = tk.Menu(menu_bar, tearoff=False)
        for adapter_key in self.adapter_order:
            adapter = self.adapters.get(adapter_key)
            if adapter is None:
                continue
            workspace_menu.add_radiobutton(
                label=adapter.descriptor.title,
                value=adapter_key,
                variable=self.current_adapter_key,
                command=self._load_current_adapter,
            )
        menu_bar.add_cascade(label="Workspace", menu=workspace_menu)

        self.help_menu = tk.Menu(menu_bar, tearoff=False)
        menu_bar.add_cascade(label="Help", menu=self.help_menu)
        self._rebuild_help_menu()

        self.root.config(menu=menu_bar)

    def _show_about(self) -> None:
        adapter_key = self.current_adapter_key.get()
        adapter = self.adapters.get(adapter_key)
        if adapter is None:
            summary = "Compact internal GUI workbench."
            title = "Codex GUI Workbench"
        else:
            summary = adapter.descriptor.summary
            title = adapter.descriptor.title
        messagebox.showinfo("About", f"{title}\n\n{summary}")

    def _invoke_current_frame_method(self, method_name: str) -> None:
        if self.current_frame is None:
            return
        method = getattr(self.current_frame, method_name, None)
        if callable(method):
            method()

    def _rebuild_edit_menu(self) -> None:
        if self.edit_menu is None:
            return

        self.edit_menu.delete(0, "end")
        frame = self.current_frame
        groups = [
            [
                ("Undo", "undo_last_edit", "Ctrl+Z"),
                ("Redo", "redo_last_edit", "Ctrl+Y"),
            ],
            [
                ("Copy Selected", "copy_selected_item", "Ctrl+C"),
                ("Paste", "paste_copied_item", "Ctrl+V"),
                ("Duplicate", "duplicate_selected_item", "Ctrl+D"),
                ("Delete Selected", "delete_selected_item", "Delete"),
            ],
        ]

        added_any = False
        for group in groups:
            supported = [
                (label, method_name, accelerator)
                for label, method_name, accelerator in group
                if frame is not None and callable(getattr(frame, method_name, None))
            ]
            if not supported:
                continue
            if added_any:
                self.edit_menu.add_separator()
            for label, method_name, accelerator in supported:
                self.edit_menu.add_command(
                    label=label,
                    accelerator=accelerator,
                    command=lambda name=method_name: self._invoke_current_frame_method(name),
                )
            added_any = True

        if not added_any:
            self.edit_menu.add_command(label="No edit actions available", state="disabled")

    def _rebuild_project_menu(self) -> None:
        if self.project_menu is None:
            return

        self.project_menu.delete(0, "end")
        frame = self.current_frame
        groups = [
            [
                ("Open...", "load_project_file", "Ctrl+O"),
                ("Save", "save_project_file", "Ctrl+S"),
                ("Reset To Starter", "reset_project", ""),
            ],
            [
                ("Project Settings...", "open_project_settings_dialog", "Ctrl+,"),
                ("Live Preview", "open_live_preview", "F5"),
            ],
            [
                ("Export Bundle", "export_bundle", "Ctrl+E"),
                ("Copy Project JSON", "copy_project_json", ""),
            ],
        ]

        added_any = False
        for group in groups:
            supported = [
                (label, method_name, accelerator)
                for label, method_name, accelerator in group
                if frame is not None and callable(getattr(frame, method_name, None))
            ]
            if not supported:
                continue
            if added_any:
                self.project_menu.add_separator()
            for label, method_name, accelerator in supported:
                self.project_menu.add_command(
                    label=label,
                    accelerator=accelerator,
                    command=lambda name=method_name: self._invoke_current_frame_method(name),
                )
            added_any = True

        if not added_any:
            self.project_menu.add_command(label="No project actions available", state="disabled")

    def _rebuild_help_menu(self) -> None:
        if self.help_menu is None:
            return

        self.help_menu.delete(0, "end")
        frame = self.current_frame
        if frame is not None and callable(getattr(frame, "show_shortcuts_dialog", None)):
            self.help_menu.add_command(
                label="Keyboard Shortcuts...",
                command=lambda: self._invoke_current_frame_method("show_shortcuts_dialog"),
            )
            self.help_menu.add_separator()
        self.help_menu.add_command(label="About", command=self._show_about)

    def _load_current_adapter(self) -> None:
        adapter_key = self.current_adapter_key.get()
        adapter = self.adapters.get(adapter_key)
        if adapter is None:
            return

        if self.current_frame is not None:
            self.current_frame.destroy()

        self.current_frame = adapter.build(self.content_host)
        self.current_frame.grid(row=0, column=0, sticky="nsew")
        self._rebuild_edit_menu()
        self._rebuild_project_menu()
        self._rebuild_help_menu()
