# wxPython UI / Logic 分離範本

這個範本的目的，是讓你先把介面做出來，再安全地調大小、改名稱，而不碰真正的按鈕功能。

## 結構

- `layout.json`
  - 放視覺可調的資料，例如視窗標題、欄位名稱、按鈕名稱、按鈕尺寸。
- `ui_main.py`
  - 只負責建立視窗、控制項與事件綁定。
- `main_logic.py`
  - 只放按鈕真的要做什麼。
- `run_demo.py`
  - 啟動範例。

## 你之後怎麼用

如果 AI 幫你生出一份 `wxPython` GUI，建議照下面拆：

1. 把所有 `wx.Frame` / `wx.Panel` / `wx.Button` 建立流程放進 `ui_main.py`
2. 保留穩定的控制項名稱，例如 `btn_preview`、`btn_export`
3. 把真正功能移到 `main_logic.py`
4. 把可改的文字、尺寸先移到 `layout.json`

## 為什麼這樣比較安全

- 改按鈕 `label` 不會影響事件函式名稱
- 改欄位順序或尺寸，不用去動實作邏輯
- 重新產版面時，只要不要覆蓋 `main_logic.py`，功能就還在

## 重要原則

- 固定 `id/name`，例如 `btn_preview`
- 顯示文字可改，例如 `預覽目前設定`
- 功能不要綁在按鈕顯示文字上
- 優先用 `Sizer`，少用硬寫 `SetPosition`

## 啟動方式

先安裝 `wxPython`，再執行：

```powershell
python run_demo.py
```

## 最適合的工作流

1. 先讓 AI 幫你生成大致版面
2. 手動整理到 `ui_main.py`
3. 功能搬到 `main_logic.py`
4. 之後主要改 `layout.json` 和 `ui_main.py`
5. 盡量不要讓 AI 直接覆蓋 `main_logic.py`
