from __future__ import annotations

from pathlib import Path

from projects.gui_studio.studio_rules import summarize_results, validate_project
from projects.gui_studio.studio_schema import project_display_name, save_project, slugify


def _escape_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _render_section(section: dict, controls: list[dict]) -> str:
    lines: list[str] = []
    section_id = section["id"]
    lines.append(
        f'        self.sections["{section_id}"] = ttk.LabelFrame(root, text="{_escape_text(section["title"])}", padding=12)'
    )
    lines.append(
        f'        self.sections["{section_id}"].place(x={int(section["x"])}, y={int(section["y"])}, width={int(section["w"])}, height={int(section["h"])})'
    )

    for control in controls:
        control_id = control["id"]
        widget_var = f"widget_{control_id}"
        control_type = control["type"]
        if control_type == "label":
            lines.append(
                f'        {widget_var} = ttk.Label(self.sections["{section_id}"], text="{_escape_text(control["text"])}")'
            )
        elif control_type == "entry":
            lines.append(f'        {widget_var} = ttk.Entry(self.sections["{section_id}"])')
            lines.append(f'        {widget_var}.insert(0, "{_escape_text(control["text"])}")')
        elif control_type == "combobox":
            options = [option.strip() for option in control["text"].split(",") if option.strip()]
            values = ", ".join(f'"{_escape_text(option)}"' for option in options) or '"option_a", "option_b"'
            lines.append(f'        {widget_var} = ttk.Combobox(self.sections["{section_id}"], values=[{values}], state="readonly")')
            lines.append(f"        {widget_var}.current(0)")
        elif control_type == "textbox":
            lines.append(f'        {widget_var} = tk.Text(self.sections["{section_id}"], wrap="word", relief="flat", borderwidth=0)')
            lines.append(f'        {widget_var}.insert("1.0", "{_escape_text(control["text"])}")')
        elif control_type == "table":
            lines.append(f'        {widget_var} = ttk.Treeview(self.sections["{section_id}"], columns=("column",), show="headings", height=6)')
            lines.append(f'        {widget_var}.heading("column", text="{_escape_text(control["text"])}")')
            lines.append(f'        {widget_var}.insert("", "end", values=("Placeholder row",))')
        else:
            action_name = control.get("action", "").strip() or "on_button_clicked"
            lines.append(
                f'        {widget_var} = ttk.Button(self.sections["{section_id}"], text="{_escape_text(control["text"])}", command=self.{action_name})'
            )

        lines.append(
            f'        {widget_var}.place(x={int(control["x"])}, y={int(control["y"])}, width={int(control["w"])}, height={int(control["h"])})'
        )
        lines.append(f'        self.controls["{control_id}"] = {widget_var}')

    return "\n".join(lines)


def generate_ui_module(project: dict) -> str:
    project_cfg = project["project"]
    header = project["header"]
    controls_by_section: dict[str, list[dict]] = {}
    for control in project["controls"]:
        controls_by_section.setdefault(control["section_id"], []).append(control)

    section_blocks = "\n\n".join(
        _render_section(section, controls_by_section.get(section["id"], []))
        for section in project["sections"]
    )

    return f'''from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class GeneratedUI(ttk.Frame):
    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent)
        self.parent = parent
        self.parent.title("{_escape_text(project_cfg["window_title"])}")
        self.parent.geometry("{int(project_cfg["window_width"])}x{int(project_cfg["window_height"])}")
        self.parent.minsize(1040, 680)

        self.controls: dict[str, object] = {{}}
        self.sections: dict[str, ttk.LabelFrame] = {{}}

        self.pack(fill="both", expand=True)
        self._configure_style()
        self._build()

    def _configure_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Surface.TFrame", background="{_escape_text(project_cfg["surface"])}")
        style.configure("Hero.TFrame", background="{_escape_text(project_cfg["card"])}")
        style.configure("HeroEyebrow.TLabel", background="{_escape_text(project_cfg["card"])}", foreground="#4b5563", font=("Segoe UI", 9, "bold"))
        style.configure("HeroTitle.TLabel", background="{_escape_text(project_cfg["card"])}", foreground="{_escape_text(project_cfg["text"])}", font=("Segoe UI", 18, "bold"))
        style.configure("HeroSubtitle.TLabel", background="{_escape_text(project_cfg["card"])}", foreground="#53627a", font=("Segoe UI", 10))
        style.configure("TLabelframe", background="{_escape_text(project_cfg["card"])}")
        style.configure("TLabelframe.Label", background="{_escape_text(project_cfg["card"])}", foreground="{_escape_text(project_cfg["text"])}", font=("Segoe UI", 10, "bold"))
        style.configure("TLabel", background="{_escape_text(project_cfg["card"])}", foreground="{_escape_text(project_cfg["text"])}", font=("Segoe UI", 10))
        style.configure("TEntry", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=(10, 6))

    def _build(self) -> None:
        root = ttk.Frame(self, style="Surface.TFrame", padding=16)
        root.pack(fill="both", expand=True)

        hero = ttk.Frame(root, style="Hero.TFrame", padding=(18, 16))
        hero.place(x=16, y=16, width={int(project_cfg["window_width"]) - 64}, height=64)
        ttk.Label(hero, text="{_escape_text(header["eyebrow"])}", style="HeroEyebrow.TLabel").pack(anchor="w")
        ttk.Label(hero, text="{_escape_text(header["title"])}", style="HeroTitle.TLabel").pack(anchor="w")
        ttk.Label(hero, text="{_escape_text(header["subtitle"])}", style="HeroSubtitle.TLabel").pack(anchor="w")

{section_blocks}

    def write_message(self, text: str) -> None:
        for widget in self.controls.values():
            if isinstance(widget, tk.Text):
                widget.delete("1.0", "end")
                widget.insert("1.0", text)
                break

    def on_run_check(self) -> None:
        self.write_message("Implement on_run_check in logic.py.")

    def on_export_shell(self) -> None:
        self.write_message("Implement on_export_shell in logic.py.")

    def on_copy_table(self) -> None:
        self.write_message("Implement on_copy_table in logic.py.")

    def on_button_clicked(self) -> None:
        self.write_message("Bind this button to your own logic method in logic.py.")
'''


def generate_logic_module() -> str:
    return '''from __future__ import annotations

from ui_generated import GeneratedUI


class MainWindow(GeneratedUI):
    def on_run_check(self) -> None:
        self.write_message("Run logic lives here. Replace this with your real behavior.")

    def on_export_shell(self) -> None:
        self.write_message("Export logic lives here. Keep ui_generated.py untouched when re-exporting.")

    def on_copy_table(self) -> None:
        self.write_message("Copy logic lives here.")
'''


def generate_runner_module() -> str:
    return '''from __future__ import annotations

import tkinter as tk

from logic import MainWindow


def main() -> None:
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
'''


def generate_readme(project: dict, output_dir: Path) -> str:
    return f"""# Exported GUI Shell

Project: `{project_display_name(project)}`
Export folder: `{output_dir}`

## Structure

- `layout.json`
  - Saved design data from GUI Studio.
- `ui_generated.py`
  - Generated interface shell. Safe to regenerate.
- `logic.py`
  - Put behavior here. GUI Studio does not overwrite this file on later exports.
- `run_app.py`
  - Launch entry point.
"""


def generate_validation_report(project: dict) -> str:
    results = validate_project(project)
    passes, warnings, errors = summarize_results(results)
    lines = [
        f"# Validation Report for {project_display_name(project)}",
        "",
        f"- Passes: {passes}",
        f"- Warnings: {warnings}",
        f"- Errors: {errors}",
        "",
    ]
    for result in results:
        lines.append(f"## [{result.severity.upper()}] {result.title}")
        lines.append(result.detail)
        lines.append("")
    return "\n".join(lines)


def export_project_bundle(project: dict, output_root: str | Path) -> Path:
    project_name = slugify(project_display_name(project))
    output_dir = Path(output_root) / project_name
    output_dir.mkdir(parents=True, exist_ok=True)

    save_project(output_dir / "layout.json", project)
    (output_dir / "ui_generated.py").write_text(generate_ui_module(project), encoding="utf-8")

    logic_path = output_dir / "logic.py"
    if not logic_path.exists():
        logic_path.write_text(generate_logic_module(), encoding="utf-8")

    (output_dir / "run_app.py").write_text(generate_runner_module(), encoding="utf-8")
    (output_dir / "README.md").write_text(generate_readme(project, output_dir), encoding="utf-8")
    (output_dir / "validation_report.md").write_text(generate_validation_report(project), encoding="utf-8")
    return output_dir
