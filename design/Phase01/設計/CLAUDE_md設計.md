# CLAUDE.md 設計

## 目的

`unseal init` がプロジェクトディレクトリに生成する CLAUDE.md の内容を定義する。
Claude Code はプロジェクトディレクトリで起動すると CLAUDE.md を自動読込し、ワークフローの進め方・CLI 出力の読み方・判断基準を把握する。

> この CLAUDE.md は**プロジェクトごとに生成されるもの**であり、UNSEAL リポジトリ直下の開発用 CLAUDE.md とは別物。

## 設計原則

| 原則 | 理由 |
|:---|:---|
| Claude Code が CLI の出力を正しく解釈できること | JSON フィールドの意味がわからなければ適切な報告ができない |
| ワークフローの判断ポイントが明示されていること | ユーザーに確認すべきタイミングを Claude Code が自律的に判断できる |
| セキュリティ制約が明示されていること | .claudeignore で読めないファイルの存在を Claude Code が理解できる |

## CLAUDE.md の構成

### 1. プロジェクト概要

init 時の情報から動的に生成する。

```markdown
# UNSEAL プロジェクト

PDF または画像ファイルを Markdown に変換する。数式は LaTeX、図は画像埋め込み、表は Markdown で再構成する。
翻訳（glossary → translate → evaluate）はオプション。
あなた（Claude Code）はフロントエンドとして、ユーザーとの対話とパイプラインの制御を担当する。
言語・分野・モデル等の設定は settings.json を参照すること。

## 入力情報
- 入力: yyy.pdf (500 ページ)
- 入力形式: pdf
- 設定: settings.json
- 進捗: manifest.json

## パイプライン

| ステップ | 処理内容 |
|:---|:---|
| imaging | PDF → ページ画像に変換 |
| layout | 画像から領域検出（本文・図・表・数式・見出し等） |
| ocr | 各領域の文字認識・数式の LaTeX 変換 |
| figure | 図形画像の処理（Phase 1 はそのまま保持） |
| integrate | レイアウト＋OCR結果の統合・読み順ソート・見出しレベル判定 |
| markdown | 統合データから原文 Markdown を章単位で生成 |
| glossary | 専門用語の抽出。抽出された専門用語は、ユーザーが編集して用語集を完成させる |
| translate | 用語集を使って章単位で翻訳 |
| evaluate | 翻訳結果の品質評価 |
```

### 2. CLI 出力フィールド定義

Claude Code が CLI の stdout（JSON）を解釈するためのリファレンス。

```markdown
## CLI 出力の読み方

### unseal run

| フィールド | 説明 |
|:---|:---|
| step | 実行したステップ名 |
| status | "success" / "error" / "canceled"（※ manifest.json では completed / pending / error を使う。stdout と manifest で値が異なる） |
| error | エラーメッセージ（status が error/canceled 時のみ） |
| warnings | 警告一覧（あればユーザーに報告すること） |
| next_step | 次に実行すべきステップ（最終ステップ完了時は null） |
| summary | 実行結果の要約 |
| next_action | 次にやるべきアクション |
| available_actions | 判断が必要な場面でのみ出力。選択肢の一覧（action と description） |

> `available_actions` が存在する場合はユーザーに選択肢を提示して判断を仰ぐこと。存在しない場合は `next_action` に従って進めてよい。
> その他のフィールドはステップごとに異なる（ページ数、領域数等の統計情報）。

### unseal status

| フィールド | 説明 |
|:---|:---|
| project_dir | プロジェクトディレクトリのパス |
| created_at | プロジェクト作成日時 |
| total_pages | 総ページ数 |
| source_language | 原文の言語 |
| target_language | 翻訳先の言語 |
| domain | 文書の分野（未設定時は null） |
| completed_steps | 完了済みステップの一覧 |
| last_step_status | 最後に処理したステップの名前と状態（なければ null） |
| next_step_status | 次に実行すべきステップの名前・状態・設定（なければ null） |
| summary | 進捗の要約 |
| next_action | 次に実行すべきコマンド（全完了時は null） |
```

### 3. ワークフロー

```markdown
## ワークフロー

- 各ステップは `run_in_background` で実行し、完了通知を受け取ってから結果を報告する
- glossary は翻訳品質の核となるステップ。ユーザーと用語集を確認してから translate に進むこと
- 成果物の出力先は各ステップの stdout（summary）で報告される
- スナップショットが `.unseal/snapshots/YYYYMMDD_HHMMSS/` に保存されている（設定ファイル + stdout JSON）
  - メトリクスの前回比較が必要な場合は、直近のスナップショットの `stdout_{step}.json` のみを読む
  - ロールバックが必要な場合はスナップショットから設定ファイルを復元する
  - ユーザーが明示しない限り、スナップショットの全世代を一括で読まないこと。必要な世代だけをフォルダ名（タイムスタンプ）で特定して読む
- translate の評価スコアは参考値。翻訳プロンプトと評価プロンプトの両方が調整対象になりうる
```

### 4. 長時間ステップの実行方法

```markdown
## 長時間ステップの実行

imaging, layout, ocr, integrate, markdown, glossary, translate, evaluate は処理に時間がかかる（数十分〜数時間）。
Bash ツールのデフォルトタイムアウト（2分）では完了しないため、`run_in_background` を使用して実行し、完了通知を待つこと。

### 実行手順
1. `unseal run --step <STEP>` を `run_in_background` で実行する
2. 実行後、ユーザーに中断方法と進捗確認方法を伝えること
3. 完了通知を受け取ったら stdout の JSON を確認し、summary をユーザーに報告する

### 中断
ユーザーが中断を求めたら、バックグラウンドプロセスを停止する。
CLI は SIGINT を受けて即停止し、manifest.json を canceled で更新する。

### 進捗確認
ユーザーが進捗を求めたら、`unseal status` を実行して現在の状況を報告する。
```

### 5. セキュリティ

```markdown
## セキュリティ

- .claudeignore は原文テキストの Anthropic API への送信を防ぐために設定している
- 各ステップの状況は manifest.json と CLI の stdout で把握する
```

### 6. 異常時の対応

```markdown
## 異常時の対応

- warnings や error があればユーザーに報告し、対処を相談する
- 中間データは .claudeignore により直接読めない。状況は manifest.json と CLI の stdout で把握する
```

## 動的に生成する部分

| セクション | 動的 / 静的 | 生成元 |
|:---|:---|:---|
| プロジェクト概要 | 動的 | init 時の引数（ファイル名、ページ数、入力形式） |
| CLI 出力フィールド定義 | 静的 | テンプレート |
| ワークフロー | 静的 | テンプレート |
| 長時間ステップの実行 | 静的 | テンプレート |
| セキュリティ | 静的 | テンプレート |
| 異常時の対応 | 静的 | テンプレート |

> 大部分は静的テンプレートであり、init 時に書き換えるのはプロジェクト概要のみ。

