# cli-mcp Specification

## Purpose

外部ツールから WinRobo を利用するためのローカル CLI と標準入出力 MCP の契約を定める。

## Requirements

### Requirement: 操作情報の取得と構文検査
MCP は get_ai_manual、list_windows、inspect_ui、inspect_screen、check_script を提供しなければならない（SHALL）。画面情報は接続クライアントに返されるため、信頼できるクライアントに限り利用する。

#### Scenario: 構文だけを検査する
- **WHEN** check_script に Python コードを渡す
- **THEN** コードを実行せず構文検査の結果を返す

### Requirement: 実行結果の互換性
CLI の --run-code と --run-script の JSON 出力、および MCP の run_code と run_script は、実行器が返す結果を共通の形式で提供しなければならない（SHALL）。実行前の引数エラーやファイル不在は個別のエラー応答を許容する。

#### Scenario: Unicode 文字を出力するスクリプト
- **WHEN** 同じコードを CLI の JSON モードと MCP で実行する
- **THEN** success、cancelled、exit_code、duration_ms、error、stdout、stderr、steps を返し、標準出力の Unicode 文字を保持する

### Requirement: 信頼境界
システムはオフラインモードで組み込みモデル取得を禁止しなければならない（SHALL）。外部 AI CLI と Python コードは利用者権限で動作し、通信制限や対話承認を提供しない。

#### Scenario: オフライン時のモデル取得
- **WHEN** オフライン設定でモデル管理機能からダウンロードを要求する
- **THEN** 通信開始前に拒否し、ローカル配置を案内する
