import typer
import shutil
import fitz  # PyMuPDF
from typing import Optional
from pathlib import Path
from ..enums import InputType, StepStatus
from typing import Any
from .base_initializer import AbstractInitializer


class PDFModeInitializer(AbstractInitializer):
    def __init__(self, target: Path, output: Optional[Path], standalone: bool):
        super().__init__(target, output, standalone, InputType.PDF)

    def _validate_project_path(self) -> bool:
        return True

    def copy_target_files(self) -> int:

        # コピー先のファイルパスを作る (project_path / 元のファイル名)
        destination: Path = self.project_path / self._target.name

        try:
            # コピー実行（上書き）
            shutil.copy2(self._target, destination)
        except Exception as e:
            typer.secho(f"❌ PDF copy failed: {e}", fg="red", err=True)
            raise typer.Exit(1)

        pages: int = 0
        with fitz.open(destination) as doc:
            pages = doc.page_count
        return pages

    def _get_imaging_status(self, src_pages: int, completed_at: str) -> dict[str, Any]:
        return {"status": StepStatus.PENDING, "summary": None}

    def _get_report_target_key(self) -> str:
        return "input_pdf"

    def _get_report_next_step(self) -> str:
        return "imaging"
