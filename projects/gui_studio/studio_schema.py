from __future__ import annotations

import copy
import json
from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_PROJECT_PATH = PACKAGE_DIR / "default_project.json"

CONTROL_LIBRARY = {
    "label": {"w": 100, "h": 24, "text": "New Label"},
    "entry": {"w": 210, "h": 32, "text": "type here"},
    "button": {"w": 124, "h": 36, "text": "New Button", "action": "on_new_button"},
    "combobox": {"w": 210, "h": 32, "text": "option_a, option_b"},
    "textbox": {"w": 320, "h": 140, "text": "Long text or notes"},
    "table": {"w": 420, "h": 170, "text": "Table placeholder"},
}

SECTION_DEFAULT = {"w": 320, "h": 220, "title": "New Section", "role": "form"}


def slugify(text: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "_" for char in text.strip())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "project"


def clone_default_project() -> dict:
    with DEFAULT_PROJECT_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def ensure_project_shape(project: dict) -> dict:
    merged = clone_default_project()
    merged["project"].update(project.get("project", {}))
    merged["header"].update(project.get("header", {}))
    merged["sections"] = copy.deepcopy(project.get("sections", merged["sections"]))
    merged["controls"] = copy.deepcopy(project.get("controls", merged["controls"]))
    return merged


def load_project(path: str | Path) -> dict:
    with Path(path).open("r", encoding="utf-8") as handle:
        loaded = json.load(handle)
    return ensure_project_shape(loaded)


def save_project(path: str | Path, project: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(project, handle, ensure_ascii=False, indent=2)


def next_identifier(existing_ids: set[str], prefix: str) -> str:
    index = 1
    while f"{prefix}_{index}" in existing_ids:
        index += 1
    return f"{prefix}_{index}"


def find_section(project: dict, section_id: str) -> dict | None:
    for section in project.get("sections", []):
        if section["id"] == section_id:
            return section
    return None


def find_control(project: dict, control_id: str) -> dict | None:
    for control in project.get("controls", []):
        if control["id"] == control_id:
            return control
    return None


def add_section(project: dict) -> dict:
    existing_ids = {section["id"] for section in project.get("sections", [])}
    new_id = next_identifier(existing_ids, "sec")
    section = {
        "id": new_id,
        "title": SECTION_DEFAULT["title"],
        "role": SECTION_DEFAULT["role"],
        "x": 48,
        "y": 96,
        "w": SECTION_DEFAULT["w"],
        "h": SECTION_DEFAULT["h"],
    }
    project.setdefault("sections", []).append(section)
    return section


def add_control(project: dict, control_type: str, section_id: str | None = None) -> dict:
    if control_type not in CONTROL_LIBRARY:
        raise ValueError(f"Unknown control type: {control_type}")

    sections = project.get("sections", [])
    if not sections:
        raise ValueError("Add a section before adding controls.")

    target_section_id = section_id or sections[0]["id"]
    section = find_section(project, target_section_id)
    if section is None:
        raise ValueError(f"Unknown section: {target_section_id}")

    existing_ids = {control["id"] for control in project.get("controls", [])}
    new_id = next_identifier(existing_ids, control_type)
    template = CONTROL_LIBRARY[control_type]
    control = {
        "id": new_id,
        "type": control_type,
        "text": template["text"],
        "section_id": target_section_id,
        "x": 18,
        "y": 18,
        "w": template["w"],
        "h": template["h"],
        "action": template.get("action", ""),
    }
    project.setdefault("controls", []).append(control)
    return control


def duplicate_selected(project: dict, kind: str, item_id: str) -> dict | None:
    if kind == "section":
        section = find_section(project, item_id)
        if section is None:
            return None
        existing_ids = {item["id"] for item in project["sections"]}
        new_id = next_identifier(existing_ids, "sec")
        copy_section = copy.deepcopy(section)
        copy_section["id"] = new_id
        copy_section["title"] = f"{section['title']} Copy"
        copy_section["x"] = int(section["x"]) + 24
        copy_section["y"] = int(section["y"]) + 24
        project["sections"].append(copy_section)

        related_controls = [control for control in project["controls"] if control["section_id"] == item_id]
        control_ids = {control["id"] for control in project["controls"]}
        for control in related_controls:
            new_control = copy.deepcopy(control)
            new_control["id"] = next_identifier(control_ids, control["type"])
            control_ids.add(new_control["id"])
            new_control["section_id"] = new_id
            project["controls"].append(new_control)
        return copy_section

    if kind == "control":
        control = find_control(project, item_id)
        if control is None:
            return None
        existing_ids = {item["id"] for item in project["controls"]}
        new_control = copy.deepcopy(control)
        new_control["id"] = next_identifier(existing_ids, control["type"])
        new_control["x"] = int(control["x"]) + 12
        new_control["y"] = int(control["y"]) + 12
        project["controls"].append(new_control)
        return new_control

    return None


def remove_selected(project: dict, kind: str, item_id: str) -> None:
    if kind == "section":
        project["sections"] = [section for section in project.get("sections", []) if section["id"] != item_id]
        project["controls"] = [control for control in project.get("controls", []) if control["section_id"] != item_id]
        return

    if kind == "control":
        project["controls"] = [control for control in project.get("controls", []) if control["id"] != item_id]


def project_display_name(project: dict) -> str:
    return project.get("project", {}).get("name", "project")
