import fitz  # PyMuPDF
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName
from ..ollama_client import OllamaClient


class ImagingStep(AbstractStep):
    _image_source_directory: Path
    """中間データの出力先パス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.IMAGING)

        self._image_source_directory = project_dir / DirectoryName.IMAGE_SOURCE

    def executable(self, manifest: dict[str, Any]) -> bool:
        file_name: str | None = manifest.get("source", None)

        if file_name is not None:
            file_path: Path = self._project_path / file_name
            return file_path.exists() and file_path.suffix.lower() == ".pdf"

        return False

    def _get_cleanup_path(self) -> list[Path]:
        return [self._image_source_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:

        image_sizes: list[str] = []

        self.report["summary"] = "PDFファイルの画像化処理を開始。"

        pdf_path: Path = self._project_path / manifest["source"]

        # 倍率の計算（72DPIが基準）
        dpi = self._get_target_setting("dpi")
        zoom = dpi / 72
        matrix = fitz.Matrix(zoom, zoom)

        page_start = self._get_target_setting("page_start")  # 1始まり or null
        page_end = self._get_target_setting("page_end")  # 1始まり(含む) or null

        self._image_source_directory.mkdir(parents=True, exist_ok=True)

        with fitz.open(pdf_path) as doc:
            total_page_count = len(doc)

            page_digit = len(str(total_page_count))  # ページの桁数

            start_index = (page_start - 1) if page_start is not None else 0
            end_index = page_end if page_end is not None else total_page_count

            total_target = end_index - start_index

            page_count: int = 0
            self.step_result_manifest["summary"]["total_pages"] = 0
            self.step_result_manifest["summary"]["image_sizes"] = image_sizes
            self.report["total_pages"] = self.step_result_manifest["summary"][
                "total_pages"
            ]
            self.report["image_sizes"] = self.step_result_manifest["summary"][
                "image_sizes"
            ]

            for page in doc[start_index:end_index]:
                page_count += 1
                self._progress_page(total_target, page_count, False)

                # ページを選択
                pix = page.get_pixmap(matrix=matrix)

                # PNGとして保存
                current_page_number = start_index + page_count  # ページ番号
                output_filename: Path = (
                    self._image_source_directory
                    / f"page_{current_page_number:0{page_digit}d}.png"
                )
                pix.save(output_filename)

                size_str: str = f"w:{pix.width} , h:{pix.height}"
                if size_str not in image_sizes:
                    image_sizes.append(size_str)

                self.step_result_manifest["summary"]["total_pages"] = page_count
                self.step_result_manifest["summary"]["image_sizes"] = image_sizes

                self.report["total_pages"] = self.step_result_manifest["summary"][
                    "total_pages"
                ]
                self.report["image_sizes"] = self.step_result_manifest["summary"][
                    "image_sizes"
                ]
                self.report["summary"] = (
                    f"PDFファイルの画像化中。開始ページ:{start_index + 1} 終了ページ:{start_index + page_count} 総ページ数:{page_count}"
                )

        self._progress_page(total_target, page_count, True)

        if page_count == 0:
            raise ValueError(
                f"処理対象のページがありません（page_start={page_start}, page_end={page_end}, total={total_page_count}）"
            )

        self.step_result_manifest["summary"]["total_pages"] = page_count
        self.step_result_manifest["summary"]["image_sizes"] = image_sizes
        self._set_finish_report(start_index, end_index, image_sizes)

    def _set_finish_report(
        self, start_index: int, end_index: int, image_sizes: list[str]
    ) -> None:
        page_count: int = end_index - start_index
        self.report["total_pages"] = page_count
        self.report["image_sizes"] = image_sizes
        self.report["summary"] = (
            f"PDFファイルの画像化が完了。開始ページ:{start_index + 1} 終了ページ:{end_index} 総ページ数:{page_count}"
        )
        next_step: StepName | None = self._get_next_step()
        if next_step is not None:
            self.report["next_step"] = next_step
            self.report["next_action"] = f"unseal run --step {next_step}"

    def add_settings_changes(
        self,
        append_func: Callable[
            [str, str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        append_file_change_func: Callable[
            [str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        changes: list[dict[str, Any]],
    ) -> None:

        s_key: str = "steps.imaging"
        append_func("settings", f"{s_key}.dpi", new_file, old_file, changes)
        append_func("settings", f"{s_key}.page_start", new_file, old_file, changes)
        append_func("settings", f"{s_key}.page_end", new_file, old_file, changes)
