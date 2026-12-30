# WinRobo

`pywinauto`（ネイティブ UIA/Win32）と完全ローカル ONNX 版 `OmniParser v2`（`onnxruntime` + `rapidocr-onnxruntime` + YOLOv8 ONNX + Florence-2 ONNX）を単一のシンプルな Python API に統合した、タスクトレイ常駐型の Windows 自動操作ソフトです。

## 主な特徴

- **シンプルな統一 API (`winrobo`)**: `pywinauto` を優先し、Canvas やカスタム描画など検出不可能な UI 要素へはローカル ONNX 視覚認識へ自動フォールバック
- **3 つの自動化作成手段**:
  1. Python スクリプト直接編集（`import winrobo as wr`）
  2. 操作録画からの Python コード自動生成
  3. 外部 AI 連携（同梱 AI マニュアルのコピー／CLI 出力＋生成コードの構文チェック＆取り込み）
- **完全オフライン動作（デフォルト ON）**: WinRobo 本体からの外部ネット通信・テレメトリを完全に遮断（内蔵 LLM クライアントなし）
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
WinRobo.exe --inspect-ui --window "メモ帳" --control-type Button --json  # UIA UIMap / ボタン一覧を JSON 取得
WinRobo.exe --inspect-screen --include-ui --json # ローカル ONNX OCR/視覚認識 (+ UIA) で画面要素を取得
WinRobo.exe --check-script .\task.py --json     # 実行せずに構文チェック
WinRobo.exe --run-script .\task.py --json       # スクリプトを実行し結果・ステップ履歴を JSON 取得
WinRobo.exe --run-code "print('ok')" --json     # ワンライナー実行
WinRobo.exe --mcp                               # ローカル stdio MCP サーバーとして起動
WinRobo.exe --licenses                          # サードパーティ OSS ライセンス表示
```

## ライセンス / サードパーティ OSS

WinRobo 本体は **MIT License**（[LICENSE](LICENSE)）の下で提供されます。

本ソフトおよび配布用スタンドアロン Zip には以下の主要なオープンソースソフトウェアが含まれます（全パッケージの著作権表示・ライセンス全文は [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)、GUI の「ヘルプ → ライセンス情報」、または `WinRobo.exe --licenses` で確認できます）。

| パッケージ | ライセンス | 用途 |
|---|---|---|
| [PySide6 / Qt6](https://www.qt.io/qt-for-python) | LGPLv3 | デスクトップ GUI（スタンドアロン配布時は動的リンク DLL として同梱） |
| [pyside6-dark-theme](https://github.com/tamon-ishii/pyside6-dark-theme) | MIT | PySide6 ダークテーマ |
| [pyside6-base-main-window](https://github.com/tamon-ishii/pyside6-base-main-window) | MIT | PySide6 ベースメインウィンドウ |
| [pywinauto](https://github.com/pywinauto/pywinauto) | BSD-3-Clause | Windows ネイティブ UIA / Win32 自動操作 |
| [onnxruntime](https://onnxruntime.ai/) | MIT | ローカル ONNX 推論ランタイム |
| [rapidocr-onnxruntime](https://github.com/RapidAI/RapidOCR) | Apache-2.0 | ローカル ONNX OCR エンジン |
| [opencv-python-headless](https://github.com/opencv/opencv-python) | Apache-2.0 | RapidOCR 内部の画像前後処理 |
| [tokenizers](https://github.com/huggingface/tokenizers) | Apache-2.0 | Florence-2 ONNX トークナイザ |
| [Pillow](https://python-pillow.org/) | MIT-CMU | 画像処理・デバッグオーバーレイ描画 |
| [mss](https://github.com/BoboTiG/python-mss) | MIT | 高速画面キャプチャ |
| [APScheduler](https://github.com/agronholm/apscheduler) | MIT | 時刻スケジューラ |
| [Nuitka](https://nuitka.net/) | Apache-2.0 | Windows スタンドアロン EXE ビルド |

> **LGPLv3 に関する注記**: PySide6（Qt6）は LGPLv3 に基づき利用しており、配布用パッケージでは Qt 共有ライブラリを動的リンク（別 DLL）形式で同梱しています。操作録画・グローバルホットキーは Windows ネイティブ API（`ctypes`）で自前実装しているため、`pynput` 等の LGPL Python ライブラリへの依存はありません。


