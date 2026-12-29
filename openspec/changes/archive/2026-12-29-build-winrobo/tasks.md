# Tasks

## 1. プロジェクトセットアップ・依存環境整備

- [x] 1.1 `pyproject.toml` にパッケージ構成（`src/winrobo/`）および依存ライブラリ（`PySide6`, `pywinauto`, `onnxruntime` / `onnxruntime-directml`, `rapidocr-onnxruntime`, `tokenizers`, `huggingface-hub`, `mss`, `Pillow`, `pynput`, `httpx`, `APScheduler`, `pytest`）、dev 依存（`nuitka`）、ならびに Git 依存（`tamon-ishii/pyside6-dark-theme`, `tamon-ishii/pyside6-base-main-window`）を定義し、Python バージョン互換性を確認の上インストールが成功することを `python -c "import PySide6, pywinauto, onnxruntime"` で検証する
- [x] 1.2 インストールした `pyside6-dark-theme` と `pyside6-base-main-window` の公開モジュール・クラス・テーマ適用 API を確認し、最小の PySide6 起動スモークスクリプトでダークテーマ適用済みベースウィンドウがエラーなく生成できることを検証する
- [x] 1.3 `src/winrobo/` 配下のパッケージ階層と設定管理モジュール（`src/winrobo/config/settings.py`）を作成し、設定の保存・読み込み・デフォルト値検証の単体テストが `pytest` で通ることを確認する

## 2. 完全ローカル ONNX OmniParser 視覚認識パイプライン

- [x] 2.1 `src/winrobo/vision/screen_capture.py`（`mss` ベースの全画面・ウィンドウ領域キャプチャと DPI 座標メタデータ）と `src/winrobo/vision/model_manager.py`（ONNX モデルのローカルキャッシュ管理・欠落時エラー通知・Hugging Face からの取得）を実装し、単体テストでモデル未配置エラーとキャッシュパス解決を検証する
- [x] 2.2 `src/winrobo/vision/yolo_detector.py`（`onnxruntime` による YOLOv8 `icon_detect` ONNX 推論・前処理・NMS 後処理）と `src/winrobo/vision/ocr_engine.py`（`rapidocr-onnxruntime` による OCR 抽出）を実装し、モック/サンプル画像を用いた単体テストでバウンディングボックスとテキスト抽出を検証する
- [x] 2.3 `src/winrobo/vision/florence_captioner.py`（Florence-2 ONNX encoder/decoder + `tokenizers` によるアイコンキャプション生成）と `src/winrobo/vision/pipeline.py`（OCR 一致時の Lazy Captioning・DirectML/CPU EP 自動選択・オフライン完結動作）を実装し、モックセッションおよび結合テストで要素リスト出力とスキップ最適化を検証する

## 3. `winrobo` コア自動化エンジンと統一 API

- [x] 3.1 `src/winrobo/core/native_backend.py`（`pywinauto` UIA/Win32 ラッパー）、`src/winrobo/core/input_driver.py`（物理ピクセル座標ベースのクリック・ダブルクリック・右クリック・文字列入力・キー送信）、および `src/winrobo/core/errors.py` を実装し、単体テストで入力ドライバとエラー型を検証する
- [x] 3.2 `src/winrobo/core/resolver.py`（ネイティブ優先 → ONNX 視覚認識フォールバック、および `mode="auto" | "native" | "vision"` 明示指定対応）と `src/winrobo/core/robot.py`・`src/winrobo/__init__.py` の公開シンプル API（`launch`, `window`, `click`, `type_text`, `press`, `wait_for`, `exists`, `sleep`）を実装し、フォールバック分岐とタイムアウトの単体テストが通ることを確認する
- [x] 3.3 `src/winrobo/core/runner.py`（`exec()` ベースのスクリプト実行器、および Nuitka スタンドアロン EXE 互換の `--run-script <path>` 自己起動ワーカー子プロセス実行・中断シグナルによる安全な停止・ステップ単位の構造化ログ出力）を実装し、正常完了・例外終了・実行中断の単体テストを検証する

## 4. 操作録画と Python コード生成

- [x] 4.1 `src/winrobo/recorder/hook.py`（`pynput` グローバルフック・開始/一時停止/再開/停止・WinRobo 自身のウィンドウ除外）と `src/winrobo/recorder/inspector.py`（クリック位置のウィンドウ情報・UIA 要素メタデータおよび相対座標フォールバック取得）を実装し、除外判定とイベント記録の単体テストを検証する
- [x] 4.2 `src/winrobo/recorder/coalescer.py`（連続キー入力の文字列統合・冗長イベント除去）と `src/winrobo/recorder/codegen.py`（`winrobo` API 準拠 Python スクリプト生成および `ast.parse` 構文検証）を実装し、代表的な操作列から構文エラーのない期待コードが生成されることを単体テストで検証する

## 5. マルチプロバイダ AI スクリプト生成

- [x] 5.1 `src/winrobo/ai/provider.py`（`BaseLLMProvider` 抽象基底クラスとプロバイダレジストリ）および `src/winrobo/ai/providers/` 配下の `openai_compat.py`（OpenAI / ローカル LLM）、`gemini.py`、`claude.py` を `httpx` ベースで実装し、モック HTTP レスポンスおよび API キー未設定エラーの単体テストを検証する
- [x] 5.2 `src/winrobo/ai/prompt_builder.py`（`winrobo` 公開 API リファレンス埋め込みシステムプロンプト＋任意画面コンテキスト付与）と `src/winrobo/ai/generator.py`（コードブロック抽出・AST 構文検証・自動実行禁止ガード）を実装し、正常応答・不正構文応答の単体テストを検証する

## 6. 拡張可能なトリガー・スケジューラ基盤

- [x] 6.1 `src/winrobo/scheduler/trigger.py`（`BaseTrigger` ABC・`TriggerEvent`・`TriggerRegistry`）および `src/winrobo/scheduler/triggers/time_trigger.py`（cron / interval / date 時刻トリガー）を実装し、単体テストで時刻発火・無効化状態・カスタムトリガー新規登録の拡張性を検証する
- [x] 6.2 `src/winrobo/scheduler/store.py`（スクリプト・ジョブ・実行履歴の永続化）と `src/winrobo/scheduler/engine.py`（全トリガーのライフサイクル管理・単一実行排他キューのキュー待機/スキップポリシー）を実装し、同時発火時の排他制御と履歴記録を単体テストで検証する

## 7. タスクトレイ常駐 PySide6 GUI アプリケーション

- [x] 7.1 `src/winrobo/gui/app.py`（`pyside6-dark-theme` 適用・DPI Awareness 設定）、`src/winrobo/gui/main_window.py`（`pyside6-base-main-window` 継承・閉じる操作時のトレイ格納）、`src/winrobo/gui/tray.py`（タスクトレイアイコン・表示/一時停止/録画開始/完全終了メニュー）、およびエントリポイント `main.py` を実装し、オフスクリーン起動テストでウィンドウ・トレイ初期化と closeEvent 動作を検証する
- [x] 7.2 `src/winrobo/gui/views/scripts_view.py`（スクリプト一覧・Python エディタ・即時実行/緊急停止）と `src/winrobo/gui/views/logs_view.py`（リアルタイムログ・履歴表示）を実装し、バックグラウンド実行中に GUI が応答可能であることと停止シグナル連携をテストで検証する
- [x] 7.3 `src/winrobo/gui/views/recorder_view.py`（録画開始/一時停止/停止・生成コードのプレビューとエディタ保存）と `src/winrobo/gui/views/ai_view.py`（自然言語指示入力・プロバイダ表示・生成コード検証結果とエディタ反映）を実装し、各ビューのシグナル連携をテストで検証する
- [x] 7.4 `src/winrobo/gui/views/schedule_view.py`（時刻スケジュール追加/編集/有効切替・次回実行時刻表示・将来の条件トリガー拡張対応 UI）と `src/winrobo/gui/views/settings_view.py`（LLM プロバイダ設定・ONNX モデル状態/ダウンロード・Execution Provider 切替）を実装し、設定保存とスケジューラ反映をテストで検証する

## 8. Nuitka EXE ビルド & 配布用 Zip 生成

- [x] 8.1 `scripts/build_dist.py`（Nuitka `--standalone` ビルド実行、`PySide6`・`onnxruntime`・`rapidocr_onnxruntime`・`winrobo`・主要標準ライブラリの明示同梱、`dist/WinRobo-<version>-win64.zip` 生成、および `--bundle-models` オプション対応）を実装し、`--dry-run` モードおよび Zip パッケージング処理の単体テストが `pytest` で通ることを検証する
- [x] 8.2 `scripts/build_dist.py` による実 Nuitka ビルドおよび配布用 Zip 生成を実行し、展開後の `WinRobo.exe --run-script <smoke_script.py>` が外部 Python 環境に依存せず `exec()` で正常終了することを確認する

## 9. 結合検証

- [x] 9.1 全単体テスト（`pytest`）のパスを確認し、アプリ起動 → スクリプト登録（手動/録画/AI 生成） → 時刻スケジュール設定 → トレイ格納状態での自動実行とログ記録 → トレイメニューからの完全終了までの一連の結合スモークテストを実施して動作を確認する
- [x] 9.2 自身が考えた高難度な Windows 自動操作シナリオ（ネイティブ UIA＋非 UIA／Canvas 描画の ONNX 視覚認識フォールバック＋複数ウィンドウ連携＋動的待機・ファイル検証＋スケジューラ自動実行＋ビルド済み EXE 実行）を作成・実行し、失敗や弱点を自律的に特定して機能追加・改善を繰り返し、全シナリオが安定成功することを検証する
