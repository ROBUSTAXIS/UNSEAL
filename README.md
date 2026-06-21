# UNSEAL

英語技術文書（PDF / 画像）を日本語の技術 Markdown に変換する AI-UX CLI ツール。

- 数式は画像で保持（LaTeX をコメントで併記）
- 図は画像埋め込み
- 表は Markdown で再構成
- 用語集による訳語の一貫性を確保

AI モデル処理はローカル GPU 上で実行。Claude Code をフロントエンドとした対話的ワークフローを提供する。

## アーキテクチャ

```
ユーザー ←自然言語対話→ Claude Code ←CLI実行→ unseal CLI ←モデル呼出→ AI モデル（ローカル GPU）
```

| 処理 | ツール |
|:---|:---|
| レイアウト解析 | DocLayout-YOLO |
| OCR・数式変換 | Surya |
| 表構造認識 | Surya TableRecPredictor |
| 用語抽出・翻訳・評価 | Gemma 3 12B (Ollama) |
| Markdown 生成 | ルールベース変換 |

## 処理の流れ（10 ステップ）

```
unseal init → プロジェクトフォルダ生成
  ↓
imaging   → PDF を画像に変換
layout    → レイアウト解析
ocr       → OCR・数式変換
figure    → 図形処理（画像埋め込み）
integrate → 結合・読み順ソート・見出しレベル判定
markdown  → 原文 Markdown 生成
  ↓
glossary  → 用語抽出 → ユーザーが用語集を編集
translate → 翻訳
evaluate  → 翻訳品質評価
```

## 前提条件

| 必要なもの | 備考 |
|:---|:---|
| Windows 11 | 動作確認済み |
| Python 3.11 以上 | `python --version` で確認 |
| NVIDIA GPU (VRAM 16GB 以上) | RTX 5070 Ti で動作確認済み |
| CUDA Toolkit 12.8 | `nvcc --version` で確認 |
| Ollama | https://ollama.com からインストール |

## セットアップ

```
src\tools\setup_all.bat
```

以下を順番に実行します:
1. Python 仮想環境の作成 (`src\unseal\.venv\`)
2. PyTorch + 依存パッケージのインストール
3. Ollama モデルの pull (`gemma3:12b`, `translategemma:12b`)

個別に実行する場合:
```
src\tools\setup_env.bat      # Python 環境のみ
src\tools\setup_ollama.bat   # Ollama モデルのみ
```

## 使い方

### PDF を翻訳する

1. `src\tools\run_pdf_vsc.bat` を PDF と同じフォルダにコピー
2. ダブルクリック

```
作業フォルダ/
├── run_pdf_vsc.bat       ← コピーしてくる
└── document.pdf          ← 翻訳したい PDF（1つだけ）
    ↓ ダブルクリック後
├── run_pdf_vsc.bat
├── document.pdf
└── document/             ← プロジェクトフォルダが生成される
    ├── manifest.json
    ├── settings.json
    ├── CLAUDE.md
    └── ...
```

init 完了後、VS Code が自動で開きます。Claude Code で対話しながらステップを実行してください。

### 画像フォルダを翻訳する

```
作業フォルダ/
├── run_images_vsc.bat    ← コピーしてくる
└── my_document/          ← 画像フォルダ（.png / .jpg が入っている）
```

同様にダブルクリックで init → VS Code 起動。

## プロジェクト構成

```
UNSEAL/
├── README.md                  ← このファイル
├── CLAUDE.md                  ← Claude Code 向けガイダンス
├── 01〜06_*.md                ← 概要レベルの設計資料
├── design/
│   ├── Phase01/設計/          ← Phase 1 詳細設計
│   ├── DesignParadigm/        ← AI-UX CLI 設計思想
│   └── tech-selection/        ← 技術選定の検証資料
├── src/
│   ├── pyproject.toml         ← パッケージ定義
│   ├── unseal/                ← CLI エンジン本体
│   ├── tests/                 ← テストコード
│   └── tools/                 ← セットアップ・実行バッチ
└── test_spec/                 ← テスト用 PDF
```

## トラブルシューティング

| 症状 | 対処 |
|:---|:---|
| `unseal` コマンドが見つからない | `setup_env.bat` を再実行 |
| Ollama 接続エラー | Ollama が起動しているか確認（タスクトレイ） |
| CUDA エラー / GPU 認識しない | `nvidia-smi` で GPU が見えるか確認 |
| VRAM 不足 | 他の GPU アプリを閉じる。ステップごとに自動解放される |
| モデルが見つからない | `setup_ollama.bat` を再実行 |

## 設計思想

UNSEAL は **AI-UX CLI** パラダイムに基づいて設計されています。AI エージェント（Claude Code）を第一級のユーザーとし、人間は自然言語対話を通じて間接的に CLI を操作します。

詳細は `design/DesignParadigm/AI-UX_CLI.md` を参照。

## ライセンス

UNSEAL は [AGPL-3.0](LICENSE) でライセンスされています。

### 依存ライブラリのライセンス

| パッケージ | ライセンス | 備考 |
|:---|:---|:---|
| PyMuPDF | AGPL-3.0 | PDF 処理 |
| DocLayout-YOLO | AGPL-3.0 | レイアウト解析 |
| Ultralytics | AGPL-3.0 | YOLO 基盤 |
| Surya (コード) | Apache-2.0 | OCR・数式・表認識 |
| Surya (モデル重み) | 独自ライセンス | 売上 $5M 超で有償 |
| PyTorch | BSD-3-Clause | |
| Gemma 3 | Google 独自 | Ollama 経由で利用 |
| その他 (typer, rich, pydantic 等) | MIT / BSD / Apache | |

テスト用 PDF（ADA290344.pdf）は米国政府の技術レポート（Distribution unlimited）です。
