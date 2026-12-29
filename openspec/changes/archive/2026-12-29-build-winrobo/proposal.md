# Proposal

## Why

Windows 上の定型業務を自動化する際、`pywinauto` だけでは Electron・WebView・Canvas・ゲーム系・カスタム描画などの UI 要素を検出できず自動化が破綻するケースが多い。一方で視覚ベースのみの自動化は速度・安定性に欠ける。`pywinauto` と完全ローカル実行（ONNX Runtime）の `OmniParser` を単一のシンプルな Python モジュール（`winrobo`）に統合し、タスクトレイ常駐の PySide6 GUI からスクリプト作成・操作録画・AI コード生成・スケジュール実行までを一貫して行える Windows 自動操作ソフト「WinRobo」を構築する。

## What Changes

- `pywinauto`（ネイティブ UIA/Win32 検出）と完全ローカル ONNX 構成の `OmniParser v2`（YOLOv8 ONNX + RapidOCR ONNX + Florence-2 ONNX）を統合したシンプルな自動化 API モジュール `winrobo` を新設する
- ユーザーのマウス・キーボード操作を録画し、`winrobo` モジュールを使った可読性の高い Python スクリプトへ変換する操作録画機能を追加する
- OpenAI / Gemini / Claude / ローカル LLM（OpenAI 互換 API）など複数プロバイダを切り替え可能な AI Python スクリプト生成機能を追加する
- 初期バージョンでは時刻指定（定時・インターバル・ワンショット）に対応しつつ、将来的にウィンドウ出現・ファイル監視・ホットキー・画面条件などのトリガーを容易に追加できる拡張可能なトリガー・スケジューラ基盤を構築する
- `tamon-ishii/pyside6-base-main-window` と `tamon-ishii/pyside6-dark-theme` を基盤としたタスクトレイ常駐型 PySide6 GUI アプリケーションを構築する
- Nuitka によるスタンドアロン EXE ビルドおよび配布用 Zip 生成スクリプト（`scripts/build_dist.py`）を追加し、Python 非導入の Windows 環境でも EXE 単体起動および `exec()` ベースの自動化スクリプト実行ができるようにする

## Capabilities

### New Capabilities

- `automation-engine`: `pywinauto` とローカル ONNX 版 `OmniParser` を統合したシンプルな `winrobo` Python モジュールおよびハイブリッド UI 要素解決・操作実行エンジン
- `action-recorder`: ユーザーのマウス・キーボード操作および対象 UI 情報を録画し、編集可能な `winrobo` Python スクリプトへ自動変換する機能
- `ai-script-generator`: 複数 LLM プロバイダ（OpenAI / Gemini / Claude / ローカル LLM）を切り替えて、自然言語の指示から `winrobo` Python スクリプトを生成・検証する機能
- `trigger-scheduler`: 初期対応の時刻トリガー（cron / 間隔 / 日時指定）に加え、将来の条件トリガー（ウィンドウ・ファイル・ホットキー・画面変化等）をプラグイン形式で追加できる拡張可能な実行スケジューラ
- `tray-gui-app`: `pyside6-base-main-window` と `pyside6-dark-theme` を用いたタスクトレイ常駐 GUI（スクリプト管理・エディタ・録画操作・AI 生成・スケジュール設定・実行ログ・設定画面）
- `windows-packaging`: Nuitka によるスタンドアロン EXE ビルドおよび配布用 Zip パッケージング自動化（ビルド済み EXE 単体での起動および `exec()` ベースのユーザースクリプト実行保証）

### Modified Capabilities

<!-- 新規プロジェクトのため変更対象となる既存 capability はなし -->

## Impact

- **新規コードベース**: `src/winrobo/` 配下に自動化エンジン、ONNX 推論パイプライン、録画、AI 生成、スケジューラ、PySide6 GUI を新設（既存 `main.py` をエントリポイントとして刷新）。加えて `scripts/build_dist.py` に Nuitka スタンドアロンビルド・配布用 Zip 生成スクリプトを追加
- **外部依存パッケージ**:
  - GUI: `PySide6`, `pyside6-dark-theme` (`git+https://github.com/tamon-ishii/pyside6-dark-theme.git`), `pyside6-base-main-window` (`git+https://github.com/tamon-ishii/pyside6-base-main-window.git`)
  - 自動操作: `pywinauto`, `pynput`, `mss`, `Pillow`
  - ローカル OmniParser（ONNX）: `onnxruntime`（または Windows GPU 対応 `onnxruntime-directml`）, `rapidocr-onnxruntime`, `tokenizers`, `numpy`, `huggingface-hub`（ONNX モデル取得・キャッシュ）
  - スケジューラ: `APScheduler`（または軽量カスタム cron/interval ループ）
  - AI 連携: `httpx`（または各公式 SDK / 統一プロバイダアダプタ）
  - ビルド・配布（dev 依存）: `nuitka`
- **実行環境制約**: 現在の `.venv` は Python 3.14.2 だが、`PySide6`・`pywinauto`・`onnxruntime`・`rapidocr-onnxruntime` のビルド済み wheel 対応状況に応じ、`pyproject.toml` の対応 Python バージョン（例: Python 3.12 LTS 推奨）の調整が必要になる可能性がある
