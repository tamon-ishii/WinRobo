# WinRobo

`pywinauto`（ネイティブ UIA/Win32）と完全ローカル ONNX 版 `OmniParser v2`（`onnxruntime` + `rapidocr-onnxruntime` + YOLOv8 ONNX + Florence-2 ONNX）を単一のシンプルな Python API に統合した、タスクトレイ常駐型の Windows 自動操作ソフトです。

## 主な特徴

- **シンプルな統一 API (`winrobo`)**: `pywinauto` を優先し、Canvas やカスタム描画など検出不可能な UI 要素へはローカル ONNX 視覚認識へ自動フォールバック
- **3 つの自動化作成手段**:
  1. Python スクリプト直接編集（`import winrobo as wr`）
  2. 操作録画からの Python コード自動生成
  3. 外部 AI 連携（同梱 AI マニュアルのコピー／CLI 出力＋生成コードの構文チェック＆取り込み）
- **オフラインモード（既定 ON）**: ローカルで画面を認識し、モデル管理機能からのダウンロードを禁止します。外部 AI CLI や実行する Python コードの通信は制限しません。
- **タスクトレイ常駐 PySide6 GUI**: [`pyside6-base-main-window`](https://github.com/tamon-ishii/pyside6-base-main-window) と [`pyside6-dark-theme`](https://github.com/tamon-ishii/pyside6-dark-theme) を採用
- **拡張可能なスケジューラ**: 時刻（cron / 間隔 / 1 回限り）、ウィンドウ、ファイル、ホットキーの各トリガーを標準登録。独自の条件も `TriggerRegistry` で追加可能
- **Nuitka スタンドアロン EXE & 配布用 Zip**: `scripts/build_dist.py` で外部 Python 不要の `WinRobo.exe`（`--run-script` による内蔵 `exec()` 実行対応）をビルド

### 予約実行と待機中の変更

同じスケジューラ内では手動実行と予約実行を直列化します。実行中に発火したジョブは、設定に応じて待機（`queue`）またはスキップ（`skip`）します。同じ Windows セッションで別の WinRobo スクリプトが実行中の場合、GUI ワーカー・CLI・MCP からの新しい実行要求は終了コード 75 で失敗します。自動再試行は行いません。

予約実行の直前に、発火時と現在のジョブ設定を照合します。削除済み、無効、または設定が変わったジョブは実行せず、理由を履歴に残します。スクリプト本文だけを編集した場合は実行時点の保存内容を使います。無効なジョブも手動テストは可能です。

実行処理で例外が発生した場合は失敗を履歴に記録し、次のジョブに進みます。スケジューラを停止すると、待機中の予約は次回起動に引き継ぎません。

### 安全に使うために

- GUI 常駐時に Ctrl+Alt+Esc を押すと予約実行が一時停止し、待機中の予約を破棄します。再開にはトレイメニューを使います。GUI の実行ワーカーは停止要求に応答しない場合に強制終了します。別プロセスの CLI・MCP は次の WinRobo 中断チェックで停止します。任意の Python ループや起動済み外部アプリは停止できない場合があります。
- 録画中は UI Automation がパスワード欄と判定した場合やフォーカスを確認できない場合にキー入力を除外します。独自描画の入力欄や通常欄に入力した秘密情報は識別できない場合があります。秘密情報の入力前には録画を一時停止し、生成コードを確認してください。
- エディタは実行前に構文を検査し、一部の削除・通信・外部コマンド呼び出しに確認を表示します。検査は網羅的ではありません。CLI、MCP、予約実行は対話確認なしで現在のユーザー権限で Python を実行します。信頼できるスクリプトとクライアントだけを使用してください。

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


