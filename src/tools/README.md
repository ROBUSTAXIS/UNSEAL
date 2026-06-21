# UNSEAL セットアップ・実行ガイド

## 前提条件

| 必要なもの | 備考 |
|:---|:---|
| Windows 11 | 動作確認済み |
| Python 3.11 以上 | `python --version` で確認 |
| NVIDIA GPU (VRAM 16GB 以上) | RTX 5070 Ti で動作確認済み |
| CUDA Toolkit 12.8 | `nvcc --version` で確認 |
| Ollama | https://ollama.com からインストール |

## 初回セットアップ

### 一括セットアップ（推奨）

```
src\tools\setup_all.bat
```

以下を順番に実行します:
1. Python 仮想環境の作成 (`src\unseal\.venv\`)
2. PyTorch + 依存パッケージのインストール
3. Ollama モデルの pull (`gemma3:12b`, `translategemma:12b`)

所要時間: 初回は 10〜30 分程度（モデルのダウンロード時間による）。

### 個別セットアップ

問題が起きたとき、片方だけやり直したい場合:

```
src\tools\setup_env.bat      # Python 環境のみ
src\tools\setup_ollama.bat   # Ollama モデルのみ
```

## UNSEAL の実行

### 使い方

1. 環境変数 `UNSEAL_HOME` を設定（初回のみ）
   ```
   set UNSEAL_HOME=D:\UserLink\Sekino\Documents\Training\UNSEAL
   ```
2. `run.bat` を翻訳したい PDF と同じフォルダにコピー
3. ダブルクリック

```
翻訳作業フォルダ/
├── run.bat            ← コピーしてくる
└── document.pdf       ← 翻訳したい PDF（1つだけ）
    ↓ ダブルクリック後
├── run.bat
├── document.pdf
└── document/          ← プロジェクトフォルダが生成される
    ├── manifest.json
    ├── settings.json
    ├── CLAUDE.md
    └── ...
```

bat ファイルは以下を実行します:
1. 入力ファイル（PDF or 画像フォルダ）を検出して `unseal init` を実行
2. `.code-workspace` を生成し、VS Code を自動オープン

VS Code が開いたら Claude Code で対話しながらステップを実行します。

### 画像フォルダから始める場合

```
翻訳作業フォルダ/
├── run_images_vsc.bat     ← コピーしてくる
└── my_document/           ← 画像フォルダ（.png / .jpg が入っている）
```

ダブルクリックで init → VS Code 起動。

## 処理の流れ（10 ステップ）

```
unseal init → プロジェクトフォルダ生成
  ↓
imaging   → PDF を画像に変換
  ↓
layout    → レイアウト解析（DocLayout-YOLO）
  ↓
ocr       → OCR・数式変換（Surya）
  ↓
figure    → 図形処理（画像埋め込み）
  ↓
integrate → 結合・読み順ソート・見出しレベル判定
  ↓
markdown  → 原文 Markdown 生成
  ↓
glossary  → 用語抽出（Gemma 3）→ ユーザーが用語集を編集
  ↓
translate → 翻訳（translategemma）
  ↓
evaluate  → 翻訳品質評価（Gemma 3）
```

glossary の後でユーザーが `glossary.csv` を確認・編集するのが品質向上のポイントです。

## トラブルシューティング

| 症状 | 対処 |
|:---|:---|
| `unseal` コマンドが見つからない | `setup_env.bat` を再実行 |
| Ollama 接続エラー | Ollama が起動しているか確認（タスクトレイ） |
| CUDA エラー / GPU 認識しない | `nvidia-smi` で GPU が見えるか確認 |
| VRAM 不足 | 他の GPU アプリを閉じる。ステップごとに自動解放される |
| モデルが見つからない | `setup_ollama.bat` を再実行 |

## ファイル一覧

| ファイル | 用途 | いつ使う |
|:---|:---|:---|
| `setup_all.bat` | 環境一括構築 | 初回のみ |
| `setup_env.bat` | Python 環境構築 | 初回 or Python 環境を作り直すとき |
| `setup_ollama.bat` | Ollama モデル取得 | 初回 or モデルを入れ直すとき |
| `run_pdf_vsc.bat` | PDF → init → VS Code 起動 | 毎回（PDF 翻訳時） |
| `run_images_vsc.bat` | 画像フォルダ → init → VS Code 起動 | 毎回（画像翻訳時） |
