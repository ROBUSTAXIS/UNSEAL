# unseal run --step layout テストケース一覧

自動テスト: `src/tests/test_02_layout.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_02_layout.py -v
```

前提:

1. `unseal init` で初期化済み、かつ imaging ステップが完了した状態のプロジェクトが存在すること。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\02_layout\generate_all.bat
   ```

## テスト用 PDF

| ファイル | ページ数 | 特徴 | 主なテスト用途 |
|:---|:---:|:---|:---|
| `layout_test_doc_01.pdf` | 3 | title, plain_text, table, figure, 数式がバランスよく配置 | 基本動作・標準的な検出 |
| `layout_test_doc_02.pdf` | 3 | P1-P2が密（表2個+図+数式）、P3が疎（箇条書き数行） | anomaly 検知・密疎の差分 |
| `layout_test_doc_03.pdf` | 3 | 数式多め、表2個、図2個、脚注 | エッジケース |
| `ADA290344.pdf` | 21 | 実文書。171 regions、多種 region_type 混在 | 大規模文書での動作確認 |

## テスト方針

imaging テストと同様に、CLI レベルと Step 直接の 2 レイヤーで構成する。

| レイヤー | 方法 | 得意な検証 |
|:---|:---|:---|
| CLI レベル | `runner.invoke(app, ["run", ...])` | exit code、stdout JSON 構造、manifest 最終状態、後続ステップの pending リセット |
| Step 直接 | `LayoutStep` を直接インスタンス化して `run()` | 検出結果（region 数・ラベル種別）、crops 生成、統計値、table structure |

### 注意事項

- layout ステップは GPU 上でモデル推論を実行するため、テスト実行に時間がかかる
- YOLO の検出結果はピクセル単位で決定的ではないため、厳密な件数一致ではなく**範囲検証**を使う
- テスト間で GPU メモリリークが起きないよう、各テストの独立性を確保する

### カテゴリごとのレイヤー割り当て

| カテゴリ | レイヤー | 理由 |
|:---|:---|:---|
| 1. 入力バリデーション | CLI | StepController が manifest/settings の不在を検出する |
| 2. 基本動作（YOLO 検出） | Step 直接 | 検出結果の内容検証は Step レベルで行う |
| 3. crops 生成 | Step 直接 | ファイル生成の検証は Step の責務 |
| 4. table structure | Step 直接 | Surya TableRec の動作検証 |
| 5. 統計値・anomaly | Step 直接 | DocumentStatistics のロジック検証 |
| 6. manifest 更新 | CLI | StepController が manifest を書き出す |
| 7. JSON 出力 | CLI | stdout JSON は CLI 経由でのみ取得可能 |
| 8. 再実行・クリーンアップ | CLI + Step 直接 | クリーンアップは Step、pending リセットは StepController |

## テスト環境のセットアップ

conftest.py に `setup_layout_project()` を追加する。

1. テスト用 PDF（`test_spec/layout_test_doc_XX.pdf`）をプロジェクトにコピー
2. ImagingStep を実行して `image_source/*.png` を生成
3. manifest の imaging を completed に設定
4. layout 用の settings を含む settings.json を配置

これにより、layout テストは imaging ステップの出力が揃った状態で開始できる。

## 1. 入力バリデーション（CLI レベル）

| # | テストケース | 条件 | 期待結果 | テスト関数 |
|:--|:--|:--|:--|:--|
| 1-1 | imaging 未完了 | manifest で imaging が pending | exit code != 0、layout は実行されない | `test_1_1_imaging_not_completed` |
| 1-2 | image_source/ が空 | imaging は completed だが画像ファイルがない | exit code 1、エラー JSON | `test_1_2_empty_image_source` |
| 1-3 | settings に layout セクションがない | settings.json に steps.layout がない | exit code 1、エラー JSON | `test_1_3_no_layout_settings` |

## 2. 基本動作 — YOLO 検出（Step 直接）

テスト用 PDF: `layout_test_doc_01.pdf`（3ページ、標準的な技術文書）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 2-1 | region が 1 件以上検出される | total_regions > 0 | `test_2_1_regions_detected` |
| 2-2 | 全ページが処理される | statistics_information のキー数 == ページ数 | `test_2_2_all_pages_processed` |
| 2-3 | plain_text が検出される | counts_by_type["plain_text"] > 0 | `test_2_3_plain_text_detected` |
| 2-4 | table が検出される | counts_by_type["table"] > 0 | `test_2_4_table_detected` |
| 2-5 | title が検出される | counts_by_type["title"] > 0 | `test_2_5_title_detected` |
| 2-6 | figure が検出される | counts_by_type["figure"] > 0 | `test_2_6_figure_detected` |
| 2-7 | 各 region に必須フィールドがある | region_type, confidence, bbox, image がすべて存在 | `test_2_7_region_fields` |
| 2-8 | confidence が 0〜1 の範囲 | 全 region で 0 < confidence <= 1 | `test_2_8_confidence_range` |
| 2-9 | bbox 座標が画像サイズ内 | x1 >= 0, y2 <= img_height 等 | `test_2_9_bbox_within_image` |

## 3. crops 生成（Step 直接）

テスト用 PDF: `layout_test_doc_01.pdf`

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 3-1 | crops/ ディレクトリが作成される | project_dir / "crops" が存在 | `test_3_1_crops_dir_created` |
| 3-2 | 各 region に対応する crop 画像が存在 | region["image"] のパスにファイルが存在 | `test_3_2_crop_files_exist` |
| 3-3 | crop 画像が有効な PNG | PIL で開いて format == "PNG"、width > 0、height > 0 | `test_3_3_crop_valid_png` |
| 3-4 | crop 画像のサイズが bbox + margin に対応 | crop の幅 ≒ (x2-x1) + 2*margin（端部を除く） | `test_3_4_crop_size_matches_bbox` |

## 4. table structure（Step 直接）

テスト用 PDF: `layout_test_doc_01.pdf`（表が含まれる）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 4-1 | table region に table_structure が付与される | table の region に "table_structure" キーが存在 | `test_4_1_table_structure_exists` |
| 4-2 | table_structure に rows/columns/cells がある | 3 つのキーがすべて存在 | `test_4_2_table_structure_fields` |
| 4-3 | cells にセル画像が生成される | cell["image"] のパスにファイルが存在 | `test_4_3_cell_images_exist` |
| 4-4 | 非 table の region に table_structure がない | plain_text 等の region に table_structure がないこと | `test_4_4_non_table_no_structure` |

## 5. 統計値・anomaly 検知（Step 直接）

テスト用 PDF: `layout_test_doc_02.pdf`（密疎の差が大きいページ構成）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 5-1 | coverage_ratio が 0〜1 の範囲 | 全ページで 0 <= coverage_ratio <= 1 | `test_5_1_coverage_ratio_range` |
| 5-2 | overlap_ratio が 0〜1 の範囲 | 全ページで 0 <= overlap_ratio <= 1 | `test_5_2_overlap_ratio_range` |
| 5-3 | regions_per_page が正しい | total_regions / ページ数 | `test_5_3_regions_per_page` |
| 5-4 | 疎なページで coverage_ratio が低い | P3（疎）の coverage < 全体平均 | `test_5_4_sparse_page_low_coverage` |
| 5-5 | anomaly_pages が 0 以上 | step_result_manifest の anomaly_pages >= 0（整数） | `test_5_5_anomaly_pages_non_negative` |
| 5-6 | warnings がリスト | step_result_manifest の warnings が list 型 | `test_5_6_warnings_is_list` |

## 6. manifest 更新（CLI レベル）

テスト用 PDF: `layout_test_doc_01.pdf`

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 6-1 | 成功時に status が completed | steps.layout.status == "completed" | `test_6_1_status_completed` |
| 6-2 | 成功時に completed_at が設定される | ISO 8601 形式のタイムスタンプ | `test_6_2_completed_at_set` |
| 6-3 | summary に total_regions がある | 整数値 | `test_6_3_summary_total_regions` |
| 6-4 | summary に by_type がある | dict 型、キーが文字列 | `test_6_4_summary_by_type` |
| 6-5 | summary に warnings がある | list 型 | `test_6_5_summary_warnings` |

## 7. JSON 出力（CLI レベル、stdout）

テスト用 PDF: `layout_test_doc_01.pdf`

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 7-1 | step フィールドが "layout" | step == "layout" | `test_7_1_step_field` |
| 7-2 | status が "success" | status == "success" | `test_7_2_status_success` |
| 7-3 | total_regions が正の整数 | total_regions > 0 | `test_7_3_total_regions` |
| 7-4 | avg_confidence が 0〜1 | 0 < avg_confidence <= 1 | `test_7_4_avg_confidence` |
| 7-5 | next_step が "ocr" | next_step == "ocr" | `test_7_5_next_step` |
| 7-6 | next_action が正しい | "unseal run --step ocr" | `test_7_6_next_action` |
| 7-7 | summary テキストが存在 | "レイアウト解析が完了" を含む | `test_7_7_summary_text` |

## 8. 再実行・クリーンアップ

| # | テストケース | 確認ポイント | レイヤー | テスト関数 |
|:--|:--|:--|:--|:--|
| 8-1 | 再実行で layout_analysis/ がクリアされる | 既存ファイルが削除されてから再生成 | Step 直接 | `test_8_1_cleanup_layout_analysis` |
| 8-2 | 再実行で crops/ がクリアされる | 既存ファイルが削除されてから再生成 | Step 直接 | `test_8_2_cleanup_crops` |
| 8-3 | 再実行で completed_at が更新される | 前回と異なるタイムスタンプ | CLI | `test_8_3_completed_at_updated` |
| 8-4 | 再実行で後続ステップが pending にリセット | ocr 以降が全て pending に戻る | CLI | `test_8_4_downstream_reset` |

## 9. layout_analysis JSON 出力（Step 直接）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 9-1 | 各ページの JSON が layout_analysis/ に保存される | ページ数分の JSON ファイルが存在 | `test_9_1_json_files_created` |
| 9-2 | JSON に page_number フィールドがある | 整数値 | `test_9_2_json_page_number` |
| 9-3 | JSON に regions フィールドがある | list 型 | `test_9_3_json_regions` |

## 10. 複数 PDF でのテスト（Step 直接）

| # | テストケース | テスト用 PDF | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|:--|
| 10-1 | 数式が多い文書の処理 | doc_03 | 正常完了、region > 0 | `test_10_1_formula_heavy_doc` |
| 10-2 | 密なページの検出 | doc_02 | P1-P2 の region 数 > P3 の region 数 | `test_10_2_dense_vs_sparse` |

## 11. `_get_page_number` 単体テスト（モデル不要）

| # | テストケース | 入力 | 期待値 | テスト関数 |
|:--|:--|:--|:--|:--|
| 11-1 | 標準ファイル名 | `page_1.png` | 1 | `test_11_1_standard_name` |
| 11-2 | ゼロ埋め | `page_001.png` | 1 | `test_11_2_zero_padded` |
| 11-3 | 大きい番号 | `page_105.png` | 105 | `test_11_3_large_number` |
| 11-4 | 数字なし | `nodigits.png` | None | `test_11_4_no_digits` |
| 11-5 | プレフィックスに数字 | `doc2_page_3.png` | 2（最初の数字群） | `test_11_5_digits_in_prefix` |
| 11-6 | 数字のみ | `42.png` | 42 | `test_11_6_only_digits` |
| 11-7 | 複数の数字群 | `scan_page10_v2.png` | 10（最初の数字群） | `test_11_7_mixed_text_digits` |

## 12. ピクセル統計（compute_pixels / coverage / overlap）単体テスト（モデル不要）

| # | テストケース | 条件 | 期待結果 | テスト関数 |
|:--|:--|:--|:--|:--|
| 12-1 | 1 region の coverage | 50x50 on 100x100 | coverage = 0.25 | `test_12_1_single_region_coverage` |
| 12-2 | 全面 coverage | 100x100 on 100x100 | coverage = 1.0 | `test_12_2_full_page_coverage` |
| 12-3 | region なし | 0 region | coverage = 0.0 | `test_12_3_no_region_coverage` |
| 12-4 | 重なりなし | 2 region 離れて配置 | overlap = 0.0 | `test_12_4_no_overlap` |
| 12-5 | 部分重複 | 2 region が 625px 重複 | overlap = 625/4375 | `test_12_5_partial_overlap` |
| 12-6 | 完全重複 | 同一領域 2 region | overlap_ratio = 1.0 | `test_12_6_complete_overlap` |
| 12-7 | confidence リスト | 3 region | 設定順で返る | `test_12_7_confidence_list` |
| 12-8 | low confidence カウント | 閾値別に集計 | 閾値に応じた件数 | `test_12_8_count_low_confidence` |

## 13. `create_information` / warnings 生成ロジック単体テスト（モデル不要）

| # | テストケース | 条件 | 期待結果 | テスト関数 |
|:--|:--|:--|:--|:--|
| 13-1 | 均一ページで anomaly なし | 3 ページ同一構成 | warnings=[], anomaly_pages=0 | `test_13_1_no_anomaly_uniform_pages` |
| 13-2 | 疎ページで coverage warning | 1 ページだけ極端に疎 | coverage_ratio warning が出る | `test_13_2_sparse_page_triggers_coverage_warning` |
| 13-3 | 低 confidence で warning | 1 region が conf=0.10 | low_confidence warning が出る | `test_13_3_low_confidence_triggers_warning` |
| 13-4 | report フィールド検証 | 任意 | step, total_regions, next_step 等が存在 | `test_13_4_report_fields` |
| 13-5 | manifest summary フィールド検証 | 任意 | 全 10 フィールドが存在 | `test_13_5_manifest_summary_fields` |
| 13-6 | sigma で感度制御 | sigma=1 vs sigma=10 | 大きい sigma → warning 少ない | `test_13_6_high_sigma_suppresses_warnings` |
