import typer
from typing import Optional
from pathlib import Path
from typing import Annotated
from .commands.project_initializer import ProjectInitializer
from .commands.status_observer import StatusObserver
from .commands.step_controller import StepController

app = typer.Typer(
    help="Unseal: PDFや画像からMarkdownを生成し、任意の言語に翻訳するツール"
)


@app.command()
def init(
    # <PDF_PATH> または <IMAGE_DIR> を受け取る引数（どちらか一方で使う想定）
    pdf_path: Annotated[
        Optional[Path],
        typer.Argument(
            help="入力 PDF のパス",
            exists=True,
            file_okay=True,
            dir_okay=False,
            resolve_path=True,
        ),
    ] = None,
    # --images フラグ
    images: Annotated[
        Optional[Path],
        typer.Option(
            "--images",
            help="入力画像群のディレクトリパス",
            exists=True,
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
        ),
    ] = None,
    # -o / --output オプション
    output: Annotated[
        Optional[Path],
        typer.Option(
            "-o",
            "--output",
            help="出力先ディレクトリ。省略時は入力ファイルと同じディレクトリ。",
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
        ),
    ] = None,
    # --standalone フラグ
    standalone: Annotated[
        bool,
        typer.Option(
            "--standalone",
            help="Claude Code 連携ファイル（CLAUDE.md, .claudeignore, .claude/commands/, .claude/instructions.md）を生成しない",
        ),
    ] = False,
    # --type オプション（追加：未指定時は空文字）
    document_type: Annotated[
        str,
        typer.Option(
            "--type",
            help="ドキュメントの種類。プロンプトの最適化に使用（例: 技術資料, 学術文書, 技術レポート）。",
        ),
    ] = "",
    # --domain オプション（追加：未指定時は空文字）
    domain: Annotated[
        str,
        typer.Option(
            "--domain",
            help="専門知識のドメイン。プロンプトの最適化に使用（例: 歯車理論, 構造解析, ロボット工学）。",
        ),
    ] = "",
) -> None:
    """
    プロジェクトを初期化します。\n
    PDFファイル、または画像ディレクトリのいずれか一方を指定して開始してください。
    """
    initializer: ProjectInitializer = ProjectInitializer()
    initializer.run(pdf_path, images, output, standalone, document_type, domain)


@app.command()
def run(
    # [PROJECT_DIR]: 省略時はカレントディレクトリ
    project_dir: Annotated[
        Optional[Path],
        typer.Argument(
            help="プロジェクトディレクトリのパス。省略時はカレントディレクトリ。",
            exists=True,
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
        ),
    ] = None,
    # --step: 指定時はそのステップを実行、省略時は次の未完了ステップを実行
    step: Annotated[
        Optional[str],
        typer.Option(
            "--step",
            help="実行するステップ名。指定がない場合は次の未完了ステップを1つ実行します。",
            flag_value="AUTO",
            show_default=False,
        ),
    ] = None,
    # --to: 指定ステップまで一括実行
    to_step: Annotated[
        Optional[str],
        typer.Option(
            "--to",
            help="指定したステップまで一括実行します。警告発生時に停止します。",
            show_default=False,
        ),
    ] = None,
    # --force: warnings を無視して続行
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="--to と併用。警告が発生しても停止せず続行します。",
        ),
    ] = False,
) -> None:
    stepController: StepController = StepController()
    stepController.run(project_dir, step, to_step, force)


@app.command()
def status(
    project_dir: Optional[Path] = typer.Argument(
        None,
        help="プロジェクトディレクトリのパス。省略時はカレントディレクトリを使用します。",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
) -> None:
    """manifest.json を読み、プロジェクトの進捗を返す。"""

    observer: StatusObserver = StatusObserver()
    observer.run(project_dir)


if __name__ == "__main__":
    app()
