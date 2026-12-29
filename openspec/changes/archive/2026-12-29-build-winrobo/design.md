# Design

## Context

WinRobo の目的と要件については [proposal.md](proposal.md) および `specs/` 配下の各仕様書を参照。
現時点のリポジトリは新規 PyCharm プロジェクトであり、`pyproject.toml`（`requires-python = ">=3.14"`）とサンプル `main.py` のみが存在する。また、GUI 基盤として指定された 2 つの GitHub リポジトリ（`tamon-ishii/pyside6-dark-theme`、`tamon-ishii/pyside6-base-main-window`）はオフラインの計画フェーズ時点では未取得であるため、依存インストール時に公開 API を確認して統合する前提とする。

## Goals / Non-Goals

**Goals:**
- `pywinauto` と完全ローカル ONNX 版 `OmniParser v2` を単一のシンプルな Python モジュール（`winrobo`）として統合し、手動作成・録画生成・AI 生成の 3 系統すべてで同一の API を出力・実行できるようにする
- PyTorch を使わず `onnxruntime`（CPU / DirectML）のみで `OmniParser v2` の全工程（アイコン検出・OCR・アイコンキャプション）をローカル完結させる
- 初期バージョンでは時刻トリガーのみを実装しつつ、将来の条件トリガー追加時にスケジューラ本体や永続化スキーマの破壊的変更を不要にする
- `pyside6-base-main-window` + `pyside6-dark-theme` 上でタスクトレイ常駐し、スクリプト実行中も GUI がブロックされない安全なアーキテクチャを実現する
- Nuitka によるスタンドアロン EXE ビルドおよび配布用 Zip 生成スクリプトを提供し、Python 非導入環境でも `exec()` によりユーザースクリプトを実行可能にする

**Non-Goals:**
- 初期バージョンでのウィンドウ監視・ファイル監視・グローバルホットキー・画面変化などの条件トリガー実装（拡張ポイントの設計・検証のみ行う）
- クラウド同期、複数 PC 間の分散実行、または Web UI でのリモート操作
- 管理者権限（UAC 昇格）アプリを非昇格プロセスから操作するための権限バイパス機構（OS 仕様に従い、必要時は WinRobo 自体の管理者起動を案内する）

## Architecture & Module Layout

```text
scripts/
└── build_dist.py               # Nuitka スタンドアロン EXE ビルド & 配布用 Zip 生成スクリプト
src/winrobo/
├── __init__.py                 # 公開シンプル API (Robot, connect, launch, click, ...)
├── core/
│   ├── robot.py                # Robot / Window ファサード
│   ├── resolver.py             # ハイブリッド要素解決 (pywinauto -> ONNX OmniParser)
│   ├── native_backend.py       # pywinauto (UIA / Win32) ラッパー
│   ├── input_driver.py         # マウス・キーボード送出 & DPI 座標変換
│   ├── runner.py               # スクリプト実行器 (別プロセス/スレッド・中断制御・ログ収集)
│   └── errors.py               # ElementNotFoundError, ModelMissingError, ExecutionCancelledError
├── vision/
│   ├── pipeline.py             # OmniParserOnnxPipeline (YOLO + RapidOCR + Florence-2)
│   ├── yolo_detector.py        # YOLOv8 ONNX アイコン検出
│   ├── ocr_engine.py           # RapidOCR ONNX テキスト検出・認識
│   ├── florence_captioner.py   # Florence-2 ONNX アイコンキャプション生成
│   ├── model_manager.py        # Hugging Face からの ONNX モデル取得・ローカルキャッシュ管理
│   └── screen_capture.py       # mss ベースの高速画面/ウィンドウキャプチャ
├── recorder/
│   ├── hook.py                 # pynput グローバルマウス/キーボードフック
│   ├── inspector.py            # クリック座標下の UIA 要素メタデータ取得
│   ├── coalescer.py            # 連続キー入力統合・ノイズ除去
│   └── codegen.py              # イベント列 -> winrobo Python コード生成 (AST 検証付き)
├── ai/
│   ├── provider.py             # BaseLLMProvider ABC & レジストリ
│   ├── providers/
│   │   ├── openai_compat.py    # OpenAI / ローカル LLM (Ollama, LM Studio 等)
│   │   ├── gemini.py           # Google Gemini API
│   │   └── claude.py           # Anthropic Claude API
│   ├── prompt_builder.py       # winrobo API リファレンス付きシステムプロンプト構築
│   └── generator.py            # コード抽出・AST 構文検証
├── scheduler/
│   ├── trigger.py              # BaseTrigger ABC, TriggerEvent, TriggerRegistry
│   ├── triggers/
│   │   └── time_trigger.py     # cron / interval / one-shot 時刻トリガー
│   ├── engine.py               # SchedulerEngine (ライフサイクル管理 + 排他実行キュー)
│   └── store.py                # JSON / SQLite によるスクリプト・ジョブ・実行履歴永続化
├── config/
│   └── settings.py             # アプリ設定（LLM プロバイダ・ONNX EP・モデルパス・トレイ動作）
└── gui/
    ├── app.py                  # QApplication + pyside6-dark-theme + QSystemTrayIcon 初期化
    ├── main_window.py          # pyside6-base-main-window 継承メインウィンドウ
    ├── tray.py                 # タスクトレイアイコン・コンテキストメニュー・通知
    └── views/
        ├── scripts_view.py     # スクリプト一覧 & Python エディタ & 実行/停止
        ├── recorder_view.py    # 録画制御パネル & 生成コードプレビュー
        ├── ai_view.py          # AI プロンプト入力 & 生成結果レビュー
        ├── schedule_view.py    # 時刻スケジュール管理（将来の条件トリガー拡張 UI 対応）
        ├── logs_view.py        # リアルタイム実行ログ & 履歴ビュー
        └── settings_view.py    # LLM 設定・ONNX モデルダウンロード/プロバイダ設定
```

## Decisions

### 1. `winrobo` 公開 API の設計（シンプルさ最優先のファサード）
- **Decision**: スクリプト側からは `import winrobo as wr` のように最小限のコードで書ける高レベル API（`wr.launch(...)`, `wr.window("メモ帳")`, `win.click("保存")`, `win.type_text("hello")`, `win.press("enter")`, `win.wait_for("完了", timeout=10)`, `wr.sleep(1)`）を提供する。すべての操作メソッドは `mode: Literal["auto", "native", "vision"] = "auto"` と `timeout: float = 5.0` を受け取る。
- **Rationale**: 手動執筆・録画出力・AI 生成の 3 経路すべてで同じ簡潔な DSL 風 API を使うことで、AI の生成精度と人間の可読性・保守性が大幅に向上する。
- **Alternatives Considered**: `pywinauto` のオブジェクトをそのまま露出する案は、OmniParser 結果との統一性が失われ、録画・AI 生成コードが複雑化するため不採用。

### 2. OmniParser v2 の完全ローカル ONNX パイプライン化
- **Decision**: PyTorch を一切依存に含めず、以下の 3 段 ONNX パイプラインを `onnxruntime`（Windows GPU 環境では `onnxruntime-directml` を自動選択、非対応時は `CPUExecutionProvider` へフォールバック）上で実行する。
  1. **Icon Detect**: `onnx-community/OmniParser-v2.0_icon_detect`（YOLOv8 ONNX）によるインタラクティブ要素のバウンディングボックス検出
  2. **OCR**: `rapidocr-onnxruntime`（PaddleOCR ベースの軽量 ONNX）による画面内テキスト抽出
  3. **Icon Caption**: `onnx-community/OmniParser-v2.0_icon_caption`（Florence-2 ONNX encoder/decoder + `tokenizers`）による非テキストアイコンの機能説明生成
  さらにパフォーマンス最適化として、検索クエリが OCR テキストに高スコアで一致した場合は重い Florence-2 キャプション生成をスキップし、テキスト一致しないアイコン検索時にのみ対象クロップへ Florence-2 を遅延実行する（Lazy Captioning）。
- **Rationale**: PyTorch + CUDA は数 GB のサイズと環境依存トラブルが大きい。ONNX Runtime + DirectML なら Windows 標準 GPU（NVIDIA / AMD / Intel）を活用でき、CPU のみでも動作する完全ローカル実行が可能。
- **Alternatives Considered**: 外部 HTTP サーバー方式はユーザー要件（完全ローカル ONNX 実行）に反するため不採用。ただし内部的には `VisionBackend` 抽象インターフェースを介すため、将来のバックエンド差し替え余地は残す。

### 3. 拡張可能なトリガー・スケジューラ基盤
- **Decision**: トリガーを `BaseTrigger` 抽象基底クラス（`start(callback)`, `stop()`, `next_run_time()`）と `TriggerRegistry`（`type: str` → トリガークラス）で抽象化し、ジョブ定義を `{id, script_id, enabled, trigger_type, trigger_config, concurrency_policy}` 形式で永続化する。初期実装は `trigger_type="time"`（`cron` / `interval` / `date`）のみを提供し、バックエンドに `APScheduler`（または軽量スケジューラループ）を使用する。実行層には単一実行排他キュー（`ExecutionQueue`）を置き、デフォルトで同時 UI 操作を防止する。
- **Rationale**: 将来 `trigger_type="window"`, `"file"`, `"hotkey"`, `"screen"` を追加する際、レジストリへのクラス登録と設定フォームの追加だけでスケジューラ本体・履歴管理・排他制御をそのまま再利用できる。
- **Alternatives Considered**: `APScheduler` のジョブモデルを GUI や永続化へ直接結合する案は、非時刻トリガー（イベント駆動）への拡張が困難になるため不採用。

### 4. マルチプロバイダ AI コード生成（統一 HTTP アダプタ + AST 検証）
- **Decision**: `httpx` ベースの軽量 `BaseLLMProvider` アダプタを実装し、`openai`（および Ollama / LM Studio / vLLM 等の OpenAI 互換エンドポイント）、`gemini`、`claude` の 3 系統アダプタで全主要プロバイダを網羅する。API キーは Windows Credential Manager（`keyring`）または設定ファイル（マスク表示）で管理する。生成結果は Markdown コードフェンスから Python コードを抽出し、`ast.parse()` で構文検証した上でエディタへ提示し、自動実行は絶対に行わない。
- **Rationale**: 各社 SDK をすべて依存に入れるとバージョン競合やサイズ肥大を招きやすい。REST API を `httpx` で直接ラップすれば依存が最小限になり、タイムアウト・キャンセル・ローカル LLM 対応も統一できる。
- **Alternatives Considered**: `litellm` 等のラッパーライブラリは依存が重く Python 3.12+ でのパッケージ競合リスクがあるため不採用。

### 5. スクリプト実行の分離と安全な中断（Nuitka 互換 `exec()` ワーカー）
- **Decision**: ユーザー自動化スクリプトの実行は Python の組み込み `compile()` + `exec()` を使用する。その上で GUI メインスレッド（Qt イベントループ）のブロック防止と確実な緊急停止を両立するため、エントリポイント（`main.py` / ビルド後の `WinRobo.exe`）に `--run-script <script_path>` ワーカーモードを実装する。GUI は自分自身（`sys.executable`、開発時は `python main.py --run-script ...`、Nuitka EXE 時は `WinRobo.exe --run-script ...`）を子プロセスとして起動し、子プロセス内で `exec()` によりスクリプトを実行する（軽量実行用の同一プロセス内スレッド `exec()` モードも内部オプションとして保持）。標準出力・構造化ステップログはパイプ経由でリアルタイムに GUI のログビューへストリーミングする。
- **Rationale**: Nuitka スタンドアロン EXE には CPython ランタイムが組み込まれているため `exec()` がネイティブに動作する。外部 `python.exe` を前提とせず `WinRobo.exe --run-script` で自己起動することで、配布環境でも完全単体動作しながら、スクリプトがフリーズした場合でも子プロセス強制終了による確実な緊急停止が可能になる。
- **Alternatives Considered**: `subprocess` でシステム側の `python.exe` を呼ぶ案は Python 未導入環境で動かないため不採用。GUI と同一プロセス内のスレッド `exec()` のみにする案は、無限ループや C 拡張ブロック時に安全に強制停止できないためデフォルト不採用。

### 6. PySide6 GUI 基盤とタスクトレイ常駐
- **Decision**: `tamon-ishii/pyside6-base-main-window` を継承した `WinRoboMainWindow` を構築し、起動時に `tamon-ishii/pyside6-dark-theme` を適用する。`closeEvent` をオーバーライドして「トレイへ最小化」をデフォルト動作とし、`QSystemTrayIcon` から表示/非表示・スケジューラ一時停止・録画開始・完全終了を提供する。
- **Rationale**: ユーザー指定の 2 リポジトリを最大限活かしつつ、常駐型 Windows ユーティリティとしての標準的な UX を実現するため。

### 7. Nuitka スタンドアロン EXE ビルドと配布用 Zip スクリプト
- **Decision**: `scripts/build_dist.py` を用意し、Nuitka の `--standalone` モード（`--windows-console-mode=disable`, `--enable-plugin=pyside6`, `--output-filename=WinRobo.exe`）でビルドした後、`pyproject.toml` のバージョンを読み取って `dist/WinRobo-<version>-win64.zip` を自動生成する。ユーザースクリプトが `exec()` 内で動的に `import` する `winrobo` 全サブモジュールおよび主要標準ライブラリ（`time`, `datetime`, `pathlib`, `re`, `json`, `os`, `math`, `random`, `csv`, `urllib` 等）は `--include-package` / `--include-module` で明示同梱し、`onnxruntime`・`rapidocr_onnxruntime`・`pyside6-dark-theme` のデータファイルも `--include-package-data` で確実に含める。ONNX モデルはデフォルトでは Zip から除外して軽量化し、`--bundle-models` フラグ指定時のみローカルキャッシュ済みモデルを同梱する。
- **Rationale**: `--onefile` ではなく `--standalone` + 配布用 Zip を採用することで、起動時の一時フォルダ展開コスト（PySide6 + ONNX Runtime で数秒〜十数秒）とアンチウイルス誤検知リスクを大幅に抑えられる。
- **Alternatives Considered**: PyInstaller ではなくユーザー指定の Nuitka を採用。`--onefile` は起動遅延とモデル/DLL 展開のオーバーヘッドが大きいため不採用。

## Risks / Trade-offs

- **[Python 3.14 とのバイナリ wheel 互換性]** → 現在の `.venv` は Python 3.14.2 だが、`onnxruntime` / `onnxruntime-directml` / `rapidocr-onnxruntime` / `PySide6` / `pywinauto` の一部が Python 3.14 用 wheel を未提供である可能性が高い。実装フェーズの最初（Task 1.1）でインストール検証を行い、未対応パッケージがあれば `pyproject.toml` を Python 3.12 LTS（`>=3.12,<3.14` 等）へ調整する。
- **[Florence-2 ONNX の CPU 推論速度]** → CPU のみで大量のアイコンを毎回キャプション生成すると数秒〜十数秒かかる。対策として ① `onnxruntime-directml` による Windows GPU アクセラレーション優先、② OCR で一致した要素は Florence-2 をスキップする Lazy Captioning、③ 同一ウィンドウ画面のフレームキャッシュを導入する。
- **[`tamon-ishii/pyside6-*` の未確認 API]** → 計画時点ではネットワーク制限により 2 リポジトリのソース未確認。実装 Task 1.2 で依存インストール直後にインポートパスと基底クラス・テーマ適用関数を確認し、`gui/app.py` および `gui/main_window.py` を適合させる。
- **[Windows DPI スケーリングと座標ズレ]** → 高 DPI 環境（125%/150%/200%）で `mss` の物理ピクセル座標と `pywinauto` / マウス API の論理座標がズレるリスクがある。対策としてアプリ起動時に Per-Monitor V2 DPI Awareness を宣言し、`input_driver.py` で一貫して物理ピクセル座標系を使用する。
- **[UAC 昇格ウィンドウの操作不可]** → 非管理者権限の WinRobo からは管理者権限アプリへのクリック・フックが OS によりブロックされる。検出時に警告ログを出力し、必要に応じた管理者権限起動をユーザーへ案内する。
- **[Nuitka ビルド時の動的インポート漏れ・DLL 欠落]** → `exec()` で実行されるユーザースクリプトが `import` するモジュールや、`onnxruntime` / `rapidocr_onnxruntime` / `pywinauto` の遅延ロード DLL が Nuitka の静的解析から漏れるリスクがある。対策として `scripts/build_dist.py` に明示的な `--include-package` / `--include-module` / `--include-package-data` リストを定義し、ビルド直後に生成 EXE に対して `--run-script` スモークテストを自動実行する。
