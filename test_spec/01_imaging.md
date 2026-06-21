# unseal run --step imaging テストケース一覧

自動テスト: `src/tests/test_01_imaging.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_01_imaging.py -v
```

前提:

1. `unseal init` で初期化済みの PDF モードプロジェクトが存在すること。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\01_imaging\generate_all.bat
   ```

## テスト用 PDF

| ファイル | ページ数 | 特徴 |
|:---|:---:|:---|
| （ダミー生成） | 1〜105 | カテゴリ1〜8 で使用。テスト内で動的に生成 |
| `ADA290344.pdf` | 21 | 実文書。カテゴリ9 で使用。事前構築環境からコピー |

## テスト方針

テストレイヤーを 2 つに分け、それぞれの得意な範囲をカバーする。

| レイヤー | 方法 | 得意な検証 |
|:---|:---|:---|
| CLI レベル | `runner.invoke(app, ["run", ...])` | exit code、stdout JSON 構造、manifest 最終状態、後続ステップの pending リセット |
| Step 直接 | `ImagingStep` を直接インスタンス化して `run()` | 画像生成（ファイル数・命名・PNG 妥当性）、DPI 計算、page_start/page_end 制御、image_sizes メトリクス、クリーンアップ |

### カテゴリごとのレイヤー割り当て

| カテゴリ | レイヤー | 理由 |
|:---|:---|:---|
| 1. 入力バリデーション | CLI | StepController が manifest/settings の不在を検出する |
| 2. 基本動作 | Step 直接 | 画像ファイルの生成内容を検証する |
| 3. パラメータ | Step 直接 | DPI・ページ範囲の制御は ImagingStep の責務 |
| 4. manifest 更新 | CLI | StepController が manifest を書き出す |
| 5. JSON 出力 | CLI | stdout JSON は CLI 経由でのみ取得可能 |
| 6. 再実行・クリーンアップ | CLI + Step 直接 | クリーンアップは Step、pending リセットは StepController |
| 7. エッジケース | Step 直接 | 画像の内容・メトリクスの検証が中心 |

## 1. 入力バリデーション（CLI レベル、exit code 1 / 2）

| # | テストケース | 条件 | 期待結果 | テスト関数 |
|:--|:--|:--|:--|:--|
| 1-1 | manifest.json が存在しない | プロジェクトディレクトリに manifest.json がない | exit code 2、エラー JSON | `test_1_1_no_manifest` |
| 1-2 | settings.json が存在しない | プロジェクトディレクトリに settings.json がない | exit code 2、エラー JSON | `test_1_2_no_settings` |
| 1-3 | PDF ファイルが存在しない | manifest.source のファイルが見つからない | exit code 1、エラー JSON | `test_1_3_pdf_not_found` |
| 1-4 | PDF ファイルが破損 | manifest.source が壊れた PDF を指す | exit code 1、エラー JSON | `test_1_4_corrupted_pdf` |
| 1-5 | input_type が images のプロジェクト | 画像モードで init したプロジェクトに imaging 実行 | imaging スキップ（既に completed） | `test_1_5_images_mode_skip` |
| 1-6 | page_start > total_pages | settings.json で page_start=1000（PDF は 3 ページ） | exit code 1 または空の image_source | `test_1_6_page_start_exceeds_total` |
| 1-7 | page_start > page_end | settings.json で page_start=5, page_end=2 | exit code 1 または空の image_source | `test_1_7_page_start_gt_page_end` |

## 2. 正常系 — 基本動作（Step 直接、exit code 0）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 2-1 | デフォルト設定で全ページ画像化 | 全ページ分の PNG が image_source/ に生成される | `test_2_1_all_pages_generated` |
| 2-2 | image_source/ ディレクトリが作成される | プロジェクト配下に image_source/ が存在する | `test_2_2_image_source_created` |
| 2-3 | ファイル命名が page_NNN.png 形式 | ゼロ埋め連番、桁数はページ数に応じて動的 | `test_2_3_file_naming` |
| 2-4 | 生成ファイルが有効な PNG | PIL で開いて検証可能 | `test_2_4_valid_png` |
| 2-5 | DPI に応じた画像サイズ | 300dpi → ページサイズ × (300/72) のピクセル数 | `test_2_5_dpi_image_size` |
| 2-6 | 3 ページ PDF で 3 ファイル生成 | image_source/ に page_1.png ~ page_3.png | `test_2_6_three_pages` |
| 2-7 | 1 ページ PDF で 1 ファイル生成 | image_source/ に page_1.png のみ | `test_2_7_single_page` |

## 3. 正常系 — パラメータ（Step 直接、exit code 0）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 3-1 | dpi=150 で画像化 | 画像サイズが 300dpi の約半分 | `test_3_1_dpi_150` |
| 3-2 | dpi=600 で画像化 | 画像サイズが 300dpi の約 2 倍 | `test_3_2_dpi_600` |
| 3-3 | page_start=2 で途中から開始 | page_2.png から生成、page_1.png は存在しない | `test_3_3_page_start` |
| 3-4 | page_end=2 で途中まで | page_1.png, page_2.png のみ、page_3.png は存在しない | `test_3_4_page_end` |
| 3-5 | page_start=2, page_end=2 で 1 ページ | page_2.png のみ生成 | `test_3_5_single_page_range` |
| 3-6 | page_start=null, page_end=null（デフォルト） | 全ページ処理（2-1 と同じ） | `test_3_6_null_defaults` |

## 4. manifest.json 更新（CLI レベル）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 4-1 | 成功時に status が completed | steps.imaging.status == "completed" | `test_4_1_status_completed` |
| 4-2 | 成功時に completed_at が設定される | ISO 8601 形式のタイムスタンプ | `test_4_2_completed_at_set` |
| 4-3 | summary.total_pages が正しい | 処理したページ数と一致 | `test_4_3_summary_total_pages` |
| 4-4 | summary.image_sizes が正しい | ユニークな画像サイズの配列 | `test_4_4_summary_image_sizes` |
| 4-5 | ページ範囲指定時の total_pages | page_start=2, page_end=3 → total_pages=2 | `test_4_5_page_range_total_pages` |
| 4-6 | エラー時に status が変化する | 処理失敗時の manifest 状態 | `test_4_6_error_status` |

## 5. JSON 出力（CLI レベル、stdout）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 5-1 | 成功時の step フィールド | "imaging" | `test_5_1_step_field` |
| 5-2 | 成功時の status フィールド | "success" | `test_5_2_status_success` |
| 5-3 | 成功時の total_pages | 処理ページ数と一致 | `test_5_3_total_pages` |
| 5-4 | 成功時の image_sizes | ユニークなサイズ文字列の配列 | `test_5_4_image_sizes` |
| 5-5 | 成功時の summary | 開始ページ・終了ページ・総ページ数を含む | `test_5_5_summary_text` |
| 5-6 | 成功時の next_step | "layout" | `test_5_6_next_step` |
| 5-7 | 成功時の next_action | "unseal run --step layout" | `test_5_7_next_action` |
| 5-8 | エラー時の status | "error" | `test_5_8_error_status` |
| 5-9 | エラー時の error フィールド | エラーメッセージが含まれる | `test_5_9_error_message` |

## 6. 再実行・クリーンアップ

| # | テストケース | 確認ポイント | レイヤー | テスト関数 |
|:--|:--|:--|:--|:--|
| 6-1 | 2 回目の実行で image_source/ がクリアされる | 既存画像が削除されてから再生成 | Step 直接 | `test_6_1_cleanup_on_rerun` |
| 6-2 | 再実行で manifest の completed_at が更新 | 前回と異なるタイムスタンプ | CLI | `test_6_2_completed_at_updated` |
| 6-3 | 再実行で後続ステップが pending にリセット | layout 以降が全て pending に戻る | CLI | `test_6_3_downstream_reset` |
| 6-4 | ページ範囲を変更して再実行 | 前回と異なるページ数の画像が生成される | Step 直接 | `test_6_4_page_range_change` |

## 7. エッジケース（Step 直接）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 7-1 | ページサイズが混在する PDF | image_sizes に複数のサイズが記録される | `test_7_1_mixed_page_sizes` |
| 7-2 | 横長ページ（landscape）を含む PDF | 画像の w > h になる | `test_7_2_landscape_page` |
| 7-3 | 日本語ファイル名の PDF | manifest.source が日本語でも正常に処理 | `test_7_3_japanese_filename` |
| 7-4 | ファイル名にスペースを含む PDF | 正常に処理される | `test_7_4_filename_with_spaces` |
| 7-5 | 大量ページ PDF（100ページ以上） | 桁数が動的に決定（page_001 vs page_0001 等） | `test_7_5_many_pages_digit_width` |
