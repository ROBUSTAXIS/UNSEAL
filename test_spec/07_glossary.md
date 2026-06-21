# unseal run --step glossary テストケース一覧

自動テスト: `src/tests/test_07_glossary.py`

```bash
cd src
unseal/.venv/Scripts/python.exe -m pytest tests/test_07_glossary.py -v
```

前提:

1. markdown ステップまで完了した状態。
2. テスト実行前に以下を一度実行し、テスト用中間ファイルを生成しておくこと:
   ```
   test_spec\tools\07_glossary\generate_all.bat
   ```

## ステップの概要

glossary ステップは以下を行う:

1. markdown/src/ 配下の Markdown ファイル（00_frontmatter.md, 01_chapter.md 等）を順に読み込む
2. 各ファイルの内容を Ollama（Gemma 3）に送り、専門用語を抽出（JSON 形式で取得）
3. Pydantic バリデータで LLM レスポンスを検証・正規化
4. (term, context) をキーとして重複を除去
5. 既存 glossary.csv があればマージ（ユーザー編集エントリを保護）
6. glossary.csv を UTF-8-SIG で出力

**Ollama（Gemma 3）を使用する。** 用語抽出で LLM 呼び出しあり。Ollama はバックグラウンドサービスとして常駐している前提。

### 出力ファイル

- `glossary.csv` — プロジェクトルート直下。CSV（en, ja, context, risk_type, reason, candidates）

### 設定パラメータ（settings.json）

- `steps.glossary.model` — Ollama モデル名
- `steps.glossary.temperature` — 生成温度
- `steps.glossary.system` — システムプロンプトファイル
- `steps.glossary.prompt` — プロンプトファイル

### 特記事項

- `glossary.csv` はユーザー編集データのため、再実行時に削除されない（`_get_cleanup_path` が空リスト）
- candidates 列はパイプ区切り（`|`）で格納

## テスト用 PDF

| ファイル | ページ数 | glossary 上の特徴 |
|:---|:---:|:---|
| `layout_test_doc_01.pdf` | 3 | 標準的な構成。技術用語が適度に含まれる |
| `layout_test_doc_02.pdf` | 3 | 密なレイアウト。用語の重複が発生しやすい |
| `layout_test_doc_03.pdf` | 3 | 数式多め。数学用語が含まれる |
| `ADA290344.pdf` | 21 | 実文書。歯車工学の専門用語が多数 |

## テスト方針

- CLI レベル + Step 直接の 2 レイヤー
- Ollama（Gemma 3）が必要 — 用語抽出で LLM 呼び出しあり
- Validator（Pydantic）の単体テストは LLM 不要
- LLM 出力の正確さは個別用語ではなく件数・構造の妥当性で検証

### セットアップ

conftest.py に `setup_glossary_project()` を追加。`test_spec/tmp_test/07_glossary/` から事前構築環境をコピーする。

## カテゴリ一覧

| # | カテゴリ | レイヤー | Ollama |
|:---|:---|:---|:---|
| 1 | 入力バリデーション | CLI | 不要 |
| 2 | 基本動作 | Step 直接 | 必要 |
| 3 | CSV フォーマット検証 | Step 直接 | 必要 |
| 4 | 再実行・マージ | Step 直接 | 必要 |
| 5 | manifest 更新 | CLI | 必要 |
| 6 | JSON 出力 | CLI | 必要 |
| 7 | 複数 PDF テスト | Step 直接 | 必要 |
| 8 | Validator 単体テスト | 単体 | 不要 |

---

## 1. 入力バリデーション（CLI）

| # | テストケース | 条件 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 1-1 | markdown 未完了 | markdown=pending | exit != 0 | `test_1_1_markdown_not_completed` |

## 2. 基本動作（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 2-1 | 正常完了 | status=completed | `test_2_1_glossary_completed` |
| 2-2 | glossary.csv 生成 | ファイル存在 | `test_2_2_glossary_csv_created` |
| 2-3 | CSV ヘッダー正しい | en, ja, context, risk_type, reason, candidates | `test_2_3_csv_header_correct` |
| 2-4 | terms_extracted > 0 | LLM が用語を抽出した | `test_2_4_terms_extracted_positive` |
| 2-5 | terms_added > 0 | 新規用語が追加された | `test_2_5_terms_added_positive` |
| 2-6 | 全行に en 列あり | 原文用語が空でない | `test_2_6_all_rows_have_term` |
| 2-7 | 全行に context 列あり | 文脈が空でない | `test_2_7_all_rows_have_context` |

## 3. CSV フォーマット検証（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 3-1 | UTF-8-SIG エンコーディング | BOM（0xEF 0xBB 0xBF）あり | `test_3_1_csv_utf8_sig` |
| 3-2 | risk_type 有効値のみ | "", "ambiguity", "rare_compound", "uncertainty" | `test_3_2_valid_risk_types` |
| 3-3 | candidates パイプ区切り | `\|` で分割可能 or 空 | `test_3_3_candidates_pipe_separated` |
| 3-4 | (term, context) 重複なし | 全行ユニーク | `test_3_4_no_duplicate_entries` |

## 4. 再実行・マージ（Step 直接、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 4-1 | 再実行後も csv 存在 | ファイル存在 | `test_4_1_csv_exists_after_rerun` |
| 4-2 | 既存エントリ保持 | ユーザー編集した ja 列が維持される | `test_4_2_user_edits_preserved` |
| 4-3 | 同一用語の重複なし | 再実行で行数が倍増しない | `test_4_3_no_duplicate_on_rerun` |
| 4-4 | completed_at 更新 | 前回と異なる | `test_4_4_completed_at_updated` |

## 5. manifest 更新（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 5-1 | status completed | | `test_5_1_status_completed` |
| 5-2 | completed_at 設定 | ISO 8601 | `test_5_2_completed_at_set` |
| 5-3 | terms_extracted | 0 以上の整数 | `test_5_3_summary_terms_extracted` |
| 5-4 | terms_added | 0 以上の整数 | `test_5_4_summary_terms_added` |
| 5-5 | terms_added <= terms_extracted | 重複除去で減る | `test_5_5_added_le_extracted` |

## 6. JSON 出力（CLI、doc_01）

| # | テストケース | 確認 | 関数 |
|:--|:--|:--|:--|
| 6-1 | step == "glossary" | | `test_6_1_step_field` |
| 6-2 | status == "success" | | `test_6_2_status_success` |
| 6-3 | summary に「用語抽出」 | テキスト含む | `test_6_3_summary_text` |
| 6-4 | metrics.terms_extracted | 整数 | `test_6_4_metrics_terms_extracted` |
| 6-5 | metrics.terms_added | 整数 | `test_6_5_metrics_terms_added` |
| 6-6 | next_step == "translate" | | `test_6_6_next_step` |
| 6-7 | terms_added > 0 で next_action に「glossary.csv」 | 編集を促す | `test_6_7_next_action_edit` |
| 6-8 | warnings がリスト | | `test_6_8_warnings_is_list` |

## 7. 複数 PDF テスト（Step 直接）

| # | PDF | 確認 | 関数 |
|:--|:--|:--|:--|
| 7-1 | doc_02 | 完了、用語が抽出される | `test_7_1_doc02_terms_extracted` |
| 7-2 | doc_03 | 完了、数式ドキュメントでも動作 | `test_7_2_doc03_math_doc` |
| 7-3 | ADA290344 | 完了、用語数が十分（> 10 件） | `test_7_3_ada290344_large_doc` |
| 7-4 | 全 PDF で csv 生成 | glossary.csv が存在 | `test_7_4_all_docs_have_csv` |

## 8. Validator 単体テスト（モデル不要）

`GlossaryList.to_list()` と `GlossaryItem` の検証。Ollama 不要。

| # | テストケース | 入力 | 期待 | 関数 |
|:--|:--|:--|:--|:--|
| 8-1 | 正常形式 | `{"results": [...]}` | パース成功 | `test_8_1_normal_format` |
| 8-2 | 生配列救済 | `[...]` | パース成功 | `test_8_2_raw_array_fallback` |
| 8-3 | 単一オブジェクト救済 | `{"term":...}` | パース成功 | `test_8_3_single_object_fallback` |
| 8-4 | term 空文字 | `"term": ""` | ValidationError | `test_8_4_empty_term_rejected` |
| 8-5 | context 空文字 | `"context": ""` | ValidationError | `test_8_5_empty_context_rejected` |
| 8-6 | 不正な risk_type | `"risk_type": "invalid"` | ValidationError | `test_8_6_invalid_risk_type` |
| 8-7 | 不正な JSON | `"not json"` | ValueError | `test_8_7_invalid_json` |
