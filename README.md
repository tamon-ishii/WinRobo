# WinRobo

`pywinauto`（ネイティブ UIA/Win32）と完全ローカル ONNX 版 `OmniParser v2`（`onnxruntime` + `rapidocr-onnxruntime` + YOLOv8 ONNX + Florence-2 ONNX）を単一のシンプルな Python API に統合した、タスクトレイ常駐型の Windows 自動操作ソフトです。

## 主な特徴

- **シンプルな統一 API (`winrobo`)**: `pywinauto` を優先し、Canvas やカスタム描画など検出不可能な UI 要素へはローカル ONNX 視覚認識へ自動フォールバック
- **3 つの自動化作成手段**:
  1. Python スクリプト直接編集（`import winrobo as wr`）
  2. 操作録画からの Python コード自動生成
  3. マルチプロバイダ AI コード生成（ローカル LLM / OpenAI / Gemini / Claude 切替、AST 検証付き・自動実行なし）
- **完全オフライン動作（デフォルト ON）**: WinRobo 本体からの外部ネット通信・テレメトリを遮断（ローカル LLM の `127.0.0.1` / `localhost` のみ許可）
- **タスクトレイ常駐 PySide6 GUI**: [`pyside6-base-main-window`](https://github.com/tamon-ishii/pyside6-base-main-window) と [`pyside6-dark-theme`](https://github.com/tamon-ishii/pyside6-dark-theme) を採用
- **拡張可能なスケジューラ**: 時刻トリガー（cron / 間隔 / 1 回限り）＋将来の条件トリガーを `TriggerRegistry` で追加可能
- **Nuitka スタンドアロン EXE & 配布用 Zip**: `scripts/build_dist.py` で外部 Python 不要の `WinRobo.exe`（`--run-script` による内蔵 `exec()` 実行対応）をビルド

## セットアップ（開発環境）

```powershell
uv sync --python 3.12
.\.venv\Scripts\python.exe main.py
```

## テスト実行

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Nuitka 配布用 Zip ビルド

```powershell
.\.venv\Scripts\python.exe scripts/build_dist.py
# ローカル ONNX モデルも同梱する場合:
.\.venv\Scripts\python.exe scripts/build_dist.py --bundle-models
```

## AI エージェント向け CLI 連携（マニュアル取得・実行・結果確認）

`WinRobo.exe`（開発時は `python main.py`）は AI がそのままスクリプト作成・検証・実行できる CLI を備えています。

```powershell
WinRobo.exe --ai-manual                         # AI 用スクリプト実装マニュアルを出力
WinRobo.exe --export-ai-manual .\manual.md      # マニュアルを Markdown 出力
WinRobo.exe --list-windows --json               # 開いているウィンドウ一覧を JSON 取得
WinRobo.exe --inspect-screen --json             # ローカル ONNX OCR/視覚認識で画面要素を取得
WinRobo.exe --check-script .\task.py --json     # 実行せずに構文チェック
WinRobo.exe --run-script .\task.py --json       # スクリプトを実行し結果・ステップ履歴を JSON 取得
WinRobo.exe --run-code "print('ok')" --json     # ワンライナー実行
```

