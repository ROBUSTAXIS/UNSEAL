# unseal run --step markdown テストケース一覧

自動テスト: `src/tests/test_06_markdown.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_06_markdown.py -v
```

前提:

1. integrate ステップまで完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\06_markdown\generate_all.bat
   ```

## ステップの概要

markdown ステップは以下を行う:

1. integrated/ のページ別 JSON を読み込み、heading_level=1 の title でチャプター分割
2. region_type に応じた Block クラスで Markdown 変換（ルールベース、LLM 不使用）
3. 関連ブロックのマージ（figure + figure_caption、table + table_caption 等）
4. block_id コメント（`<!-- block:N -->`）を各ブロックに付与
5. markdown/src/ にチャプター別 .md と .blocks.json を出力

**Ollama 不使用。** ルールベース変換のみ。

### 出力ディレクトリ

```
markdown/
└── src/
    ├── 00_frontmatter.md            # チャプター 0（heading_level=1 の前）
    ├── 00_frontmatter.blocks.json
    ├── 01_chapter.md                # チャプター 1
    ├── 01_chapter.blocks.json
    ├── 01_chapter/                  # 画像ファイル格納
    │   ├── fig_001.png
    │   └── table_001.png
    ├── 02_chapter.md
    ├── 02_chapter.blocks.json
    └── ...
```

### 設定パラメータ（settings.json）

markdown ステップに設定パラメータはない（LLM 不使用）。

### 変換ルール

| region_type | Block クラス | 変換内容 |
|:---|:---|:---|
| title | TitleBlock | heading_level に応じて `# ` 〜 `### ` を付与。level=0 は太字 |
| plain_text | DefaultBlock | `<math>...</math>` → `$...$` に変換 |
| table | TableBlock | rowspan/colspan なし → Markdown 表。あり → 画像フォールバック |
| figure | FigureBlock | 画像を chapter ディレクトリにコピー、`![]()` 参照 |
| isolate_formula | FormulaBlock | `<math>` タグ除去、`$$\n...\n$$` で囲む |
| figure_caption | CaptionBlock | イタリック `*text*`。figure と同一ブロックにマージ |
| table_caption | CaptionBlock | イタリック `*text*`。table と同一ブロックにマージ |
| table_footnote | FootnoteBlock | イタリック `*text*`。table と同一ブロックにマージ |
| formula_caption | CaptionBlock | イタリック `*text*`。formula と同一ブロックにマージ |
| abandon | HiddenBlock | 出力なし（スキップ） |

## テスト用 PDF

| ファイル | ページ数 | markdown 上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | title 複数、plain_text、table、figure 混在。標準的な構成 |
| `layout_test_doc_02.pdf` | 3 | 密なレイアウト、表が多い |
| `layout_test_doc_03.pdf` | 3 | 数式多め、見出し階層が深い |
| `ADA290344.pdf` | 21 | 実文書。12 title、11 figure、4 table、12 数式。大規模・多種混在 |

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- Ollama 不使用 — 全テストが LLM なしで実行可能
- Block 単体テストでは各 Block クラスの create_markdown() を直接検証（モデル不要）
- Markdown の正確さは構文レベルで検証（Heading の `#` 数、数式の `$` 囲み等）

### セットアップ

conftest.py に `setup_markdown_project()` を追加。`test_spec/tmp_test/06_markdown/` から事前構築環境をコピーする。

## カテゴリ一覧

| # | カテゴリ | レイヤー | Ollama |
|:---|:---|:---|:---|
| 1 | 入力バリデーション | CLI | 不要 |
| 2 | 基本動作 | Step 直接 | 不要 |
| 3 | チャプター分割 | Step 直接 | 不要 |
| 4 | region 種別の変換 | Step 直接 | 不要 |
| 5 | ブロックマージ | Step 直接 | 不要 |
| 6 | blocks.json 検証 | Step 直接 | 不要 |
| 7 | manifest 更新 | CLI | 不要 |
| 8 | JSON 出力 | CLI | 不要 |
| 9 | 再実行・クリーンアップ | CLI + Step | 不要 |
| 10 | 複数 PDF テスト | Step 直接 | 不要 |
| 11 | Block 単体テスト | 単体 | 不要 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | integrate 未完了 | integrate=pending | exit != 0 | `test_1_1_integrate_not_completed` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | 正常完了 | status=completed | `test_2_1_markdown_completed` |
| 2-2 | markdown/src/ 作成 | ディレクトリ存在 | `test_2_2_markdown_src_created` |
| 2-3 | .md ファイル生成 | 1 件以上 | `test_2_3_md_files_generated` |
| 2-4 | .blocks.json 生成 | .md と同数 | `test_2_4_blocks_json_generated` |
| 2-5 | chapters_generated > 0 | | `test_2_5_chapters_positive` |
| 2-6 | total_characters > 0 | | `test_2_6_total_characters_positive` |

## 3. チャプター分割（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | heading_level=1 前のコンテンツが frontmatter | 00_frontmatter.md 存在 | `test_3_1_frontmatter_exists` |
| 3-2 | heading_level=1 でチャプター分割 | 01_chapter.md 以降が存在 | `test_3_2_chapters_split_by_h1` |
| 3-3 | frontmatter なしの文書 | heading_level=1 が先頭 → 00_frontmatter なし | `test_3_3_no_frontmatter` |
| 3-4 | チャプター数と heading_level=1 数が一致 | | `test_3_4_chapter_count_matches_h1` |

## 4. region 種別の変換（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 4-1 | title → `# ` 付き見出し | heading_level に応じた `#` 数 | `test_4_1_title_heading_marks` |
| 4-2 | title heading_level=0 → 太字 | `**text**` | `test_4_2_title_level0_bold` |
| 4-3 | plain_text のインライン数式 | `<math>` → `$...$` | `test_4_3_inline_math_converted` |
| 4-4 | figure → 画像参照 | `![]()` 形式 | `test_4_4_figure_image_ref` |
| 4-5 | figure → 画像ファイルコピー | chapter ディレクトリに fig_NNN.png | `test_4_5_figure_file_copied` |
| 4-6 | table（単純）→ Markdown 表 | `\|` 区切り | `test_4_6_table_markdown_style` |
| 4-7 | table（複雑）→ 画像フォールバック | rowspan/colspan → `![]()` | `test_4_7_table_image_fallback` |
| 4-8 | isolate_formula → `$$` ブロック | `$$\n...\n$$` | `test_4_8_formula_block` |
| 4-9 | abandon → 出力なし | HiddenBlock がスキップされる | `test_4_9_abandon_hidden` |

## 5. ブロックマージ（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 5-1 | figure + figure_caption が同一ブロック | 同じ block_id | `test_5_1_figure_caption_merge` |
| 5-2 | table + table_caption が同一ブロック | 同じ block_id | `test_5_2_table_caption_merge` |
| 5-3 | formula + formula_caption が同一ブロック | 同じ block_id | `test_5_3_formula_caption_merge` |
| 5-4 | caption テキストがイタリック | `*text*` 形式 | `test_5_4_caption_italic` |

## 6. blocks.json 検証（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | block_id が連番 | 1 から始まる整数 | `test_6_1_block_id_sequential` |
| 6-2 | type フィールドが有効値 | title, plain_text, table, figure, formula 等 | `test_6_2_valid_block_types` |
| 6-3 | lines が [start, end] 形式 | 2 要素リスト、start <= end | `test_6_3_lines_format` |
| 6-4 | lines が重複しない | 各ブロックの範囲が重ならない | `test_6_4_lines_no_overlap` |
| 6-5 | block_id コメントと JSON が対応 | .md 内の `<!-- block:N -->` と一致 | `test_6_5_block_comment_matches_json` |

## 7. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 7-1 | status completed | | `test_7_1_status_completed` |
| 7-2 | completed_at 設定 | ISO 8601 | `test_7_2_completed_at_set` |
| 7-3 | has_frontmatter | bool | `test_7_3_summary_has_frontmatter` |
| 7-4 | chapters_generated | 正の整数 | `test_7_4_summary_chapters_generated` |
| 7-5 | figures_embedded | 0 以上の整数 | `test_7_5_summary_figures_embedded` |
| 7-6 | tables_generated | 0 以上の整数 | `test_7_6_summary_tables_generated` |
| 7-7 | formulas_embedded | 0 以上の整数 | `test_7_7_summary_formulas_embedded` |

## 8. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 8-1 | step == "markdown" | | `test_8_1_step_field` |
| 8-2 | status == "success" | | `test_8_2_status_success` |
| 8-3 | summary に「markdown」 | テキスト含む | `test_8_3_summary_text` |
| 8-4 | metrics.chapters_generated | 整数 | `test_8_4_metrics_chapters` |
| 8-5 | metrics.total_characters | 整数 | `test_8_5_metrics_total_characters` |
| 8-6 | metrics.figures_embedded | 整数 | `test_8_6_metrics_figures` |
| 8-7 | metrics.tables_generated | 整数 | `test_8_7_metrics_tables` |
| 8-8 | metrics.formulas_embedded | 整数 | `test_8_8_metrics_formulas` |
| 8-9 | next_step == "glossary" | | `test_8_9_next_step` |
| 8-10 | next_action | "unseal run --step glossary" | `test_8_10_next_action` |
| 8-11 | warnings がリスト | | `test_8_11_warnings_is_list` |

## 9. 再実行・クリーンアップ（CLI + Step）

| # | テストケース | 確認 | レイヤー | 関数 |
|:--|:--|:--|:--|:--|
| 9-1 | markdown/src/ クリア後再生成 | 削除→再生成 | Step | `test_9_1_cleanup_and_regenerate` |
| 9-2 | completed_at 更新 | 前回と異なる | CLI | `test_9_2_completed_at_updated` |
| 9-3 | 後続 pending リセット | glossary 以降 | CLI | `test_9_3_downstream_reset` |

## 10. 複数 PDF テスト（Step 直接）

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 10-1 | doc_02 | 完了、tables_generated > 0 | `test_10_1_doc02_tables` |
| 10-2 | doc_03 | 完了、formulas_embedded > 0 | `test_10_2_doc03_formulas` |
| 10-3 | ADA290344 | 完了、chapters_generated >= 1、figures/tables/formulas 各 > 0 | `test_10_3_ada290344_large_doc` |
| 10-4 | 全 PDF で .md 生成 | markdown/src/ に .md 存在 | `test_10_4_all_docs_have_md` |

## 11. Block 単体テスト（モデル不要）

各 Block クラスの `create_markdown()` を直接呼び出して検証。プロジェクト構築不要。

| # | テストケース | Block | 入力 | 期待 | 関数 |
|:--|:--|:--|:--|:--|:--|
| 11-1 | title h1 | TitleBlock | heading_level=1, text="Title" | "# Title" | `test_11_1_title_h1` |
| 11-2 | title h2 | TitleBlock | heading_level=2, text="Sub" | "## Sub" | `test_11_2_title_h2` |
| 11-3 | title h0（太字） | TitleBlock | heading_level=0, text="Bold" | "**Bold**" | `test_11_3_title_h0_bold` |
| 11-4 | title テキスト空 | TitleBlock | text="" | 空、warning、generated=False | `test_11_4_title_empty` |
| 11-5 | title 負のレベル | TitleBlock | heading_level=-1 | 太字 + warning | `test_11_5_title_negative_level` |
| 11-6 | plain_text 数式変換 | DefaultBlock | `<math>x^2</math>` | `$x^2$` | `test_11_6_inline_math` |
| 11-7 | plain_text 空 | DefaultBlock | text="" | 空、generated=False | `test_11_7_plain_text_empty` |
| 11-8 | formula 変換 | FormulaBlock | `<math>E=mc^2</math>` | `$$\nE=mc^2\n$$` | `test_11_8_formula` |
| 11-9 | formula 空 | FormulaBlock | text="" | 空、generated=False | `test_11_9_formula_empty` |
| 11-10 | caption | CaptionBlock | text="Figure 1" | `*Figure 1*` | `test_11_10_caption_italic` |
| 11-11 | hidden | HiddenBlock | abandon | 空、generated=False | `test_11_11_hidden_skipped` |
| 11-12 | table Markdown 変換 | TableBlock | 単純構造 | `\|` 区切りテーブル | `test_11_12_table_md_style` |
| 11-13 | table 内数式変換 | TableBlock | セルに `<math>` | `$...$` に変換 | `test_11_13_table_cell_math` |
| 11-14 | table ヘッダー太字 | TableBlock | is_header=True | `**text**` | `test_11_14_table_header_bold` |
