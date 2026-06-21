import typer
from typing import Optional
from pathlib import Path
from .base_initializer import AbstractInitializer
from .pdf_initializer import PDFModeInitializer
from .image_initializer import ImageModeInitializer


class InitializerFactory:
    @classmethod
    def _validate_pdf_path(cls, path: Path) -> bool:
        """
        PDFとしての妥当性をチェック

        Args:
            path (Path): PDFファイルのパス。

        Returns:
            bool: 成功した場合はTrue、失敗した場合はFalse。
        """

        if not path.exists():  # 存在チェック
            typer.secho(f"❌ Error: {path} が見つかりません。", fg="red", err=True)
            return False

        if path.suffix.lower() != ".pdf":  # 拡張子のチェック
            typer.secho(
                f"❌ Error: {path.name} はPDFではありません。", fg="red", err=True
            )
            return False

        return True

    @classmethod
    def _validate_images_path(cls, path: Path) -> bool:
        """
        画像が格納されているディレクトリとしての妥当性をチェック

        Args:
            path (Path): 画像ディレクトリのパス。

        Returns:
            bool: 成功した場合はTrue、失敗した場合はFalse。
        """

        if not path.exists():  # 存在チェック
            typer.secho(f"Error: {path} が見つかりません。", fg="red", err=True)
            return False

        if not path.is_dir():
            typer.secho(
                f"Error: {path} はディレクトリではありません。", fg="red", err=True
            )
            return False

        return True

    @classmethod
    def create_initializer(
        cls,
        pdf_path: Optional[Path],
        images: Optional[Path],
        output: Optional[Path],
        standalone: bool,
    ) -> AbstractInitializer:
        # 両方ある、または両方ない場合はエラー
        # | code | 意味 |
        # | 0 | 成功（warnings ありの場合を含む） |
        # | 1 | 実行エラー（モデルエラー、ファイル I/O エラー、中断等） |
        # | 2 | 引数エラー（不正なオプション、存在しないパス等） |

        # pdf_pathとimagesが入力されている　もしくは
        # pdf_pathとimagesが両方入力されていなけば　エラーにする
        if bool(pdf_path) == bool(images):
            typer.secho(
                "Error: PDFパスか --images のどちらか一方を指定してください。",
                fg="red",
                err=True,
            )
            raise typer.Exit(2)

        initializer: AbstractInitializer
        # PDFモードかの確認
        if pdf_path:
            if not cls._validate_pdf_path(pdf_path):
                raise typer.Exit(2)
            initializer = PDFModeInitializer(pdf_path, output, standalone)

        # 画像モードかの確認
        elif images:
            if not cls._validate_images_path(images):
                raise typer.Exit(2)
            initializer = ImageModeInitializer(images, output, standalone)

        if not initializer._validate_project_path():
            typer.secho(
                "Error: 出力先が入力ディレクトリと同じです。-o で出力先を指定してください。",
                fg="red",
                err=True,
            )
            raise typer.Exit(2)

        manifest: Path = initializer.get_manifest_file_path()
        if manifest.exists():
            typer.secho(
                "Error: manifest.jsonが存在します。-o で異なる出力先を指定してください。",
                fg="red",
                err=True,
            )
            raise typer.Exit(2)

        return initializer
