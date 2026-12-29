# WinRobo AI スクリプト実装マニュアル

このドキュメントは、AI エージェントまたは開発者が **WinRobo** 用の Windows 自動操作 Python スクリプトを正確に記述・実行・検証するための公式リファレンスです。

---

## 1. 基本ルール

1. すべての操作スクリプトは `import winrobo as wr` を先頭に記述します。
2. WinRobo は **完全ローカル動作**（`pywinauto` UIA 優先 → 検出不可能な Canvas/カスタム UI はローカル ONNX OmniParser へ自動フォールバック）です。
3. 座標のハードコードは避け、原則として UI ラベル指定（`mode="auto"`）を使ってください。
4. 日本語や複数行テキストの入力は IME の影響を受けない `win.paste(...)` または `win.type_text(...)` を使用してください。

---

## 2. 公開 API リファレンス (`import winrobo as wr`)

### ウィンドウ取得・起動
- `with wr.app(command, title=None, timeout=10.0, close_on_exit=True) as win:` — **推奨スイート構文**: プロセス起動 → ウィンドウ出現待機＆前面化 → ブロック終了時に自動でクローズ・終了
  - **コマンドライン引数の指定**: `command` にリスト形式（スペースを含むパスでも安全・推奨）または文字列形式で指定可能
    - 例: `with wr.app(["notepad.exe", r"C:\work\memo.txt"], title="memo") as win:`
    - 例: `with wr.app(["python.exe", "tool.py", "--mode", "auto"], title="Tool", close_on_exit=False) as win:`
- `win = wr.window(title, timeout=5.0, regex=False)` — 表示中のウィンドウ（モーダル子ダイアログ含む）を取得
- `win = wr.launch(command, title=None, timeout=10.0)` — アプリを起動し、必要ならウィンドウ出現まで待機（リスト／文字列で引数指定可・自動終了なし）
- `wr.list_windows() -> list[dict]` — 現在表示中のウィンドウ一覧（`hwnd`, `title`）を取得
- `win.focus()` / `win.close()`

### クリック・入力・キーボード
- `win.click(target, mode="auto", timeout=5.0, retries=1, verify_appear=None, verify_gone=None)`
  - `target`: UI ラベル文字列（例: `"保存"`）または座標 `(x, y)`
  - `mode`: `"auto"`（UIA優先→ONNXフォールバック） / `"native"`（UIAのみ） / `"vision"`（ONNX視覚認識のみ）
  - `retries` + `verify_appear` / `verify_gone`: クリック後に期待要素が出現／消滅するまで自動リトライ
- `win.double_click(target, mode="auto", timeout=5.0)`
- `win.right_click(target, mode="auto", timeout=5.0)`
- `win.type_text(text, target=None, mode="auto", timeout=5.0, clear=False)` — Unicode 直接入力（`target` にはラベル文字列・任意座標 `(x, y)`・省略時はフォーカス中位置を指定可）
- `win.paste(text, target=None, mode="auto", timeout=5.0, clear=False)` — クリップボード経由の高速貼り付け（日本語・複数行推奨、`target` にはラベル文字列・任意座標 `(x, y)`・省略可）
- `win.press(key_combo)` — 例: `"enter"`, `"tab"`, `"esc"`, `"ctrl+s"`, `"ctrl+c"`, `"alt+f4"`
- `win.drag(source, destination, mode="auto", timeout=5.0, duration=0.25)` — ドラッグ＆ドロップ
- `win.scroll(clicks, target=None, mode="auto", timeout=5.0)` — マウスホイール（正=上、負=下）

### 待機・画面読み取り（ローカル ONNX OCR）・ファイル保存
- `win.wait_for(target, mode="auto", timeout=10.0)` — 要素出現まで待機
- `win.wait_until_gone(target, mode="auto", timeout=10.0)` — 要素消滅まで待機
- `win.exists(target, mode="auto", timeout=1.0) -> bool`
- `win.read_texts() -> list[str]` — ウィンドウ内の全テキストをローカル ONNX OCR で取得
- `win.read_text(pattern=None, timeout=5.0) -> str` — 正規表現に一致する動的テキスト（OTP・番号等）を抽出
- `dest = wr.unique_path(directory, stem, suffix=".txt") -> Path` — 既存ファイルと重複しない保存先パスを生成
- `win.save_file_dialog(target_path, dialog_title=None, timeout=10.0) -> Path` — Windows 標準「名前を付けて保存」ダイアログ操作
- `wr.clipboard_set(text)` / `wr.clipboard_get() -> str`
- `wr.retry(fn, attempts=3, delay=0.5)` — 任意の処理を指定回数リトライ
- `wr.sleep(seconds)` — 中断シグナル対応スリープ

---

## 3. CLI からの実行・結果確認（AI エージェント向けワークフロー）

`WinRobo.exe`（開発時は `python main.py`）は以下の CLI オプションを提供し、`--json` 指定時は機械可読な JSON を標準出力へ返します。

```powershell
# 1. このマニュアルを取得する
WinRobo.exe --ai-manual
WinRobo.exe --export-ai-manual .\winrobo_manual.md

# 2. 現在のウィンドウ一覧・画面上の UI 要素を確認する
WinRobo.exe --list-windows --json
WinRobo.exe --inspect-screen --window "対象アプリ" --json

# 3. 作成したスクリプトを構文チェックする（実行しない）
WinRobo.exe --check-script .\my_task.py --json

# 4. スクリプトを実行し、ステップ履歴・stdout/stderr・失敗時デバッグ画像パスを JSON で取得する
WinRobo.exe --run-script .\my_task.py --json

# 5. ワンライナーを直接実行して確認する
WinRobo.exe --run-code "import winrobo as wr; print(len(wr.list_windows()))" --json
```

### `--run-script --json` 出力スキーマ
```json
{
  "success": true,
  "cancelled": false,
  "exit_code": 0,
  "duration_ms": 1420,
  "error": "",
  "stdout": "...",
  "stderr": "",
  "steps": [
    {
      "timestamp": "2026-12-29T08:00:00+00:00",
      "action": "click",
      "target": "保存",
      "backend": "vision",
      "duration_ms": 310,
      "success": true,
      "detail": "omniparser:ocr @ (420,310)"
    }
  ]
}
```

---

## 4. 実装例（ネイティブ UIA ＋ 非 UIA Canvas ＋ ファイル保存ダイアログ）

```python
import winrobo as wr

win = wr.window("業務アプリ", timeout=10.0)
win.focus()

# 1. ネイティブ入力欄に日本語をペーストして適用ボタンをクリック
win.paste("日次レポート 2026-12-29", target="件名", clear=True)
win.click("適用", retries=2, verify_appear="適用完了")

# 2. Canvas 上の動的コードをローカル ONNX OCR で読み取り、ボタンをクリック
code = win.read_text(r"CODE-\d{4}", timeout=10.0)
win.click("出力", mode="auto")

# 3. 重複しないファイル名で Windows 標準の保存ダイアログを確定
dest = wr.unique_path(r"C:\exports", f"report_{code}", ".txt")
saved = win.save_file_dialog(dest, timeout=10.0)
print(f"SAVED={saved}")
```
