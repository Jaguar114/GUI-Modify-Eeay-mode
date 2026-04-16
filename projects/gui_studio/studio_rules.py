from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationResult:
    severity: str
    rule_id: str
    title: str
    detail: str


RULE_GUIDELINES = [
    {
        "rule_id": "window_within_laptop_range",
        "title": "Window stays laptop-safe",
        "detail": "Keep the target window at or below 1366 x 820 so a 15 to 17 inch laptop can still show the full tool cleanly.",
    },
    {
        "rule_id": "sections_stay_orderly",
        "title": "Sections stay inside the canvas",
        "detail": "Cards should stay within the target window and avoid overlapping each other.",
    },
    {
        "rule_id": "controls_fit_their_sections",
        "title": "Controls stay inside their parent section",
        "detail": "Labels, inputs, buttons, and text areas should remain inside their card boundaries.",
    },
    {
        "rule_id": "buttons_are_clickable",
        "title": "Buttons keep a readable touch target",
        "detail": "Buttons should stay at least 96 x 32 so they are easy to hit and scan.",
    },
    {
        "rule_id": "spacing_is_human",
        "title": "Spacing stays readable",
        "detail": "Neighboring controls should keep at least 8 px breathing room in the same row or column.",
    },
    {
        "rule_id": "actions_are_named",
        "title": "Action handlers stay stable",
        "detail": "Buttons should keep an action name like on_run_clicked so display text can change without breaking behavior.",
    },
]


def _rect(item: dict, offset_x: int = 0, offset_y: int = 0) -> tuple[int, int, int, int]:
    x = int(item["x"]) + offset_x
    y = int(item["y"]) + offset_y
    w = int(item["w"])
    h = int(item["h"])
    return x, y, x + w, y + h


def _intersects(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def _gap_if_aligned(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> int | None:
    vertical_overlap = min(a[3], b[3]) - max(a[1], b[1])
    horizontal_overlap = min(a[2], b[2]) - max(a[0], b[0])

    if vertical_overlap > 12:
        if a[2] <= b[0]:
            return b[0] - a[2]
        if b[2] <= a[0]:
            return a[0] - b[2]

    if horizontal_overlap > 16:
        if a[3] <= b[1]:
            return b[1] - a[3]
        if b[3] <= a[1]:
            return a[1] - b[3]

    return None


def validate_project(project: dict) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    project_cfg = project.get("project", {})
    width = int(project_cfg.get("window_width", 1280))
    height = int(project_cfg.get("window_height", 760))

    if width <= 1366 and height <= 820:
        results.append(
            ValidationResult(
                "pass",
                "window_within_laptop_range",
                "Window size fits common laptops",
                f"Current target is {width} x {height}, which stays inside the 15 to 17 inch recommendation.",
            )
        )
    else:
        results.append(
            ValidationResult(
                "error",
                "window_within_laptop_range",
                "Window size exceeds the laptop-safe range",
                f"Current target is {width} x {height}. Keep it at or below 1366 x 820.",
            )
        )

    if width < 1180 or height < 700:
        results.append(
            ValidationResult(
                "warning",
                "window_within_laptop_range",
                "Window may feel cramped",
                f"Current target is {width} x {height}. Tools below 1180 x 700 often crowd forms and result areas.",
            )
        )

    section_ids: set[str] = set()
    control_ids: set[str] = set()
    sections = project.get("sections", [])
    controls = project.get("controls", [])

    for section in sections:
        section_id = section["id"]
        if section_id in section_ids:
            results.append(
                ValidationResult("error", "unique_ids", "Duplicate section id", f"Section id '{section_id}' appears more than once.")
            )
        section_ids.add(section_id)

    for control in controls:
        control_id = control["id"]
        if control_id in control_ids:
            results.append(
                ValidationResult("error", "unique_ids", "Duplicate control id", f"Control id '{control_id}' appears more than once.")
            )
        control_ids.add(control_id)

    for index, section in enumerate(sections):
        rect = _rect(section)
        if rect[0] < 16 or rect[1] < 80 or rect[2] > width - 16 or rect[3] > height - 16:
            results.append(
                ValidationResult(
                    "error",
                    "sections_stay_orderly",
                    f"Section '{section['title']}' leaves the safe area",
                    "Move or resize the card so it stays inside the target window with a small outer margin.",
                )
            )
        for other in sections[index + 1 :]:
            if _intersects(rect, _rect(other)):
                results.append(
                    ValidationResult(
                        "error",
                        "sections_stay_orderly",
                        f"Sections '{section['id']}' and '{other['id']}' overlap",
                        "Keep top-level cards separated so the preview stays readable.",
                    )
                )

        if len(section.get("title", "")) > 22:
            results.append(
                ValidationResult(
                    "warning",
                    "section_title_length",
                    f"Section '{section['id']}' title is long",
                    "Shorter card titles scan faster on compact screens.",
                )
            )

    section_lookup = {section["id"]: section for section in sections}
    controls_by_section: dict[str, list[dict]] = {}
    for control in controls:
        controls_by_section.setdefault(control["section_id"], []).append(control)

        parent = section_lookup.get(control["section_id"])
        if parent is None:
            results.append(
                ValidationResult(
                    "error",
                    "controls_fit_their_sections",
                    f"Control '{control['id']}' references a missing section",
                    "Assign the control to a valid parent card.",
                )
            )
            continue

        control_rect = _rect(control, int(parent["x"]), int(parent["y"]))
        parent_rect = _rect(parent)
        if control_rect[0] < parent_rect[0] + 12 or control_rect[1] < parent_rect[1] + 24:
            results.append(
                ValidationResult(
                    "warning",
                    "controls_fit_their_sections",
                    f"Control '{control['id']}' sits too close to the card edge",
                    "Keep at least a small inset so controls do not feel cramped against the border.",
                )
            )
        if control_rect[2] > parent_rect[2] - 12 or control_rect[3] > parent_rect[3] - 12:
            results.append(
                ValidationResult(
                    "error",
                    "controls_fit_their_sections",
                    f"Control '{control['id']}' leaves its parent section",
                    "Reduce size or move the control so it fits the card.",
                )
            )

        control_type = control.get("type", "")
        control_w = int(control.get("w", 0))
        control_h = int(control.get("h", 0))

        if control_type == "button":
            if control_w >= 96 and control_h >= 32:
                results.append(
                    ValidationResult(
                        "pass",
                        "buttons_are_clickable",
                        f"Button '{control['id']}' stays easy to click",
                        f"Current size is {control_w} x {control_h}.",
                    )
                )
            else:
                results.append(
                    ValidationResult(
                        "error",
                        "buttons_are_clickable",
                        f"Button '{control['id']}' is too small",
                        "Keep buttons at least 96 x 32 for readability and easy clicking.",
                    )
                )
            action_name = str(control.get("action", "")).strip()
            if action_name.startswith("on_"):
                results.append(
                    ValidationResult(
                        "pass",
                        "actions_are_named",
                        f"Button '{control['id']}' keeps a stable handler name",
                        f"Action '{action_name}' can stay fixed even if the button text changes.",
                    )
                )
            else:
                results.append(
                    ValidationResult(
                        "warning",
                        "actions_are_named",
                        f"Button '{control['id']}' is missing a stable action name",
                        "Use names like on_run_clicked or on_export_report to protect behavior from label edits.",
                    )
                )

        if control_type in {"entry", "combobox"} and (control_w < 180 or control_h < 30):
            results.append(
                ValidationResult(
                    "warning",
                    "control_min_size",
                    f"{control_type.title()} '{control['id']}' may be too small",
                    "Inputs below 180 x 30 often feel cramped on laptop screens.",
                )
            )

        if control_type == "textbox" and (control_w < 260 or control_h < 120):
            results.append(
                ValidationResult(
                    "warning",
                    "control_min_size",
                    f"Textbox '{control['id']}' may be too small",
                    "Larger text areas are easier to read when they hold notes or logs.",
                )
            )

    for section_id, items in controls_by_section.items():
        parent = section_lookup.get(section_id)
        if parent is None:
            continue
        for index, item in enumerate(items):
            item_rect = _rect(item, int(parent["x"]), int(parent["y"]))
            for other in items[index + 1 :]:
                other_rect = _rect(other, int(parent["x"]), int(parent["y"]))
                if _intersects(item_rect, other_rect):
                    results.append(
                        ValidationResult(
                            "error",
                            "controls_fit_their_sections",
                            f"Controls '{item['id']}' and '{other['id']}' overlap",
                            "Controls in the same card should not cover each other.",
                        )
                    )
                    continue
                gap = _gap_if_aligned(item_rect, other_rect)
                if gap is not None and gap < 8:
                    results.append(
                        ValidationResult(
                            "warning",
                            "spacing_is_human",
                            f"Controls '{item['id']}' and '{other['id']}' sit too close",
                            "Keep at least 8 px between neighboring controls so the layout breathes.",
                        )
                    )

    return results


def summarize_results(results: list[ValidationResult]) -> tuple[int, int, int]:
    passes = sum(1 for result in results if result.severity == "pass")
    warnings = sum(1 for result in results if result.severity == "warning")
    errors = sum(1 for result in results if result.severity == "error")
    return passes, warnings, errors
