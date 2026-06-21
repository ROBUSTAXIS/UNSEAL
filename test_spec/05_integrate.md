# unseal run --step integrate テストケース一覧

自動テスト: `src/tests/test_05_integrate.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_05_integrate.py -v
```

前提:

1. imaging、layout、ocr、figure ステップが完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\05_integrate\generate_all.bat
   ```

## ステップの概要

integrate ステップは以下を行う:

1. layout_analysis/ と ocr_results/ を読み込み、region ごとに OCR テキストを結合
2. bbox によるソート → plain_text 同士の重複マージ → 再ソート
3. title region から見出しリストを構成 → Ollama (Gemma 3) で heading_level 判定
4. heading_level を各 title region に適用
5. integrated/ にページごとの JSON を出力

**Ollama（Gemma 3）を使用する。** heading_level 判定で LLM 呼び出しあり。Ollama はバックグラウンドサービスとして常駐している前提。

### 出力ディレクトリ

- `integrated/` — ページごとの JSON（page_001.json 等）

### 設定パラメータ（settings.json）

- `steps.integrate.model` — Ollama モデル名
- `steps.integrate.temperature` — 生成温度
- `steps.integrate.system` — システムプロンプトファイル
- `steps.integrate.prompt` — プロンプトファイル

## テスト用 PDF

| ファイル | ページ数 | integrate 上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | title 複数、plain_text、table、figure 混在。標準的な構成 |
| `layout_test_doc_02.pdf` | 3 | P1-P2 密（重複マージ発生しやすい）、P3 疎 |
| `layout_test_doc_03.pdf` | 3 | 数式多め、見出し階層が深い |
| `ADA290344.pdf` | 21 | 実文書。171 regions、12 title、11 figure、4 table、12 数式。大規模・多種混在 |

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- Ollama（Gemma 3）が必要 — heading_level 判定で LLM 呼び出しあり
- 重複マージロジックは単体テスト可能（モデル不要）
- heading_level の正確さは厳密一致ではなくレベル数・構造の妥当性で検証

### セットアップ

conftest.py に `setup_integrate_project()` を追加。`test_spec/tmp_test/05_integrate/` から事前構築環境をコピーする。

## カテゴリ一覧

| # | カテゴリ | レイヤー | Ollama |
|:---|:---|:---|:---|
| 1 | 入力バリデーション | CLI | 不要 |
| 2 | 基本動作 | Step 直接 | 必要 |
| 3 | 重複マージ | Step 直接 | 必要 |
| 4 | heading_level 判定 | Step 直接 | 必要 |
| 5 | region 種別の処理 | Step 直接 | 必要 |
| 6 | manifest 更新 | CLI | 必要 |
| 7 | JSON 出力 | CLI | 必要 |
| 8 | 再実行・クリーンアップ | CLI + Step | 必要 |
| 9 | 中間ファイル検証 | Step 直接 | 必要 |
| 10 | 複数 PDF テスト | Step 直接 | 必要 |
| 11 | 重複マージ単体テスト | 単体 | 不要 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | figure 未完了 | figure=pending | exit != 0 | `test_1_1_figure_not_completed` |
| 1-2 | layout_analysis/ 不在 | ディレクトリなし | exit 1 | `test_1_2_no_layout_analysis` |
| 1-3 | ocr_results/ 不在 | ディレクトリなし | exit 1 | `test_1_3_no_ocr_results` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | 正常完了 | status=completed | `test_2_1_integrate_completed` |
| 2-2 | integrated/ 作成 | dir 存在 | `test_2_2_integrated_dir_created` |
| 2-3 | 全ページ JSON 生成 | ページ数分 | `test_2_3_all_pages_json_created` |
| 2-4 | total_regions_before > 0 | | `test_2_4_regions_before_positive` |
| 2-5 | total_regions_after > 0 | | `test_2_5_regions_after_positive` |
| 2-6 | regions_after <= regions_before | マージで減る | `test_2_6_regions_after_le_before` |

## 3. 重複マージ（Step 直接、doc_02）

doc_02 は密なレイアウトで重複マージが発生しやすい。

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | merged_count >= 0 | 整数 | `test_3_1_merged_count_non_negative` |
| 3-2 | マージ発生 | doc_02 で merged_count > 0 | `test_3_2_merge_occurred` |
| 3-3 | マージ後のテキスト非空 | merged region に text あり | `test_3_3_merged_text_not_empty` |
| 3-4 | merged_images 記録 | merged region に merged_images リスト | `test_3_4_merged_images_recorded` |
| 3-5 | マージ後 bbox 拡張 | region の bbox が元より大きい or 同一 | `test_3_5_merged_bbox_expanded` |

## 4. heading_level 判定（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 4-1 | title に heading_level 付与 | 1 以上の整数 | `test_4_1_title_has_heading_level` |
| 4-2 | heading_structure 存在 | manifest summary 内 | `test_4_2_heading_structure_exists` |
| 4-3 | level 1 が存在 | 少なくとも 1 件 | `test_4_3_level_1_exists` |
| 4-4 | level 1 に titles 付き | titles リストが非空 | `test_4_4_level_1_has_titles` |
| 4-5 | level 飛ばし警告 | h1→h3 等で warnings に記録 | `test_4_5_level_skip_warning` |
| 4-6 | figure/table に heading_level なし | | `test_4_6_non_title_no_heading` |

## 5. region 種別の処理（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 5-1 | plain_text に text あり | 空でない | `test_5_1_plain_text_has_text` |
| 5-2 | title に text あり | 空でない | `test_5_2_title_has_text` |
| 5-3 | figure は text なし | text キーなし or 空 | `test_5_3_figure_no_text` |
| 5-4 | table の cells に text | 少なくとも一部のセル | `test_5_4_table_cells_have_text` |
| 5-5 | 全 region に region_type | | `test_5_5_all_have_region_type` |
| 5-6 | 全 region に bbox | | `test_5_6_all_have_bbox` |

## 6. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | status completed | | `test_6_1_status_completed` |
| 6-2 | completed_at 設定 | ISO 8601 | `test_6_2_completed_at_set` |
| 6-3 | total_regions_before | 整数 | `test_6_3_summary_regions_before` |
| 6-4 | total_regions_after | 整数 | `test_6_4_summary_regions_after` |
| 6-5 | merged_count | 整数 | `test_6_5_summary_merged_count` |
| 6-6 | heading_structure | リスト | `test_6_6_summary_heading_structure` |
| 6-7 | warnings | リスト | `test_6_7_summary_warnings` |

## 7. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 7-1 | step == "integrate" | | `test_7_1_step_field` |
| 7-2 | status == "success" | | `test_7_2_status_success` |
| 7-3 | summary テキスト | "統合完了" を含む | `test_7_3_summary_text` |
| 7-4 | metrics 存在 | dict | `test_7_4_metrics_exists` |
| 7-5 | metrics.merged_count | 整数 | `test_7_5_metrics_merged_count` |
| 7-6 | metrics.chapters_detected | 整数 | `test_7_6_metrics_chapters` |
| 7-7 | metrics.heading_levels | dict (h1, h2 等) | `test_7_7_metrics_heading_levels` |
| 7-8 | next_step == "markdown" | | `test_7_8_next_step` |
| 7-9 | next_action | "unseal run --step markdown" | `test_7_9_next_action` |
| 7-10 | warnings | リスト | `test_7_10_warnings` |

## 8. 再実行・クリーンアップ（CLI + Step）

| # | テストケース | 確認 | レイヤー | 関数 |
|:--|:--|:--|:--|:--|
| 8-1 | integrated/ クリア | 削除→再生成 | Step | `test_8_1_cleanup_integrated` |
| 8-2 | completed_at 更新 | 前回と異なる | CLI | `test_8_2_completed_at_updated` |
| 8-3 | 後続 pending リセット | markdown 以降 | CLI | `test_8_3_downstream_reset` |

## 9. 中間ファイル検証（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 9-1 | JSON に page_number | 整数 | `test_9_1_json_page_number` |
| 9-2 | JSON に regions | リスト | `test_9_2_json_regions` |
| 9-3 | regions 非空 | 各ページ 1 件以上 | `test_9_3_regions_not_empty` |
| 9-4 | region_type 有効値 | plain_text/title/figure/table/... | `test_9_4_valid_region_types` |
| 9-5 | bbox 構造正しい | upper_left, lower_right に x, y | `test_9_5_bbox_structure` |
| 9-6 | ソート順正しい | y 昇順→ x 昇順 | `test_9_6_sorted_order` |

## 10. 複数 PDF テスト（Step 直接）

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 10-1 | doc_02 | 完了、merged_count > 0 | `test_10_1_doc02_merge_heavy` |
| 10-2 | doc_03 | 完了、heading_structure に複数レベル | `test_10_2_doc03_deep_headings` |
| 10-3 | ADA290344 | 完了、21ページ全出力、heading_structure 存在 | `test_10_3_ada290344_large_doc` |
| 10-4 | 全 PDF で regions_after > 0 | | `test_10_4_all_docs_have_regions` |

## 11. 重複マージ単体テスト（モデル不要）

`DefaultRegion.merge()` と `DefaultRegion.merge_text()` の検証。Ollama 不要。

| # | テストケース | 入力 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 11-1 | 90%以上類似 → 長い方を採用 | "Hello World", "Hello Worlds" | "Hello Worlds" | `test_11_1_similar_text_keeps_longer` |
| 11-2 | 末尾-先頭重複結合 | "ABC DEF", "DEF GHI" | "ABC DEF GHI" | `test_11_2_overlap_join` |
| 11-3 | 重なりなし → 改行結合 | "AAA", "BBB" | "AAA\nBBB" | `test_11_3_no_overlap_newline` |
| 11-4 | bbox 拡張 | 2つの region | 外接矩形 | `test_11_4_bbox_union` |
| 11-5 | merged_images 追加 | 2 region merge | image パスがリストに | `test_11_5_merged_images_list` |
| 11-6 | overlap 判定 true | 重なる bbox | True | `test_11_6_overlap_true` |
| 11-7 | overlap 判定 false | 離れた bbox | False | `test_11_7_overlap_false` |
