# unseal run --step translate テストケース一覧

自動テスト: `src/tests/test_08_translate.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_08_translate.py -v
```

前提:

1. glossary ステップまで完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\08_translate\generate_all.bat
   ```

## ステップの概要

translate ステップは以下を行う:

1. markdown/src/ 配下の Markdown ファイルを順に読み込む
2. ブロック単位でチャンク分割（chunk_size、ソフトリミット）
3. glossary.csv から該当用語をマッチし、用語集テキストをプロンプトに付与
4. 各チャンクを Ollama（translategemma）に送り翻訳テキストを取得
5. 翻訳済み Markdown を markdown/{lang}/ に保存（ヘッダー付き）
6. block_id ファイル（.blocks.json）を生成
7. 画像ディレクトリを src/ から {lang}/ にコピー
8. 翻訳文字比率（translate_character_rate）の統計・異常検知

**Ollama（translategemma）を使用する。** 翻訳で LLM 呼び出しあり。Ollama はバックグラウンドサービスとして常駐している前提。

### 出力ファイル

- `markdown/{lang}/01_chapter.md` — 翻訳済み Markdown（lang は settings の target_language）
- `markdown/{lang}/01_chapter.blocks.json` — ブロック行マッピング
- `markdown/{lang}/01_chapter/` — 画像ディレクトリ（src/ からコピー）

### 設定パラメータ（settings.json）

- `steps.translate.model` — Ollama モデル名
- `steps.translate.temperature` — 生成温度
- `steps.translate.chunk_size` — チャンクサイズ（文字数、ソフトリミット）
- `steps.translate.anomaly_sigma` — 翻訳文字比率の異常検知閾値
- `steps.translate.system` — システムプロンプトファイル
- `steps.translate.prompt` — プロンプトファイル

### 特記事項

- 再実行時は markdown/{lang}/ を削除してから再生成（`_get_cleanup_path`）
- glossary.csv の対訳が空の用語は warnings に記録
- ブロックマーカー（`<!-- block:N -->`）が翻訳結果から欠損した場合も warnings に記録
- 翻訳文字比率が anomaly_sigma 外のチャプターを warnings に記録

## テスト用 PDF

| ファイル | ページ数 | translate 上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | 標準的な構成。翻訳品質の基本検証 |
| `layout_test_doc_02.pdf` | 3 | 表・数式を含む。Markdown 構造維持の検証 |
| `layout_test_doc_03.pdf` | 3 | 数式多め。数式・画像参照が翻訳されないことの検証 |
| `ADA290344.pdf` | 21 | 実文書。複数チャプター、大規模翻訳の検証 |

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- Ollama（translategemma）が必要 — 翻訳で LLM 呼び出しあり
- LLM 出力の翻訳品質は個別文ではなく構造・比率の妥当性で検証
- ブロックマーカー維持・画像コピー等の構造的整合性を重視

### セットアップ

conftest.py に `setup_translate_project()` を追加。`test_spec/tmp_test/08_translate/` から事前構築環境をコピーする。

## カテゴリ一覧

| # | カテゴリ | レイヤー | Ollama |
|:---|:---|:---|:---|
| 1 | 入力バリデーション | CLI | 不要 |
| 2 | 基本動作 | Step 直接 | 必要 |
| 3 | 出力ファイル検証 | Step 直接 | 必要 |
| 4 | Markdown 構造維持 | Step 直接 | 必要 |
| 5 | 用語集連携 | Step 直接 | 必要 |
| 6 | 異常検知・警告 | Step 直接 | 必要 |
| 7 | manifest 更新 | CLI | 必要 |
| 8 | JSON 出力 | CLI | 必要 |
| 9 | 複数 PDF テスト | Step 直接 | 必要 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | glossary 未完了 | glossary=pending | exit != 0 | `test_1_1_glossary_not_completed` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | 正常完了 | status=completed | `test_2_1_translate_completed` |
| 2-2 | 翻訳ファイル生成 | markdown/{lang}/01_chapter.md が存在 | `test_2_2_translated_md_created` |
| 2-3 | chapters_translated > 0 | チャプターが翻訳された | `test_2_3_chapters_translated_positive` |
| 2-4 | total_characters > 0 | 翻訳文字数が正の値 | `test_2_4_total_characters_positive` |
| 2-5 | 翻訳テキストが日本語を含む | ひらがな・カタカナ・漢字が存在 | `test_2_5_contains_japanese` |

## 3. 出力ファイル検証（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | UTF-8 エンコーディング | 正常に読み込み可能 | `test_3_1_utf8_encoding` |
| 3-2 | Markdown ヘッダー存在 | frontmatter（---）が先頭にある | `test_3_2_markdown_header` |
| 3-3 | blocks.json 生成 | .blocks.json ファイルが存在 | `test_3_3_blocks_json_created` |
| 3-4 | blocks.json の構造 | block_id, type, lines を持つ | `test_3_4_blocks_json_structure` |
| 3-5 | 画像ディレクトリのコピー | {lang}/01_chapter/ が存在し画像を含む | `test_3_5_image_directory_copied` |

## 4. Markdown 構造維持（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 4-1 | 見出し記号（#）が保持 | 翻訳結果に # が存在 | `test_4_1_headings_preserved` |
| 4-2 | ブロックマーカー保持 | `<!-- block:N -->` が存在 | `test_4_2_block_markers_preserved` |
| 4-3 | 画像参照が未翻訳 | `![](...)` がそのまま | `test_4_3_image_refs_untranslated` |
| 4-4 | 数式が未翻訳 | `$$...$$` がそのまま | `test_4_4_math_untranslated` |
| 4-5 | 表構造が保持 | `|...|` パターンが存在 | `test_4_5_table_structure_preserved` |

## 5. 用語集連携（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 5-1 | glossary.csv が読み込まれる | エラーなく完了 | `test_5_1_glossary_loaded` |
| 5-2 | 対訳空の用語が warnings に出る | empty_glossary_keys に記録 | `test_5_2_empty_translation_warned` |
| 5-3 | glossary 訳語が翻訳結果に反映 | 熱効率・レイノルズ数等の訳語が翻訳文に含まれる（5候補中3以上） | `test_5_3_glossary_terms_reflected` |
| 5-4 | glossary.csv が存在する | ファイル存在 | `test_5_4_glossary_csv_exists` |
| 5-5 | ADA290344 の glossary 訳語反映 | 歯面接触解析・伝達誤差等が翻訳文に含まれる（4候補中2以上） | `test_5_5_glossary_terms_in_ada290344` |

## 6. 異常検知・警告（Step 直接）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | translate_character_rate が正の値 | 全チャプターで 0 < rate | `test_6_1_char_rate_positive` |
| 6-2 | avg_translate_character_rate が妥当 | 0.5〜3.0 の範囲内 | `test_6_2_avg_rate_reasonable` |
| 6-3 | block_marker_missing が記録される | 欠損があれば warnings に含む | `test_6_3_marker_missing_warned` |

## 7. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 7-1 | status completed | | `test_7_1_status_completed` |
| 7-2 | completed_at 設定 | ISO 8601 | `test_7_2_completed_at_set` |
| 7-3 | chapters_translated | 正の整数 | `test_7_3_summary_chapters_translated` |
| 7-4 | total_characters | 正の整数 | `test_7_4_summary_total_characters` |
| 7-5 | translate_character_rate | dict[str, float] | `test_7_5_summary_char_rate` |

## 8. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 8-1 | step == "translate" | | `test_8_1_step_field` |
| 8-2 | status == "success" | | `test_8_2_status_success` |
| 8-3 | summary に「翻訳」 | テキスト含む | `test_8_3_summary_text` |
| 8-4 | chapters_translated | 整数 | `test_8_4_chapters_translated` |
| 8-5 | total_characters | 整数 | `test_8_5_total_characters` |
| 8-6 | next_step == "evaluate" | | `test_8_6_next_step` |
| 8-7 | warnings がリスト | | `test_8_7_warnings_is_list` |

## 9. 複数 PDF テスト（Step 直接）

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 9-1 | doc_02 | 完了、翻訳ファイル生成 | `test_9_1_doc02_translated` |
| 9-2 | doc_03 | 完了、数式ドキュメントでも動作 | `test_9_2_doc03_math_doc` |
| 9-3 | ADA290344 | 完了、複数チャプター翻訳 | `test_9_3_ada290344_large_doc` |
| 9-4 | 全 PDF で翻訳ファイル生成 | markdown/{lang}/ に .md が存在 | `test_9_4_all_docs_translated` |
