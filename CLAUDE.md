# CLAUDE.md

このファイルは、本リポジトリのコードを扱う際の Claude Code (claude.ai/code) へのガイダンスです。

## プロジェクト概要

**UNSEAL** — 英語技術文書（画像/PDF）を日本語の技術 Markdown に変換する AI-UX CLI ツール。数式は LaTeX、図は画像埋め込み（Phase 1）、表は Markdown で再構成する。AI モデル処理は RTX 5070 Ti（VRAM 16GB）上でローカル実行。Claude Code をフロントエンドとした対話的ワークフローを提供する。

## 現在のフェーズ

**Phase 1 詳細設計** — 全モデルの検証が完了し、AI-UX CLI の詳細設計を進めている段階。

## アーキテクチャ

**AI-UX CLI 構成。** Python CLI（unseal）が処理エンジン、Claude Code がフロントエンド。

```
ユーザー ←自然言語対話→ Claude Code ←CLI実行→ unseal CLI ←モデル呼出→ AI モデル（ローカル GPU）
```

> **方針変更（2026-04-21）:** C# GUI + Python FastAPI 構成から AI-UX CLI に転換。

### 採用技術

| ステージ | ツール | 基盤 | 状況 |
|:---|:---|:---|:---|
| フロントエンド | Claude Code | Anthropic API | 採用 |
| CLI エンジン | Python (Typer) | — | 新規開発 |
| レイアウト解析 | DocLayout-YOLO | PyTorch | 検証済み・採用 |
| OCR・数式変換 | Surya | PyTorch | 検証済み・採用 |
| 表構造認識 | Surya TableRecPredictor | PyTorch | 検証済み・採用 |
| 図形処理 | 画像のまま埋め込み | — | Phase 1 方針確定 |
| Markdown化 | ルールベース変換 | — | LLM不使用に変更 |
| 用語抽出・翻訳 | Gemma 3 12B | Ollama | 検証済み・採用 |

詳細は `06_技術選定結果.md` を参照。

### 処理ステップ（全10ステップ）

1. 入力 → 2. 画像化 → 3. レイアウト解析(DocLayout-YOLO) → 4. OCR・数式変換(Surya) → 5. 図形処理(画像埋め込み) → 6. 統合(結合・重複マージ・読み順ソート・heading_level判定(Gemma 3)) → 7. Markdown化(ルールベース変換) → 8. 用語抽出・用語集作成(Gemma 3 + ユーザー編集) → 9. 翻訳(Gemma 3) → 10. 翻訳評価(Gemma 3)

詳細は `03_アーキテクチャの概要.md` を参照。

### 主要な設計方針

- 基盤フレームワークは PyTorch に統一（PaddlePaddle 不要）
- CLI は非対話・JSON 出力。フロー制御と対話は Claude Code が担当
- ステップごとにプロセス起動→終了。VRAM は自動解放
- 古い文書は前処理なしで直接モデルに渡す（Surya / DocLayout-YOLO がノイズに対応済み）

### CLI コマンド体系

```bash
unseal init <PDF_PATH> [-o OUTPUT] [--standalone]           # プロジェクト初期化（デフォルトで Claude Code 連携）
unseal run [PROJECT_DIR] --step [STEP_NAME]                 # ステップ実行（省略時は次の未完了ステップ）
unseal run [PROJECT_DIR] --to <STEP_NAME>                   # 指定ステップまで一括実行（warnings で停止）
unseal run [PROJECT_DIR] --to <STEP_NAME> --force           # warnings を無視して続行
unseal status [PROJECT_DIR]                                 # 進捗確認
```

詳細は `design/Phase01/設計/CLIアーキテクチャ設計.md` を参照。

## 開発環境

- **OS:** Windows 11 Pro (x64)
- **GPU:** RTX 5070 Ti（Compute Capability 12.0 / Blackwell）
- **CUDA Toolkit:** 12.8（インストール済み）
- **Python:** 3.11.9（インストール済み）
- **PyTorch:** 2.11.0+cu128（インストール済み）

## ドキュメント構成

- `01` 〜 `06`: 概要レベルの設計資料（ルート直下）
- `99_残件.md`: 未決事項のトラッキング
- `design/Phase01/`: Phase 1 の詳細設計資料
- `design/tech-selection/`: 技術選定の検証資料
- `src/tech-selection/`: 検証用スクリプト・仮想環境

## ユーザーについて

- C# が主スキル。Python は初学者
- 資料は日本語で統一
- 設計を丁寧にまとめてから実装に入るスタイル
