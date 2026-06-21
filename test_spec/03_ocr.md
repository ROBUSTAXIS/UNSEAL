# unseal run --step ocr テストケース一覧

自動テスト: `src/tests/test_03_ocr.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_03_ocr.py -v
```

前提:

1. imaging および layout ステップが完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\03_ocr\generate_all.bat
   ```

## テスト用 PDF

| ファイル | ページ数 | OCR 上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | 英文本文・数式・表（セル OCR）・箇条書き |
| `layout_test_doc_02.pdf` | 3 | 表 2 個（セル多め）・数式 3 個・P3 が疎 |
| `layout_test_doc_03.pdf` | 3 | 数式多め・脚注・定理ブロック |
| `ADA290344.pdf` | 21 | 実文書。171 regions、大量テキスト、多様な region 種別 |

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- テキスト精度は**キーワード包含チェック**（完全一致は困難）
- GPU モデル実行あり（時間がかかる）

### セットアップ

conftest.py に `setup_ocr_project()` を追加。ImagingStep と LayoutStep を実行し layout_analysis/ + crops/ が揃った状態を構築。

## カテゴリ一覧

| # | カテゴリ | レイヤー |
|:---|:---|:---|
| 1 | 入力バリデーション | CLI |
| 2 | 基本動作 | Step 直接 |
| 3 | region 種別の処理 | Step 直接 |
| 4 | テキスト品質（元 md との比較） | Step 直接 |
| 5 | 統計値・anomaly | Step 直接 |
| 6 | manifest 更新 | CLI |
| 7 | JSON 出力 | CLI |
| 8 | 再実行・クリーンアップ | CLI + Step |
| 9 | 中間ファイル検証 | Step 直接 |
| 10 | テキスト結合ロジック | 単体（モデル不要） |
| 11 | 複数 PDF テスト | Step 直接 |
| 12 | 中間ファイル件数（厳密一致） | Step 直接 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | layout 未完了 | layout=pending | exit != 0 | `test_1_1_layout_not_completed` |
| 1-2 | layout_analysis/ 空 | JSON なし | exit 1 or 0 件 | `test_1_2_empty_layout_analysis` |
| 1-3 | ocr 設定なし | steps.ocr なし | exit 1 | `test_1_3_no_ocr_settings` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | OCR 正常完了 | status=completed | `test_2_1_ocr_completed` |
| 2-2 | ocr_results/ 作成 | dir 存在 | `test_2_2_ocr_results_dir_created` |
| 2-3 | 全ページ JSON 生成 | ページ数分 | `test_2_3_all_pages_json_created` |
| 2-4 | total_ocr_regions > 0 | | `test_2_4_ocr_regions_positive` |
| 2-5 | total_characters > 0 | | `test_2_5_characters_positive` |

## 3. region 種別の処理（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | plain_text に text | 空でない | `test_3_1_plain_text_has_text` |
| 3-2 | title に text | 空でない | `test_3_2_title_has_text` |
| 3-3 | figure は text なし | text キーなし | `test_3_3_figure_skipped` |
| 3-4 | table → セル展開 | cells 数分 | `test_3_4_table_cells_expanded` |
| 3-5 | table セルに text | 含まれる | `test_3_5_table_cell_has_text` |
| 3-6 | 全結果に image | 存在 | `test_3_6_all_results_have_image` |
| 3-7 | OCR 結果に confidence | text 有 | `test_3_7_ocr_results_have_confidence` |

## 4. テキスト品質 — 元 markdown との比較（Step 直接）

全 3 文書に対してキーワード包含チェックを実施する。
全ページの OCR テキストを結合し、キーワードが含まれるかを検証する。

### doc_01（タービンブレード冷却）

| # | テストケース | キーワード | 関数 |
|:--|:--|:--|:--|
| 4-1 | タイトル | "Heat Transfer" or "Turbine Blade" | `test_4_1_doc01_title` |
| 4-2 | 本文段落 | "thermal efficiency" | `test_4_2_doc01_paragraph` |
| 4-3 | 箇条書き | "Reynolds number" | `test_4_3_doc01_bullet` |
| 4-4 | 表ヘッダー | "Configuration" | `test_4_4_doc01_table_header` |
| 4-5 | 表データ | "85.3" or "V-Ribs" | `test_4_5_doc01_table_data` |
| 4-6 | 数式周辺 | "Nusselt number" or "Dittus-Boelter" | `test_4_6_doc01_formula_context` |
| 4-7 | 結論 | "V-shaped ribs" or "thermal performance" | `test_4_7_doc01_conclusion` |
| 4-8 | 参考文献 | "Han" or "Taylor" | `test_4_8_doc01_reference` |

### doc_02（複合材圧力容器 FEA）

| # | テストケース | キーワード | 関数 |
|:--|:--|:--|:--|
| 4-9 | タイトル | "Finite Element" or "Pressure Vessel" | `test_4_9_doc02_title` |
| 4-10 | アブストラクト | "hydrogen storage" or "700 bar" | `test_4_10_doc02_abstract` |
| 4-11 | 表データ（寸法） | "350" and "mm" | `test_4_11_doc02_dimension` |
| 4-12 | 表データ（材料） | "HDPE" or "T700S" | `test_4_12_doc02_material` |
| 4-13 | 番号リスト | "Autofrettage" or "Operating cycle" | `test_4_13_doc02_load_cases` |
| 4-14 | 結果の数値 | "1,842" or "1842" | `test_4_14_doc02_burst_pressure` |
| 4-15 | 疎ページのテキスト | "Appendix" | `test_4_15_doc02_sparse_page` |

### doc_03（ロボット制御理論）

| # | テストケース | キーワード | 関数 |
|:--|:--|:--|:--|
| 4-16 | タイトル | "Robotic Manipulators" or "Control Theory" | `test_4_16_doc03_title` |
| 4-17 | 本文 | "inertia matrix" or "Coriolis" | `test_4_17_doc03_dynamics` |
| 4-18 | 定理ブロック | "Lyapunov" or "asymptotically stable" | `test_4_18_doc03_theorem` |
| 4-19 | 表データ（DH パラメータ） | "Revolute" | `test_4_19_doc03_dh_table` |
| 4-20 | 表データ（数値） | "400" or "300" | `test_4_20_doc03_dh_values` |
| 4-21 | 軌道計画 | "Minimum-Jerk" or "fifth-order" | `test_4_21_doc03_trajectory` |
| 4-22 | 脚注 | "KUKA" or "KR 6" | `test_4_22_doc03_footnote` |
| 4-23 | 脚注（計算環境） | "PREEMPT_RT" or "i7-12700H" | `test_4_23_doc03_compute_env` |

## 5. 統計値・anomaly（Step 直接、doc_02）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 5-1 | avg_confidence 0〜1 | | `test_5_1_confidence_range` |
| 5-2 | confidence_stdev >= 0 | | `test_5_2_confidence_stdev_non_negative` |
| 5-3 | pages_processed 正しい | ページ数 | `test_5_3_pages_processed` |
| 5-4 | skipped == figure 数 | | `test_5_4_skipped_matches_figures` |
| 5-5 | anomaly_pages >= 0 | | `test_5_5_anomaly_pages_non_negative` |
| 5-6 | warnings がリスト | | `test_5_6_warnings_is_list` |
| 5-7 | empty_text_count >= 0 | | `test_5_7_empty_text_non_negative` |

## 6. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | status completed | | `test_6_1_status_completed` |
| 6-2 | completed_at 設定 | ISO 8601 | `test_6_2_completed_at_set` |
| 6-3 | total_ocr_regions | 整数 | `test_6_3_summary_total_ocr_regions` |
| 6-4 | avg_confidence | 0〜1 | `test_6_4_summary_avg_confidence` |
| 6-5 | warnings | list | `test_6_5_summary_warnings` |

## 7. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 7-1 | step == "ocr" | | `test_7_1_step_field` |
| 7-2 | status == "success" | | `test_7_2_status_success` |
| 7-3 | total_ocr_regions > 0 | | `test_7_3_total_ocr_regions` |
| 7-4 | next_step == "figure" | | `test_7_4_next_step` |
| 7-5 | next_action | "unseal run --step figure" | `test_7_5_next_action` |
| 7-6 | summary | "OCR 完了" | `test_7_6_summary_text` |

## 8. 再実行・クリーンアップ

| # | テストケース | 確認 | レイヤー | 関数 |
|:--|:--|:--|:--|:--|
| 8-1 | ocr_results/ クリア | 削除→再生成 | Step | `test_8_1_cleanup_ocr_results` |
| 8-2 | completed_at 更新 | 前回と異なる | CLI | `test_8_2_completed_at_updated` |
| 8-3 | 後続 pending リセット | figure 以降 | CLI | `test_8_3_downstream_reset` |

## 9. 中間ファイル検証（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 9-1 | page_number あり | 整数 | `test_9_1_json_page_number` |
| 9-2 | results あり | list | `test_9_2_json_results` |
| 9-3 | text 大部分空でない | 80% 以上 | `test_9_3_most_results_have_text` |
| 9-4 | confidence 0〜1 | 全結果 | `test_9_4_confidence_range_in_json` |
| 9-5 | image パス実在 | 存在 | `test_9_5_image_paths_exist` |
| 9-6 | manifest と JSON 整合 | total 一致 | `test_9_6_manifest_matches_json` |

## 10. テキスト結合ロジック単体テスト（モデル不要）

`OCRRegion._join_text()` の検証。

| # | 入力 | 期待出力 | 関数 |
|:--|:--|:--|:--|
| 10-1 | `["Hello", "World"]` | `"Hello\nWorld"` | `test_10_1_normal_join` |
| 10-2 | `["tur-", "bine"]` | `"turbine"` | `test_10_2_hyphen_join` |
| 10-3 | `["Section-", "Title"]` | `"Section-\nTitle"` | `test_10_3_hyphen_uppercase_no_join` |
| 10-4 | `[]` | `""` | `test_10_4_empty_list` |
| 10-5 | `["Single"]` | `"Single"` | `test_10_5_single_line` |
| 10-6 | `["ther-", "mo-", "dynamics"]` | `"thermodynamics"` | `test_10_6_consecutive_hyphen` |
| 10-7 | `["test-", ""]` | `"test-\n"` | `test_10_7_hyphen_empty_next` |

## 11. 複数 PDF テスト（Step 直接）

テキスト品質はカテゴリ 4 に集約済み。ここでは正常完了と基本的な統計値のみ検証。

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 11-1 | doc_02 | 完了、セル OCR あり | `test_11_1_table_heavy_doc` |
| 11-2 | doc_03 | 完了、characters > 0 | `test_11_2_formula_heavy_doc` |

## 12. 中間ファイル件数 — 厳密一致テスト

layout 検出に依存。table → cells 展開、figure → skipped 1 件。実装時に期待値を決定。

| # | PDF | 関数 |
|:--|:--|:--|
| 12-1 | doc_01 P1 | `test_12_1_doc01_page1_count` |
| 12-2 | doc_01 P2 | `test_12_2_doc01_page2_count` |
| 12-3 | doc_01 P3 | `test_12_3_doc01_page3_count` |
| 12-4 | doc_01 全体 | `test_12_4_doc01_total_count` |
| 12-5 | doc_02 全体 | `test_12_5_doc02_total_count` |
| 12-6 | doc_03 全体 | `test_12_6_doc03_total_count` |
