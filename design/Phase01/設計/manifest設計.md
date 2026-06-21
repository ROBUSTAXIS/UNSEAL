# manifest.json 設計

## 目的

manifest.json はプロジェクトの**進捗・各ステップの結果サマリ**を一元管理するファイル。
CLI の各ステップが実行結果を書き込む**動的データ専用**のファイルであり、ユーザーが編集する設定は含めない（設定は `settings.json` に分離。`設定ファイル設計.md` を参照）。

| 役割 | 説明 |
|:---|:---|
| 進捗管理・途中再開 | 各ステップの状態（pending/completed/error）を記録し、未完了ステップからの再開を可能にする |
| 結果サマリ（Claude Code のフロントガラス） | 各ステップの処理結果を集計し、Claude Code が中間データを直接読まずに状況を把握できるようにする |

### 設計原則

- `.claudeignore` により中間データ（layout_analysis/, ocr_results/ 等）は Claude Code から見えない
- Claude Code が読めるのは manifest.json、settings.json、glossary.csv、CLAUDE.md のみ
- したがって **manifest.json が Claude Code にとって唯一の状況把握手段**
- 各ステップの実行後に CLI が manifest.json の summary を更新する
- stdout にも結果 JSON を出力するが、manifest.json はログとして永続化される

## 構造ドラフト

```json
{
  "document_name": "GearGeometryAndAppliedTheory",
  "created_at": "2026-04-22T10:00:00",
  "total_pages": 500,
  "source": "GearGeometryAndAppliedTheory.pdf",

  "steps": {
    "imaging": {
      "status": "completed",
      "completed_at": "2026-04-22T10:05:00",
      "summary": {
        "total_pages": 500,
        "image_sizes": ["w:2480, h:3508"]
      }
    },

    "layout": {
      "status": "completed",
      "completed_at": "2026-04-22T10:15:00",
      "summary": {
        "total_regions": 3200,
        "by_type": {
          "title": 45,
          "plain_text": 2100,
          "figure": 180,
          "table": 95,
          "isolate_formula": 320,
          "figure_caption": 160,
          "table_caption": 90,
          "table_footnote": 40,
          "formula_caption": 120,
          "abandon": 50
        },
        "regions_per_page": 6.4,
        "avg_coverage_ratio": 0.85,
        "avg_overlap_ratio": 0.02,
        "avg_confidence": 0.87,
        "confidence_stdev": 0.15,
        "low_confidence_count": 12,
        "anomaly_pages": 3,
        "warnings": [
          "page 5: coverage_ratio=0.30（平均0.85、2.0σ外）",
          "page 47: low_confidence 5件",
          "page 128: overlap_ratio=0.35（平均0.02、2.0σ外）"
        ]
      }
    },

    "ocr": {
      "status": "completed",
      "completed_at": "2026-04-22T10:45:00",
      "summary": {
        "pages_processed": 500,
        "total_ocr_regions": 3020,
        "skipped_regions": 180,
        "empty_text_count": 8,
        "math_expressions": 320,
        "total_characters": 245000,
        "avg_confidence": 0.91,
        "confidence_stdev": 0.05,
        "low_confidence_count": 12,
        "anomaly_pages": 3,
        "warnings": [
          "page 47: low_confidence 3件",
          "page 128: low_confidence 1件"
        ]
      }
    },

    "figure": {
      "status": "completed",
      "completed_at": "2026-04-22T10:45:01",
      "summary": {
        "figures_count": 180,
        "tables_count": 95,
        "total_size_mb": 42.5,
        "note": "Phase 1: no processing (images kept as-is from layout step)"
      }
    },

> figure の figures_count / tables_count は layout の by_type から取得。markdown ステップの figures_embedded / tables_generated との整合性チェックに使用する。

    "integrate": {
      "status": "completed",
      "completed_at": "2026-04-22T11:00:00",
      "summary": {
        "total_regions_before": 3200,
        "total_regions_after": 3166,
        "merged_count": 34,
        "heading_structure": [
          { "level": 1, "count": 12, "titles": [
            "Chapter 1 Introduction",
            "Chapter 2 Gear Geometry and Nomenclature",
            "Chapter 3 Involute Gearing",
            "Chapter 4 Helical Gears",
            "Chapter 5 Bevel Gears",
            "Chapter 6 Worm Gears",
            "Chapter 7 Gear Tooth Contact",
            "Chapter 8 Gear Strength",
            "Chapter 9 Gear Manufacturing",
            "Chapter 10 Gear Materials",
            "Chapter 11 Lubrication",
            "Chapter 12 Appendix"
          ]},
          { "level": 2, "count": 48 },
          { "level": 3, "count": 95 }
        ],
        "warnings": []
      }
    },

    "markdown": {
      "status": "completed",
      "completed_at": "2026-04-22T11:30:00",
      "summary": {
        "has_frontmatter": true,
        "chapters_generated": 12,
        "figures_embedded": 180,
        "tables_generated": 95,
        "formulas_embedded": 320
      }
    },

    "glossary": {
      "status": "completed",
      "completed_at": "2026-04-22T11:35:00",
      "summary": {
        "terms_extracted": 50,
        "terms_added": 30
      }
    },

    "translate": {
      "status": "completed",
      "completed_at": "2026-04-22T12:00:00",
      "summary": {
        "chapters_translated": 12,
        "total_characters": 45000,
        "translate_character_rate": {
          "00_frontmatter.md": 1.72,
          "01_chapter.md": 1.85,
          "02_chapter.md": 1.63
        },
        "avg_translate_character_rate": 1.73,
        "translate_character_rate_stdev": 0.09,
        "anomaly_chapters": 1,
        "block_marker_missing": {
          "00_frontmatter.md": [],
          "01_chapter.md": [15, 16],
          "02_chapter.md": []
        },
        "warnings": [
          "02_chapter.md: translate_character_rate=1.63（平均1.73、2.0σ外）",
          "01_chapter.md: block_marker欠損 [15, 16]",
          "'torque' の対訳が設定されていない"
        ]
      }
    },

    "evaluate": {
      "status": "completed",
      "completed_at": "2026-04-22T12:00:00",
      "summary": {
        "chapters_evaluated": 12,
        "issues_by_type": {
          "structural_error": 2,
          "omission": 5,
          "term_mismatch": 8,
          "translationese": 15,
          "addition": 1
        },
        "issues_by_severity": {
          "1": 12,
          "2": 10,
          "3": 7,
          "4": 2
        },
        "total_issues": 31,
        "llm_questions": [
          {"chapter": "03_chapter.md", "block_id": 8, "question": "この文は図のキャプションの一部で、意図的な省略の可能性がある。原文の文脈を確認してほしい"}
        ],
        "warnings": []
      }
    }
  }
}
```

## 各フィールドの解説

### 書き込み主体の一覧

| フィールド | 書き込む主体 | タイミング |
|:---|:---|:---|
| document_name | `unseal init` | 初期化時（PDF ファイル名から取得） |
| created_at | `unseal init` | 初期化時 |
| total_pages | `unseal init` | 初期化時（PDF のページ数をカウント） |
| source | `unseal init` | 初期化時（PDF ファイル名） |
| steps.imaging | `unseal run --step imaging` | ステップ2（画像化）実行後 |
| steps.layout | `unseal run --step layout` | ステップ3（レイアウト解析）実行後 |
| steps.ocr | `unseal run --step ocr` | ステップ4（OCR・数式変換）実行後 |
| steps.figure | `unseal run --step figure` | ステップ5（図形処理）実行後 |
| steps.integrate | `unseal run --step integrate` | ステップ6（統合）実行後 |
| steps.markdown | `unseal run --step markdown` | ステップ7（Markdown化）実行後 |
| steps.glossary | `unseal run --step glossary` | ステップ8（用語抽出）実行後 |
| steps.translate | `unseal run --step translate` | ステップ9（翻訳）実行後 |
| steps.evaluate | `unseal run --step evaluate` | ステップ10（翻訳評価）実行後 |

> `unseal init` が全ステップを `"status": "pending", "summary": null` で初期化する。
> 各ステップの CLI が実行後に自身の status と summary を上書きする。

### トップレベル

| フィールド | 型 | 説明 |
|:---|:---|:---|
| document_name | string | ドキュメント名（PDF ファイル名から取得。プロジェクトディレクトリ名の基になる） |
| created_at | string (ISO 8601) | プロジェクト作成日時 |
| total_pages | int | 入力 PDF の総ページ数（init 時にカウント） |
| source | string | 入力 PDF のファイル名 |

### steps.{step_name}

| フィールド | 型 | 説明 |
|:---|:---|:---|
| status | string | "pending" / "completed" / "error" |
| completed_at | string (ISO 8601) | 完了日時（pending 時は省略） |
| summary | object \| null | ステップ固有の結果サマリ（pending 時は null） |

### summary の設計指針

| 指針 | 理由 |
|:---|:---|
| 統計情報のみ（件数・内訳） | Claude Code がファイル数千個を読まずに状況を把握できる |
| 原文テキストを含めない | セキュリティ（.claudeignore を迂回しない） |
| heading の titles は例外的に含める | 章構造の把握は対話に不可欠。title テキスト程度はリスク低 |
| warnings は具体的に | Claude Code がユーザーに報告すべき内容を判断できる |

## 途中再開

manifest.json の status フィールドで再開位置を判定する。

- `unseal run --step <name>`: 指定ステップを実行（status を無視して強制実行）
- `unseal run --to <name>`: 指定ステップまで一括実行（"pending" または "error" のステップから再開）
- `unseal status`: manifest.json を読んで進捗を返す

### 再開の判定ロジック

```
for step in [imaging, layout, ocr, figure, integrate, markdown, glossary, translate, evaluate]:
    if manifest.steps[step].status != "completed":
        ここから再開
```

error 状態のステップは再実行を試みる。成功すれば completed に、再度失敗すれば error のまま。

### 完了済みステップの再実行ルール

`--step <name>` で完了済みステップを明示指定した場合、意図的な再実行とみなす。
このとき、manifest.json と中間データを以下のルールで更新する。

**manifest.json の更新:**

1. 対象ステップ — `completed_at` を上書き、`summary` を新しい結果で更新
2. 下流ステップ — すべて `"status": "pending"`, `"completed_at": null`, `"summary": null` にリセット
3. 上流ステップ — 保持（変更なし）

例: ocr を再実行した場合

| ステップ | 処理 | 理由 |
|:---|:---|:---|
| imaging | 保持 (completed) | 上流。影響を受けない |
| layout | 保持 (completed) | 上流。影響を受けない |
| ocr | 再実行 (completed) | 対象ステップ。completed_at を上書き |
| figure | リセット (pending) | 下流。OCR 結果に依存するため古いデータは無効 |
| integrate 以降 | リセット (pending) | 下流。すべてのデータが無効化される |

**中間データのクリーンアップ:**

- 対象ステップは実行開始時に自身の出力ディレクトリをクリーンアップ（削除）してから処理を開始する。ディレクトリの再作成は各ステップの run_step 内でファイル保存時に行う
- 下流ステップの中間データは manifest のリセットのみ行い、ファイルは削除しない（次回実行時に各ステップが自身でクリーンアップする）
- **例外: glossary.csv** — ユーザーが手動編集する用語集ファイルのため、glossary ステップの再実行時にも削除しない。再実行時は既存の確定済み用語を保持しつつ、新規用語の追加・不要用語の整理を行う

## Claude Code からの利用例

```
ユーザー:  実行して
Claude:    (manifest.json と settings.json を読む)
Claude:    500ページのPDFです。設定:
           - 言語: 英語 → 日本語
           - モデル: gemma3:12b
           - 分野: 機械工学
           変更しますか？
ユーザー:  そのままで
Claude:    (unseal run --step imaging 実行、完了後 manifest.json を再読込)
Claude:    画像化完了。500ページを変換しました。
           レイアウト解析に進みます。
Claude:    (unseal run --step layout 実行、完了後 manifest.json を再読込)
Claude:    レイアウト解析完了。3200個の領域を検出:
           - 本文: 2100、図: 180、表: 95、数式: 320
           - 低信頼度の領域が12個、3ページ目に重複検出あり
           続行しますか？
ユーザー:  続けて
Claude:    (unseal run --step ocr ... 各ステップ実行)
Claude:    統合完了。12章構成:
           1. Introduction
           2. Gear Geometry and Nomenclature
           3. Involute Gearing
           ...
           用語抽出に進みます。
Claude:    (unseal run --step glossary 実行後、glossary.csv を読む)
Claude:    128個の用語を抽出しました:
           - involute gear → インボリュート歯車
           - thermal conductivity → 熱伝導率
           ...
           編集しますか？
```

## 決定済みの検討結果

- heading_structure の titles に原文を含めるか → 章タイトル程度は公開情報と判断して**含める**。ただし注意書きとして CLAUDE.md に記載
- error 時の詳細情報をどこまで manifest に入れるか → **入れない**。manifest は `status: "error"` のみ。エラーメッセージは stdout JSON に出力し、スナップショット（`stdout_{step}.json`）に保存される。デバッグ情報はログファイルへ
- glossary の `user_edited` → CLI が検知できず Claude Code も既知の情報なので**削除**
