# unseal init テストケース一覧

自動テスト: `src/tests/test_00_init.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_00_init.py -v
```

## 1. 引数バリデーション（exit code 2）

| # | テストケース | 入力 | 期待結果 | テスト関数 |
|:--|:--|:--|:--|:--|
| 1-1 | PDF パスも --images も指定なし | unseal init | エラー（引数不足） | `test_1_1_no_args` |
| 1-2 | PDF パスと --images を同時指定 | unseal init a.pdf --images dir/ | エラー（排他違反） | `test_1_2_both_pdf_and_images` |
| 1-3 | 存在しない PDF パス | unseal init nonexistent.pdf | エラー（ファイル未検出） | `test_1_3_nonexistent_pdf` |
| 1-4 | 存在しない画像ディレクトリ | unseal init --images nodir/ | エラー（ディレクトリ未検出） | `test_1_4_nonexistent_image_dir` |
| 1-5 | 画像ディレクトリが空（対象ファイルなし） | unseal init --images empty_dir/ | エラー（画像なし） | `test_1_5_empty_image_dir` |
| 1-6 | 出力先に既に manifest.json が存在 | -o existing_project/ | エラー（初期化済み検出） | `test_1_6_manifest_already_exists` |
| 1-7 | 画像モードで -o 未指定（出力が入力と衝突） | unseal init --images ./scans | エラー（衝突回避で -o 必須） | `test_1_7_image_mode_output_collision` |
| 1-8 | 出力先の親ディレクトリが存在しない | -o /no/such/parent/out | エラー（書き込み不可） | `test_1_8_parent_dir_not_exist` |

## 2. PDF モード — 正常系（exit code 0）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 2-1 | 基本：PDF のみ指定 | プロジェクトディレクトリが PDF と同階層に作成される | `test_2_1_basic_pdf` |
| 2-2 | -o で出力先指定 | 指定ディレクトリ配下に作成される | `test_2_2_with_output_option` |
| 2-3 | --standalone 指定 | CLAUDE.md / .claudeignore / .claude/ が生成されない | `test_2_3_standalone` |
| 2-4 | プロジェクトディレクトリ名 | PDF ファイル名（拡張子なし）と一致 | `test_2_4_project_dir_name` |
| 2-5 | PDF がプロジェクトにコピーされる | コピー先にファイルが存在し、内容が一致 | `test_2_5_pdf_copied` |
| 2-6 | manifest.json の初期値 | document_name, created_at(ISO 8601), total_pages, source が正しい | `test_2_6_manifest_initial_values` |
| 2-7 | 全ステップの status が "pending" | imaging 含む全ステップが pending | `test_2_7_all_steps_pending` |
| 2-8 | settings.json の初期値 | input_type: "pdf", 言語設定、各ステップのデフォルトパラメータ | `test_2_8_settings_initial_values` |
| 2-9 | prompts/ にテンプレート8ファイル生成 | heading_level, glossary, translate, evaluate × (system + user) | `test_2_9_prompts_generated` |
| 2-10 | JSON 出力の構造 | project_dir, pages, next_step: "unseal run --step imaging" 等 | `test_2_10_json_output_structure` |
| 2-11 | JSON 出力のパスが絶対パス | 全パスフィールドが絶対パス＆スラッシュ区切り | `test_2_11_paths_are_absolute_with_slashes` |
| 2-12 | --type と --domain 指定 | settings.json の document_type, domain に値が入る | `test_2_12_type_and_domain` |
| 2-13 | --type のみ指定 | document_type に値、domain は空文字 | `test_2_13_type_only` |
| 2-14 | --domain のみ指定 | domain に値、document_type は空文字 | `test_2_14_domain_only` |
| 2-15 | --type / --domain 未指定 | 両方空文字 | `test_2_15_no_type_no_domain` |

## 3. 画像モード — 正常系（exit code 0）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 3-1 | 基本：画像ディレクトリ + -o 指定 | プロジェクト作成、imaging 完了状態 | `test_3_1_basic_images` |
| 3-2 | 自然順ソート | img_2.png が img_10.png より前に処理される | `test_3_2_natural_sort` |
| 3-3 | 混在フォーマット対応 | .jpg, .jpeg, .tif, .tiff, .png が全て PNG に変換 | `test_3_3_mixed_formats` |
| 3-4 | image_source/ の連番命名 | page_001.png, page_002.png, ... の3桁ゼロ埋め | `test_3_4_sequential_naming` |
| 3-5 | manifest.json で imaging が completed | steps.imaging.status == "completed" | `test_3_5_imaging_completed` |
| 3-6 | settings.json で input_type: "images" | PDF モードとの差分が正しい | `test_3_6_settings_input_type_images` |
| 3-7 | JSON 出力の next_step | "unseal run --step layout"（imaging スキップ） | `test_3_7_next_step_layout` |
| 3-8 | JSON 出力の summary | "imaging 完了" が含まれる | `test_3_8_summary_imaging_done` |
| 3-9 | 画像モード + --standalone | Claude Code 連携ファイルなし、その他は同じ | `test_3_9_images_standalone` |

## 4. エラー処理・異常系（exit code 1）

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 4-1 | 破損した PDF | fitz.open() 失敗 → エラー JSON 出力 | `test_4_1_corrupted_pdf` |
| 4-2 | 書き込み権限のないディレクトリ | ファイル I/O エラー | （未自動化）|
| 4-3 | 画像変換失敗（破損画像） | PIL エラー → 適切なエラーメッセージ | `test_4_3_corrupted_image` |
| 4-4 | 対象外フォーマットのみのディレクトリ | .bmp や .gif のみ → 画像なしエラー | `test_4_4_unsupported_formats_only` |

## 5. Claude Code 連携ファイル生成

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 5-1 | .claudeignore の内容 | 中間データディレクトリ・PDF が除外リストにある | `test_5_1_claudeignore_content` |
| 5-2 | CLAUDE.md の生成 | ワークフロー手順・フィールド定義等が含まれる | `test_5_2_claude_md_generated` |
| 5-3 | .claude/commands/unseal-run.md 生成 | スラッシュコマンド定義が存在 | `test_5_3_command_files` |
| 5-4 | .claude/instructions.md 生成 | ファイル変更制限・パラメータ調整ガイドライン | `test_5_4_instructions_md` |
| 5-5 | --standalone で全て非生成 | 5-1 ~ 5-4 のファイルが一切ない | `test_5_5_standalone_no_claude_files` |

## 6. エッジケース

| # | テストケース | 確認ポイント | テスト関数 |
|:--|:--|:--|:--|
| 6-1 | ファイル名に日本語を含む PDF | 日本語マニュアル.pdf → ディレクトリ名・manifest が正しい | `test_6_1_japanese_filename` |
| 6-2 | ファイル名にスペースを含む PDF | my document.pdf → 正常に処理される | `test_6_2_filename_with_spaces` |
| 6-3 | 1ページの PDF | total_pages: 1 | `test_6_3_single_page_pdf` |
| 6-4 | 大量ページの PDF（500ページ等） | ページ数取得のみで画像化はしない（init は軽量） | （未自動化）|
| 6-5 | 画像1枚のみのディレクトリ | page_001.png のみ生成、total_pages: 1 | `test_6_5_single_image` |
| 6-6 | 画像が1000枚以上 | 桁数が動的に決定される（実装済み） | `test_6_6_dynamic_digit_width` |
| 6-7 | -o に既存の空ディレクトリ指定 | 正常に作成される（manifest.json がなければ OK） | `test_6_7_existing_empty_output_dir` |
