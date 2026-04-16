# GUI Studio Spec

This project adds a dedicated internal GUI maker to `D:\codex\GUI調整機`.

## Read-only references

The design direction was derived from the current `D:\codex` tools without changing them:

- `D:\codex\簡易二層法\簡易二層法_Python版`
  - Good at card-based information grouping, split panels, and compact dashboard framing.
- `D:\codex\自動鍵模腳本\fpc_life_predictor_gui.py`
  - Good at straightforward form-plus-result workflows.
- `D:\codex\GUI調整機\projects\fpc_life\project_gui.py`
  - Good at keeping editable layout data outside the core behavior.

## Chosen solution

The best first version is a compact studio inside the existing workbench rather than a completely separate stack.

Reasons:

1. It keeps maintenance in one place.
2. It can reuse the current adapter shell.
3. It can export a safe split between generated UI and manual logic.
4. It avoids introducing extra GUI dependencies.

## Required capabilities

1. Load, save, and reset a GUI project JSON.
2. Add, duplicate, delete, and move sections and controls.
3. Edit id, label text, size, position, role, and action name without touching behavior code.
4. Show a live scaled preview for laptop-safe windows.
5. Validate the design continuously against size, spacing, overlap, and action naming rules.
6. Export a runnable Tkinter shell with `ui_generated.py` and `logic.py` separated.

## Laptop-safe layout target

- Preferred exported window: `1280 x 760`
- Hard upper bound: `1366 x 820`
- Studio shell target: also kept inside the same range so the editor itself is usable on 15 to 17 inch notebooks.

## Self-check rubric

1. Window size must stay within the laptop-safe range.
2. Sections must remain inside the safe canvas and avoid overlap.
3. Controls must remain inside their parent section.
4. Buttons must stay large enough to click comfortably.
5. Neighboring controls should keep at least 8 px spacing.
6. Buttons should keep stable `on_*` handler names so display text can change safely.

The studio re-runs this rubric after every meaningful change and before export.
