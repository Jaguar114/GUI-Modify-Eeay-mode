from __future__ import annotations

from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont


BASE_DIR = Path(__file__).resolve().parent
ICON_DIR = BASE_DIR / "assets" / "icons"
SIZES = [24, 32, 64]

ACCENT = "#1d4ed8"
ACCENT_SOFT = "#dbeafe"
INK = "#334155"
MUTED = "#94a3b8"
DANGER = "#dc2626"
DANGER_SOFT = "#fee2e2"
SUCCESS = "#059669"
SUCCESS_SOFT = "#d1fae5"
PAPER = "#ffffff"
SHEET_BG = "#f4f7fb"
TILE_BG = "#ffffff"
TILE_BORDER = "#d7e0ec"

ICON_SPECS = [
    ("load", "Load"),
    ("apply_project", "Apply Project"),
    ("save_json", "Save JSON"),
    ("reset", "Reset"),
    ("add_section", "Add Section"),
    ("add_label", "Add Label"),
    ("add_entry", "Add Entry"),
    ("add_button", "Add Button"),
    ("add_combobox", "Add Combobox"),
    ("add_textbox", "Add Textbox"),
    ("add_table", "Add Table"),
    ("duplicate", "Duplicate"),
    ("delete", "Delete"),
    ("nudge_left", "Nudge Left"),
    ("nudge_up", "Nudge Up"),
    ("nudge_down", "Nudge Down"),
    ("nudge_right", "Nudge Right"),
    ("resize_w_plus", "Resize W+"),
    ("resize_w_minus", "Resize W-"),
    ("resize_h_plus", "Resize H+"),
    ("resize_h_minus", "Resize H-"),
    ("open_preview", "Open Preview"),
    ("apply_selection", "Apply Selection"),
    ("center_parent", "Center In Parent"),
    ("export_bundle", "Export Bundle"),
    ("copy_project_json", "Copy Project JSON"),
]


def make_icon_canvas(size: int) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    scale = 4
    image = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image), scale


def u(value: float, scale: int) -> int:
    return int(round(value * scale))


def line(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], scale: int, *, color: str = ACCENT, width: float = 2.2) -> None:
    draw.line([(u(x, scale), u(y, scale)) for x, y in points], fill=color, width=u(width, scale), joint="curve")


def rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    scale: int,
    *,
    outline: str = ACCENT,
    fill: str | None = None,
    radius: float = 5,
    width: float = 2.0,
) -> None:
    draw.rounded_rectangle(
        [u(box[0], scale), u(box[1], scale), u(box[2], scale), u(box[3], scale)],
        radius=u(radius, scale),
        outline=outline,
        fill=fill,
        width=u(width, scale),
    )


def ellipse(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    scale: int,
    *,
    outline: str = ACCENT,
    fill: str | None = None,
    width: float = 2.0,
) -> None:
    draw.ellipse(
        [u(box[0], scale), u(box[1], scale), u(box[2], scale), u(box[3], scale)],
        outline=outline,
        fill=fill,
        width=u(width, scale),
    )


def polygon(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], scale: int, *, outline: str = ACCENT, fill: str | None = None, width: float = 2.0) -> None:
    scaled = [(u(x, scale), u(y, scale)) for x, y in points]
    draw.polygon(scaled, outline=outline, fill=fill)
    if width > 0:
        draw.line(scaled + [scaled[0]], fill=outline, width=u(width, scale), joint="curve")


def plus(draw: ImageDraw.ImageDraw, center: tuple[float, float], scale: int, *, size: float = 5.5, color: str = ACCENT, width: float = 2.2) -> None:
    cx, cy = center
    line(draw, [(cx - size, cy), (cx + size, cy)], scale, color=color, width=width)
    line(draw, [(cx, cy - size), (cx, cy + size)], scale, color=color, width=width)


def minus(draw: ImageDraw.ImageDraw, center: tuple[float, float], scale: int, *, size: float = 5.5, color: str = ACCENT, width: float = 2.2) -> None:
    cx, cy = center
    line(draw, [(cx - size, cy), (cx + size, cy)], scale, color=color, width=width)


def check(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], scale: int, *, color: str = SUCCESS, width: float = 2.4) -> None:
    line(draw, points, scale, color=color, width=width)


def chevron(draw: ImageDraw.ImageDraw, center: tuple[float, float], scale: int, *, direction: str = "down", color: str = INK, width: float = 2.0) -> None:
    cx, cy = center
    if direction == "down":
        points = [(cx - 3.5, cy - 1.5), (cx, cy + 2), (cx + 3.5, cy - 1.5)]
    elif direction == "up":
        points = [(cx - 3.5, cy + 1.5), (cx, cy - 2), (cx + 3.5, cy + 1.5)]
    elif direction == "left":
        points = [(cx + 1.5, cy - 3.5), (cx - 2, cy), (cx + 1.5, cy + 3.5)]
    else:
        points = [(cx - 1.5, cy - 3.5), (cx + 2, cy), (cx - 1.5, cy + 3.5)]
    line(draw, points, scale, color=color, width=width)


def arrow(draw: ImageDraw.ImageDraw, center: tuple[float, float], scale: int, *, direction: str, color: str = ACCENT, width: float = 2.2, shaft: float = 8) -> None:
    cx, cy = center
    if direction == "left":
        line(draw, [(cx + shaft / 2, cy), (cx - shaft / 2, cy)], scale, color=color, width=width)
        line(draw, [(cx - shaft / 2, cy), (cx - shaft / 2 + 3.5, cy - 3.5)], scale, color=color, width=width)
        line(draw, [(cx - shaft / 2, cy), (cx - shaft / 2 + 3.5, cy + 3.5)], scale, color=color, width=width)
    elif direction == "right":
        line(draw, [(cx - shaft / 2, cy), (cx + shaft / 2, cy)], scale, color=color, width=width)
        line(draw, [(cx + shaft / 2, cy), (cx + shaft / 2 - 3.5, cy - 3.5)], scale, color=color, width=width)
        line(draw, [(cx + shaft / 2, cy), (cx + shaft / 2 - 3.5, cy + 3.5)], scale, color=color, width=width)
    elif direction == "up":
        line(draw, [(cx, cy + shaft / 2), (cx, cy - shaft / 2)], scale, color=color, width=width)
        line(draw, [(cx, cy - shaft / 2), (cx - 3.5, cy - shaft / 2 + 3.5)], scale, color=color, width=width)
        line(draw, [(cx, cy - shaft / 2), (cx + 3.5, cy - shaft / 2 + 3.5)], scale, color=color, width=width)
    else:
        line(draw, [(cx, cy - shaft / 2), (cx, cy + shaft / 2)], scale, color=color, width=width)
        line(draw, [(cx, cy + shaft / 2), (cx - 3.5, cy + shaft / 2 - 3.5)], scale, color=color, width=width)
        line(draw, [(cx, cy + shaft / 2), (cx + 3.5, cy + shaft / 2 - 3.5)], scale, color=color, width=width)


def draw_document(draw: ImageDraw.ImageDraw, scale: int, *, x: float, y: float, w: float, h: float, outline: str = ACCENT, fill: str | None = ACCENT_SOFT) -> None:
    rect(draw, (x, y, x + w, y + h), scale, outline=outline, fill=fill, radius=3.2)
    polygon(
        draw,
        [(x + w - 7, y), (x + w, y), (x + w, y + 7)],
        scale,
        outline=outline,
        fill=PAPER,
        width=1.6,
    )


def draw_icon(name: str, size: int) -> Image.Image:
    image, draw, scale = make_icon_canvas(size)

    if name == "load":
        polygon(draw, [(5, 11), (12, 11), (14, 8), (27, 8), (27, 24), (5, 24)], scale, outline=ACCENT, fill=ACCENT_SOFT)
        arrow(draw, (16, 17), scale, direction="down")
    elif name == "apply_project":
        rect(draw, (5, 6, 27, 24), scale, outline=ACCENT, fill=ACCENT_SOFT)
    elif name == "save_json":
        draw_document(draw, scale, x=7, y=4.5, w=18, h=23)
        line(draw, [(11, 13), (21, 13)], scale, color=INK, width=1.7)
        line(draw, [(12, 18), (15, 18), (13.5, 15.8), (15, 13.8)], scale, color=INK, width=1.6)
        line(draw, [(20, 18), (17, 18), (18.5, 15.8), (17, 13.8)], scale, color=INK, width=1.6)
    elif name == "reset":
        ellipse(draw, (6, 6, 26, 26), scale, outline=ACCENT, width=2.1)
        draw.pieslice([u(6, scale), u(6, scale), u(26, scale), u(26, scale)], start=35, end=305, fill=None, outline=ACCENT, width=u(2.3, scale))
        arrow(draw, (23, 10), scale, direction="up", shaft=5)
    elif name == "add_section":
        rect(draw, (4.5, 6, 27.5, 24), scale, outline=ACCENT, fill=ACCENT_SOFT)
        plus(draw, (16, 15), scale)
    elif name == "add_label":
        line(draw, [(7, 10), (25, 10)], scale, color=ACCENT, width=2.1)
        line(draw, [(16, 10), (16, 24)], scale, color=ACCENT, width=2.1)
        line(draw, [(10, 24), (22, 24)], scale, color=ACCENT, width=2.1)
    elif name == "add_entry":
        rect(draw, (4, 8.5, 28, 23.5), scale, outline=ACCENT, fill=PAPER)
        line(draw, [(9, 16), (9, 22)], scale, color=ACCENT, width=1.8)
        line(draw, [(12, 16), (24, 16)], scale, color=MUTED, width=1.8)
    elif name == "add_button":
        rect(draw, (5, 8, 27, 23), scale, outline=ACCENT, fill=ACCENT_SOFT, radius=7)
        line(draw, [(10, 15.5), (22, 15.5)], scale, color=ACCENT, width=2.0)
    elif name == "add_combobox":
        rect(draw, (4, 8.5, 28, 23.5), scale, outline=ACCENT, fill=PAPER)
        chevron(draw, (23, 16), scale, direction="down", color=ACCENT)
        line(draw, [(9, 16), (18, 16)], scale, color=MUTED, width=1.8)
    elif name == "add_textbox":
        rect(draw, (5, 5, 27, 27), scale, outline=ACCENT, fill=ACCENT_SOFT, radius=4)
        for y in (10, 14, 18, 22):
            line(draw, [(9, y), (23, y)], scale, color=INK, width=1.5)
    elif name == "add_table":
        rect(draw, (5, 6, 27, 26), scale, outline=ACCENT, fill=ACCENT_SOFT, radius=3)
        for x in (12, 19):
            line(draw, [(x, 6), (x, 26)], scale, color=ACCENT, width=1.6)
        for y in (12.5, 19):
            line(draw, [(5, y), (27, y)], scale, color=ACCENT, width=1.6)
    elif name == "duplicate":
        rect(draw, (7, 8, 22, 23), scale, outline=ACCENT, fill=PAPER)
        rect(draw, (11, 5, 26, 20), scale, outline=ACCENT, fill=ACCENT_SOFT)
    elif name == "delete":
        rect(draw, (9, 11, 23, 26), scale, outline=DANGER, fill=DANGER_SOFT, radius=3)
        line(draw, [(8, 11), (24, 11)], scale, color=DANGER, width=2.0)
        line(draw, [(12, 11), (13, 7)], scale, color=DANGER, width=2.0)
        line(draw, [(20, 11), (19, 7)], scale, color=DANGER, width=2.0)
        for x in (13, 16, 19):
            line(draw, [(x, 14), (x, 23)], scale, color=DANGER, width=1.6)
    elif name == "nudge_left":
        arrow(draw, (16, 16), scale, direction="left")
    elif name == "nudge_up":
        arrow(draw, (16, 16), scale, direction="up")
    elif name == "nudge_down":
        arrow(draw, (16, 16), scale, direction="down")
    elif name == "nudge_right":
        arrow(draw, (16, 16), scale, direction="right")
    elif name == "resize_w_plus":
        arrow(draw, (9.5, 16), scale, direction="left", shaft=5.5)
        arrow(draw, (22.5, 16), scale, direction="right", shaft=5.5)
        line(draw, [(12, 16), (20, 16)], scale, color=MUTED, width=1.5)
        plus(draw, (16, 8), scale, size=3.2, width=1.8)
    elif name == "resize_w_minus":
        arrow(draw, (9.5, 16), scale, direction="left", shaft=5.5)
        arrow(draw, (22.5, 16), scale, direction="right", shaft=5.5)
        line(draw, [(12, 16), (20, 16)], scale, color=MUTED, width=1.5)
        minus(draw, (16, 8), scale, size=3.2, width=1.8)
    elif name == "resize_h_plus":
        arrow(draw, (16, 9.5), scale, direction="up", shaft=5.5)
        arrow(draw, (16, 22.5), scale, direction="down", shaft=5.5)
        line(draw, [(16, 12), (16, 20)], scale, color=MUTED, width=1.5)
        plus(draw, (24, 16), scale, size=3.2, width=1.8)
    elif name == "resize_h_minus":
        arrow(draw, (16, 9.5), scale, direction="up", shaft=5.5)
        arrow(draw, (16, 22.5), scale, direction="down", shaft=5.5)
        line(draw, [(16, 12), (16, 20)], scale, color=MUTED, width=1.5)
        minus(draw, (24, 16), scale, size=3.2, width=1.8)
    elif name == "open_preview":
        polygon(draw, [(4.5, 16), (10, 9), (22, 9), (27.5, 16), (22, 23), (10, 23)], scale, outline=ACCENT, fill=ACCENT_SOFT, width=2.0)
        ellipse(draw, (11.5, 11.5, 20.5, 20.5), scale, outline=ACCENT, fill=PAPER, width=1.8)
        ellipse(draw, (14.5, 14.5, 17.5, 17.5), scale, outline=ACCENT, fill=ACCENT, width=1.4)
    elif name == "apply_selection":
        rect(draw, (5, 6, 27, 26), scale, outline=ACCENT, fill=PAPER, radius=3)
        rect(draw, (10, 10, 22, 18), scale, outline=MUTED, fill=ACCENT_SOFT, radius=2, width=1.5)
        check(draw, [(11.5, 22), (14.5, 25), (20.5, 19)], scale)
    elif name == "center_parent":
        rect(draw, (5, 5, 27, 27), scale, outline=ACCENT, fill=PAPER, radius=3)
        rect(draw, (11, 11, 21, 21), scale, outline=SUCCESS, fill=SUCCESS_SOFT, radius=2, width=1.8)
        line(draw, [(16, 5), (16, 27)], scale, color=MUTED, width=1.4)
        line(draw, [(5, 16), (27, 16)], scale, color=MUTED, width=1.4)
    elif name == "export_bundle":
        rect(draw, (6, 14, 26, 25), scale, outline=ACCENT, fill=ACCENT_SOFT, radius=3.5)
        arrow(draw, (16, 11), scale, direction="up")
        line(draw, [(16, 6), (16, 16)], scale, color=ACCENT, width=2.0)
    elif name == "copy_project_json":
        draw_document(draw, scale, x=7, y=7, w=13, h=17, outline=ACCENT, fill=PAPER)
        draw_document(draw, scale, x=12, y=4, w=13, h=17, outline=ACCENT, fill=ACCENT_SOFT)
        line(draw, [(14, 15), (16, 15), (15, 13.2), (16, 11.6)], scale, color=INK, width=1.4)
        line(draw, [(22, 15), (20, 15), (21, 13.2), (20, 11.6)], scale, color=INK, width=1.4)
    else:
        raise ValueError(f"Unknown icon: {name}")

    return image.resize((size, size), Image.Resampling.LANCZOS)


def build_contact_sheet() -> Image.Image:
    tile_w = 170
    tile_h = 112
    columns = 4
    rows = (len(ICON_SPECS) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * tile_w + 32, rows * tile_h + 32), SHEET_BG)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for index, (name, label) in enumerate(ICON_SPECS):
        row = index // columns
        col = index % columns
        x0 = 16 + col * tile_w
        y0 = 16 + row * tile_h
        draw.rounded_rectangle((x0, y0, x0 + tile_w - 12, y0 + tile_h - 12), radius=18, fill=TILE_BG, outline=TILE_BORDER, width=1)

        icon = Image.open(ICON_DIR / "64" / f"{name}.png")
        sheet.alpha_composite(icon, (x0 + 18, y0 + 16))

        text_lines = wrap(label, width=18)
        for line_index, text in enumerate(text_lines[:2]):
            draw.text((x0 + 96, y0 + 24 + line_index * 14), text, fill=INK, font=font)
        draw.text((x0 + 96, y0 + 54), name, fill=MUTED, font=font)

    return sheet


def write_manifest() -> None:
    manifest_path = ICON_DIR / "ICON_MANIFEST.md"
    lines = [
        "# GUI Studio Icon Set",
        "",
        "These icons were drawn programmatically for the internal GUI Studio editor.",
        "",
        "## Files",
        "",
    ]
    for name, label in ICON_SPECS:
        lines.append(f"- `{name}`")
        lines.append(f"  - label: `{label}`")
        lines.append(f"  - files: `24/{name}.png`, `32/{name}.png`, `64/{name}.png`")
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    for size in SIZES:
        (ICON_DIR / str(size)).mkdir(parents=True, exist_ok=True)
        for name, _label in ICON_SPECS:
            image = draw_icon(name, size)
            image.save(ICON_DIR / str(size) / f"{name}.png")

    contact_sheet = build_contact_sheet()
    contact_sheet.save(ICON_DIR / "gui_studio_icon_sheet.png")
    write_manifest()
    print(f"Generated {len(ICON_SPECS)} icons in {ICON_DIR}")


if __name__ == "__main__":
    main()
