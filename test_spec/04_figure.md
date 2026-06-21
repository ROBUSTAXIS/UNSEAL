# unseal run --step figure テストケース一覧

自動テスト: `src/tests/test_04_figure.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_04_figure.py -v
```

前提:

1. imaging、layout、ocr ステップが完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\04_figure\generate_all.bat
   ```

## ステップの概要

Phase 1 では figure ステップは**パススルー**。画像処理は行わず、layout ステップで検出された figure/table の件数と crops/ ディレクトリの合計サイズを集計するのみ。

- クリーンアップ対象ディレクトリ: なし
- 設定パラメータ: なし（settings.json に figure セクション不要）
- 出力: manifest summary + stdout JSON report

## テスト用 PDF

layout/ocr テストと同じ 3 ファイル。

| ファイル | ページ数 | figure ステップ上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | figure 1 件・table 1 件 |
| `layout_test_doc_02.pdf` | 3 | figure 1 件・table 2 件 |
| `layout_test_doc_03.pdf` | 3 | figure 2 件・table 2 件 |

※ 件数は layout 検出結果に依存。実装時に期待値を確定する。

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- ステップ自体が軽量なため、GPU 不要・高速に実行可能
- crops/ の存在と集計値の整合性を中心に検証

### セットアップ

conftest.py に `setup_figure_project()` を追加。`test_spec/tmp_test/04_figure/` から事前構築環境をコピーする。

## カテゴリ一覧

| # | カテゴリ | レイヤー |
|:---|:---|:---|
| 1 | 入力バリデーション | CLI |
| 2 | 基本動作 | Step 直接 |
| 3 | manifest 更新 | CLI |
| 4 | JSON 出力 | CLI |
| 5 | 再実行・冪等性 | CLI + Step |
| 6 | 複数 PDF テスト | Step 直接 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | ocr 未完了 | ocr=pending | exit != 0 | `test_1_1_ocr_not_completed` |
| 1-2 | crops/ 不在 | ディレクトリなし | total_size_mb=0 で正常完了 | `test_1_2_no_crops_dir` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | 正常完了 | status=completed | `test_2_1_figure_completed` |
| 2-2 | figures_count 正しい | layout の by_type.figure と一致 | `test_2_2_figures_count` |
| 2-3 | tables_count 正しい | layout の by_type.table と一致 | `test_2_3_tables_count` |
| 2-4 | total_size_mb > 0 | crops/ が空でなければ正 | `test_2_4_total_size_positive` |
| 2-5 | total_size_mb 精度 | 小数第1位に丸め | `test_2_5_total_size_precision` |
| 2-6 | note フィールド | Phase 1 メッセージを含む | `test_2_6_note_message` |
| 2-7 | crops/ 未変更 | 実行前後でファイル数同一 | `test_2_7_crops_unchanged` |

## 3. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | status completed | | `test_3_1_status_completed` |
| 3-2 | completed_at 設定 | ISO 8601 | `test_3_2_completed_at_set` |
| 3-3 | summary.figures_count | 整数 | `test_3_3_summary_figures_count` |
| 3-4 | summary.tables_count | 整数 | `test_3_4_summary_tables_count` |
| 3-5 | summary.total_size_mb | float | `test_3_5_summary_total_size_mb` |
| 3-6 | summary.note | 文字列 | `test_3_6_summary_note` |

## 4. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 4-1 | step == "figure" | | `test_4_1_step_field` |
| 4-2 | status == "success" | | `test_4_2_status_success` |
| 4-3 | summary テキスト | "図形処理完了" を含む | `test_4_3_summary_text` |
| 4-4 | summary に件数 | 図 N 件、表 N 件 | `test_4_4_summary_counts_in_text` |
| 4-5 | next_step == "integrate" | | `test_4_5_next_step` |
| 4-6 | next_action | "unseal run --step integrate" | `test_4_6_next_action` |

## 5. 再実行・冪等性（CLI + Step）

| # | テストケース | 確認 | レイヤー | 関数 |
|:--|:--|:--|:--|:--|
| 5-1 | 2回実行で同一結果 | summary 値が同じ | Step | `test_5_1_idempotent_result` |
| 5-2 | completed_at 更新 | 前回と異なる | CLI | `test_5_2_completed_at_updated` |
| 5-3 | 後続 pending リセット | integrate 以降 | CLI | `test_5_3_downstream_reset` |
| 5-4 | crops/ 変更なし | ファイル数・サイズ不変 | Step | `test_5_4_crops_not_modified` |

## 6. 複数 PDF テスト（Step 直接）

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | doc_02 | 完了、tables_count >= 2 | `test_6_1_doc02_table_heavy` |
| 6-2 | doc_03 | 完了、figures_count >= 2 | `test_6_2_doc03_figure_heavy` |
| 6-3 | ADA290344 | 完了、figures_count >= 11、tables_count >= 4 | `test_6_3_ada290344_large_doc` |
| 6-4 | 全 PDF で total_size_mb 整合 | crops/ 実サイズと一致 | `test_6_4_size_matches_actual` |
