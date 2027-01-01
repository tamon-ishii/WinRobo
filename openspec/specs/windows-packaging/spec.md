# windows-packaging Specification

## Purpose

WinRobo を Nuitka により Windows 向けスタンドアロン実行ファイル（EXE）としてビルドし、Python 実行環境がインストールされていない Windows PC でも展開してすぐ利用できる配布用 Zip パッケージを再現性高く生成する。

## Requirements

### Requirement: Nuitka スタンドアロン EXE ビルドの自動化
システムは、単一のビルドスクリプト実行によって WinRobo 本体を Nuitka のスタンドアロンモードで Windows EXE（コンソールウィンドウ非表示）としてビルドできなければならない（SHALL）。ビルド成果物には `PySide6`、指定テーマ/ベースウィンドウ、ONNX ランタイム、OCR リソース、`winrobo` 全サブモジュール、およびユーザースクリプトが利用する主要標準ライブラリを欠落なく同梱すること。

#### Scenario: 標準ビルドによる EXE 生成
- **WHEN** 開発者が配布ビルドスクリプトを実行する
- **THEN** Nuitka ビルドが成功し、`WinRobo.exe` および必要な共有ライブラリ・データファイル一式を含むスタンドアロン出力ディレクトリが生成される

### Requirement: 配布用 Zip パッケージの生成とモデル同梱オプション
システムは、Nuitka のスタンドアロン出力ディレクトリと必要なメタファイル（README/バージョン情報等）をまとめたバージョン付き配布用 Zip ファイル（例: `dist/WinRobo-<version>-win64.zip`）を自動生成しなければならない（SHALL）。また、デフォルトでは軽量配布のため ONNX モデルを除外しつつ、明示的なオプション指定（`--bundle-models`）によりキャッシュ済み ONNX モデルを同梱した完全オフライン配布用 Zip も生成できること。

#### Scenario: 軽量配布用 Zip の生成
- **WHEN** 開発者がデフォルト設定で配布ビルドスクリプトを実行する
- **THEN** ONNX モデルを含まない軽量な配布用 Zip ファイルが `dist/` 配下に生成される

#### Scenario: オフライン完全同梱 Zip の生成
- **WHEN** 開発者が `--bundle-models` オプションを指定して配布ビルドスクリプトを実行する
- **THEN** ローカルキャッシュ済みの ONNX モデル一式を所定ディレクトリに含んだ配布用 Zip ファイルが生成される

### Requirement: ビルド済み EXE のワーカー実行モードと単体動作保証
ビルドされた `WinRobo.exe` は、通常起動時はタスクトレイ常駐 GUI として動作し、`--run-script <path>` 引数付きで起動された場合は GUI を表示せず指定された Python スクリプトを `exec()` で実行して終了コードを返すワーカーモードとして動作しなければならない（SHALL）。

#### Scenario: 外部 Python 環境なしでのワーカー実行スモークテスト
- **WHEN** 配布用 Zip を展開したディレクトリ内の `WinRobo.exe` に対し `--run-script <test_script.py>` を実行する
- **THEN** 外部 `python.exe` に依存せず `exec()` によりテストスクリプトが正常終了し、終了コード 0 と期待された出力を返す

### Requirement: 配布版の実行互換性
配布版は実行ガードと録画の保護判定に必要な Windows API バインディングを同梱し、開発版と同じ実行結果形式を提供しなければならない（SHALL）。

#### Scenario: 配布版の同時起動
- **WHEN** 先行スクリプトの実行中に別の EXE からスクリプトを実行する
- **THEN** GUI を開かず終了コード 75 を返す
