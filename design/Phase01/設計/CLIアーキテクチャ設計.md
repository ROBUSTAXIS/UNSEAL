# CLI アーキテクチャ設計

## 基本方針

C# GUI オーケストレーターを廃止し、**Claude Code をフロントエンド**とする AI-UX CLI に方針転換する。
Python CLI は「初期化」と「各ステップの実行エンジン」に徹し、フロー制御と対話はすべて Claude Code が担う。
Claude Code 連携（CLAUDE.md 等の生成）はデフォルト動作とし、スタンドアロン利用時に `--standalone` で抑制する。

**セキュリティ前提:** Claude Code がファイルを Read すると、その内容は Anthropic API に送信される。PDF から抽出した中間データ（OCR結果・Markdown等）の送信を防ぐため、`.claudeignore` で中間データディレクトリを除外する。Claude Code が読めるのは `manifest.json`・`settings.json`・`glossary.csv`・`CLAUDE.md` のみ。各ステップの状況は manifest.json の結果サマリと CLI の stdout（JSON）で確認する。詳細はセキュリティ設計を参照。

### なぜ CLI + Claude Code か

| 観点 | C# GUI 構成 | CLI + Claude Code 構成 |
|:---|:---|:---|
| 開発コスト | GUI + FastAPI + オーケストレーター | Python CLI のみ |
| 対話・判断 | GUI 上で実装が必要 | Claude Code が自然言語で対応 |
| 中間結果の確認 | 専用ビューの実装が必要 | manifest.json のサマリと stdout で確認 |
| 用語集の編集 | エディタ UI の実装が必要 | Claude Code がファイルを編集 |
| 拡張性 | コード変更が必要 | CLAUDE.md / コマンド定義の更新で対応 |

### Claude Code に優しい CLI の原則

| 原則 | 理由 |
|:---|:---|
| 非対話（フラグで全て指定） | Bash ツールは stdin を送れない |
| JSON 出力（`--json`） | Claude Code がパース・判断しやすい |
| ステップ分離 | 途中で Claude Code が介入・判断できる |
| 終了コード（0=成功, 1=エラー） | 自動的な成否判定 |
| 中間ファイルをディレクトリに書き出し | ステップ間のデータ受け渡しと再実行が容易 |

### ローカル実行方針との関係

| 処理 | 実行場所 | 備考 |
|:---|:---|:---|
| AI モデル処理（OCR・翻訳等） | ローカル GPU | 変わらない |
| フロー制御・対話 | Claude Code（Anthropic API） | 新規 |

- データ処理自体はローカル完結を維持
- 中間データは `.claudeignore` により Claude Code から読めない（基本方針を参照）
- 機密性の高い文書には `unseal run --to translate` で Claude Code を介さない一括実行も可能

---

## プロジェクトディレクトリ構成

`中間データ設計.md` のワークフォルダ構成に準拠する。

```
output/
└── {ドキュメント名}/
    ├── manifest.json              ← 進捗・各ステップの結果サマリ（CLI が書き込む動的データ）
    ├── settings.json              ← プロジェクト設定（言語・モデル・プロンプト等）
    ├── .claudeignore              ← Claude Code の読取対象から中間データを除外
    ├── CLAUDE.md                  ← Claude Code へのワークフロー指示（デフォルト生成）
    ├── .claude/
    │   └── commands/
    │       └── unseal-run.md      ← /unseal-run スラッシュコマンド（デフォルト生成）
    ├── prompts/                   ← LLM プロンプトテンプレート（ユーザー編集可能）
    ├── image_source/               ← ステップ2: 画像化
    ├── layout_analysis/            ← ステップ3: レイアウト解析結果 JSON
    ├── crops/                     ← ステップ3: 切り出し画像
    ├── ocr_results/                ← ステップ4: OCR 結果 JSON
    ├── integrated/                ← ステップ6: 統合済み中間データ
    ├── markdown/                  ← ステップ7・9: Markdown + ブロックマップ（.blocks.json）
    ├── glossary.csv               ← ステップ8: 用語集
    └── evaluate/                  ← ステップ10: 章ごとの評価結果 JSON
```

> 各ディレクトリ内のファイル命名規則やプロパティ定義は `中間データ設計.md` を参照。
> コマンドの詳細は `コマンド設計.md` を参照。
> manifest.json の構造は `manifest設計.md` を参照。

---

## セキュリティ設計

### `.claudeignore` によるセキュリティ保護

Claude Code がファイルを Read すると、その内容は Anthropic API に送信される。
PDF から抽出した情報（OCR結果・Markdown等）の外部送信を防ぐため、`unseal init` が `.claudeignore` を自動生成する。

**生成される `.claudeignore` の内容:**
```
# PDF から抽出した中間データ — Anthropic API への送信を防止
image_source/
layout_analysis/
crops/
ocr_results/
integrated/
markdown/
*.pdf
```

**Claude Code が読めるファイル:**

| ファイル | 理由 |
|:---|:---|
| `manifest.json` | 進捗確認。各ステップの結果サマリも集約 |
| `settings.json` | 設定の確認・変更（言語・モデル・プロンプト等） |
| `glossary.csv` | 用語集の確認・編集がワークフローの中核 |
| `prompts/` | プロンプトテンプレートの確認・編集 |
| `evaluate/` | 翻訳評価の findings。Claude Code が種別ごとの対応を判断するために必要 |
| `CLAUDE.md` | ワークフロー定義 |

> `evaluate/` は原文断片を含むが、翻訳改善の判断に不可欠なため `.claudeignore` の対象外とする。機密文書では `--standalone` モードを使用する。

**設計上の帰結:**
- Claude Code は `manifest.json` の結果サマリで各ステップの成否・警告を判断する
- 個別ページの中間データ（OCR結果等）は直接読めない
- `unseal run --step` の stdout（JSON）が各ステップの結果報告を担う
- `glossary.csv` は Claude Code が直接読み書きする（用語集編集が対話の中核）
- `evaluate/` は Claude Code が直接読める（翻訳改善の判断材料として必要なため）

### セキュリティ上の注意事項

`.claudeignore` はファイル読み取りの防止のみ。以下の経路では情報が Anthropic API に送信される。

| 経路 | 例 | 対策 |
|:---|:---|:---|
| CLI の stdout | 結果サマリ | stdout には統計情報のみ含める。原文テキストを出力しない |
| glossary.csv | 専門用語の対訳 | 意識的に許容。ただし用語集にも原文の文脈が含まれうることを認識 |
| evaluate/ | 翻訳校閲の findings（原文断片を含む） | 翻訳改善に不可欠なため意識的に許容。機密文書では `--standalone` を使用 |
| ユーザーの発言 | 「3ページ目の数式が〜」 | ユーザーの判断に委ねる。CLAUDE.md に注意喚起を記載 |

**方針:** UNSEAL は公開された技術資料の翻訳を主な用途とする。第三者の著作物を扱う以上、原文テキストが外部 API に送信されないよう `.claudeignore` とstdout設計で最大限防止する。ただし完全な防止はできないため、機密文書には `--standalone` + `--to translate` を推奨する。

---

## Claude Code 連携の仕組み

### 役割分担

```
ユーザー ←自然言語対話→ Claude Code ←CLI実行→ unseal CLI ←モデル呼出→ AI モデル（ローカル GPU）
```

- **unseal CLI**: 各ステップの実行エンジン。非対話。JSON で結果を返す
- **Claude Code**: フロー制御・ユーザー対話・用語集の確認と編集
- **CLAUDE.md**: Claude Code に「何をどの順で進めるか」を教える指示書
- **`.claude/commands/`**: 定型操作をスラッシュコマンド化

### Claude Code がフローを知る方法

Claude Code は自動的にはワークフローを知らない。以下の仕組みで教える:

1. **`unseal init`** がプロジェクト内に CLAUDE.md をデフォルト生成（`--standalone` で抑制）
2. Claude Code 起動時に CLAUDE.md を自動読込
3. ユーザーが「実行して」と言えば、CLAUDE.md の手順に従って進行
4. スラッシュコマンド `/unseal-run` で定型フローを起動することも可能

### 生成される CLAUDE.md の内容

詳細は `CLAUDE_md設計.md` を参照。以下は概要:

- **プロジェクト概要** — 入力ファイル名・ページ数・入力形式（init 時に動的生成）
- **CLI 出力フィールド定義** — init / run / status の各 JSON フィールドの意味（静的テンプレート）
- **ワークフロー** — `unseal status` で設定確認 → ステップ順次実行 → glossary 編集 → translate（静的テンプレート）
- **セキュリティ** — .claudeignore で読めないディレクトリの一覧、読み書きできるファイルの一覧（静的テンプレート）
- **異常時の対応** — warnings / error / 中間データへの質問の扱い（静的テンプレート）

### 生成される `.claude/commands/unseal-run.md` の内容（例）

```markdown
UNSEAL パイプラインを実行します。

1. `unseal status .` で現在の進捗を確認
2. 次の未完了ステップから順に実行
3. 各ステップの完了後、結果サマリをユーザーに報告
4. glossary ステップ後は用語集を提示し、編集の有無を確認
5. 全ステップ完了後、最終成果物のパスを報告
```

---

## 利用フロー

### 典型的なフロー（Claude Code 利用）

```
# ---- ターミナルで初期化 ----
> unseal init ./xxx/yyy.pdf -o ./output

# ---- Claude Code でプロジェクトを開く ----
> cd ./output/yyy
> claude                           # Claude Code 起動（CLAUDE.md を自動読込）

# ---- Claude Code との対話 ----
ユーザー:  実行して
Claude:    (unseal status . を実行)
           500ページのPDFです。設定:
           - 言語: 英語 → 日本語
           - モデル: gemma3:12b
           - 分野: 機械工学
           変更しますか？
ユーザー:  そのままでいい
Claude:    (unseal run . --step imaging を実行)
           画像化完了（500ページ）。
           (unseal run . --step layout を実行)
           レイアウト解析完了。警告なし。
           (unseal run . --step ocr を実行)
           OCR 完了。警告: 3ページ目の数式認識に低信頼度あり。
           続行しますか？
ユーザー:  続けて
Claude:    ...（各ステップ進行）...
           用語集を抽出しました。glossary.csv を確認します（128語）:
             - thermal conductivity → 熱伝導率
             - yield strength → 降伏強度
           編集しますか？
ユーザー:  conductivity は「熱伝導度」にして
Claude:    （glossary.csv を編集）翻訳ステップに進みます...
           完了。最終結果: markdown/ja/
```

### CLI のみで使う場合（スタンドアロン）

```bash
unseal init ./xxx/yyy.pdf -o ./output --standalone
unseal run ./output/yyy --to translate
```

---

## 検討事項（すべて解決済み）

- ~~Claude Code 連携のデフォルト化~~ → デフォルトで CLAUDE.md 等を生成、`--standalone` で抑制。`CLAUDE_md設計.md`・`ファイルアクセス制限設計.md` で設計確定済み
- ~~VRAM 管理~~ → `--step` はプロセス起動→終了で自動解放。`--to` はステップごとにモデルをロード→解放。VRAM 使用量は imgsz・dpi 等のパラメータで調整可能（`パラメータとメトリクス設計.md` 参照）。LLM の VRAM はモデルサイズに依存し CLI 側で管理する対象ではない
- ~~将来の GUI 化~~ → CLI が非対話・JSON 出力のため GUI からも呼べる。ただし Claude Code をフロントエンドとする AI-UX CLI が本命であり、GUI 化は優先度低。CLI 完成後に必要に応じて検討
