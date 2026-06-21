import typer
from typing import Optional
from pathlib import Path
from ..models.unseal_echo import echo_except_report
from ..models.initializers import (
    AbstractInitializer,
    InitializerFactory,
)
from ..models.user_info import create_user_info


class ProjectInitializer:
    """
    unsealプロジェクトの初期化（ディレクトリ作成、設定ファイル生成）を担当するクラス。\n
    runメソッドに渡されたパスに対してディレクトリ作成や設定ファイルの生成を直接実行します。
    """

    def run(
        self,
        pdf_path: Optional[Path],
        images: Optional[Path],
        output: Optional[Path],
        standalone: bool,
        document_type: str,
        domain: str,
    ) -> None:
        """
        プロジェクトの初期化を実行する

        Args:
            pdf_path (Optional[Path]): 入力となるPDFファイルのパス。
            images (Optional[Path]): 画像ディレクトリのパス（--imagesオプション）。
            output (Optional[Path]): プロジェクトの作成先。指定がない場合はpdf_path又はimagesの親。
            standalone (bool): claudeを使用しない場合ののフラグ。
        """

        initializer: AbstractInitializer = InitializerFactory.create_initializer(
            pdf_path, images, output, standalone
        )

        try:
            # 1.プロジェクトディレクトリを作成（`{ドキュメント名}/`）
            initializer.create_project_directory()

            # 2. 入力 ファイル をコピー
            pages: int = initializer.copy_target_files()

            # 3. `manifest.json` を生成
            initializer.create_manifest_file(pages)

            # 4. `settings.json` を生成）
            initializer.create_setting_file(document_type, domain)

            # 5. `prompts/` にデフォルトのプロンプトテンプレートを生成
            initializer.copy_prompts_templates()

            if not initializer._standalone:
                # 6. `.claudeignore` を生成（中間データの API 送信を防止）
                initializer.copy_claudeignore()

                # 7. `CLAUDE.md`（ワークフロー定義）を生成
                initializer.create_CLAUDE_md(pages)

                # 8. `.claude/commands/unseal-run.md`,`.claude/commands/unseal-status.md`（スラッシュコマンド）を生成
                initializer.copy_command_files()

                # 9. `.claude/instructions.md`（ファイル書き換え制限 + チューニングガイドライン）を生成
                initializer.copy_instructions_md()

            # `--standalone` 指定時、6〜9 をスキップ

            user, display_name = create_user_info(initializer.project_path)

            # --- 実行ログ ---
            initializer.echo_report(pages)

            typer.echo(f"Registered metadata owner: {display_name} ({user})")

        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            echo_except_report(e, "プロジェクトの初期化に失敗しました。")

