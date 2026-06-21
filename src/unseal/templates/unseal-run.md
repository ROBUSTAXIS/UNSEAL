UNSEAL パイプラインを実行します。

## CLI コマンド

unseal run --step           # 次の未完了ステップを自動で1つ実行
unseal run --step <STEP>    # 指定ステップを実行
unseal run --to <STEP>      # 指定ステップまで一括実行（warnings で停止）
unseal run --to <STEP> --force  # warnings を無視して続行
unseal status               # 進捗確認

## ステップ一覧

imaging → layout → ocr → figure → integrate → markdown → glossary → translate → evaluate

## 実行手順

1. `unseal status` で現在の進捗を確認し、ユーザーに報告する
2. `unseal run --step` を `run_in_background` で実行する（次の未完了ステップが自動で選ばれる）
3. 完了通知を受け取ったら stdout の JSON を確認し、summary をユーザーに報告する
4. warnings があればユーザーに報告する
5. glossary ステップ後は `glossary.csv` をユーザーに提示し、編集・確認を待ってから translate に進む
6. エラーが発生した場合はユーザーに報告し、対処を相談する

## 中断

ユーザーが中断を求めたら、バックグラウンドプロセスを停止する。

## 注意
`unseal run` は処理に数十分〜数時間かかるため、必ず `run_in_background` で実行すること。
