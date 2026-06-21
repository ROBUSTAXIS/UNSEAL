import shutil
from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock
from ..common_models.step_directory_utility import get_markdown_file_name


class FigureBlock(AbstractBlock):
    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _fig_number: int

    def __init__(
        self,
        project_path: Path,
        region: dict[str, Any],
        markdown_src_directory: Path,
        fig_number: int,
    ):
        super().__init__(project_path, region)
        self._markdown_src_directory = markdown_src_directory
        self._fig_number = fig_number

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:
        image: str = self._region.get("image", "")
        if not image:
            return (
                "",
                "",
                self._get_worning(chapter, block_id, "画像パスが未設定"),
                False,
            )

        image_path: Path = self._project_path / image
        if not image_path.exists():
            return (
                "",
                "",
                self._get_worning(
                    chapter, block_id, f"画像ファイルが見つからない ({image_path})"
                ),
                False,
            )

        # コピー先: markdown/src/NN_chapter/fig_NNN.png
        chapter_dir_name: str = get_markdown_file_name(chapter)

        fig_file_name: str = f"fig_{self._fig_number:03d}{image_path.suffix}"
        dest_dir: Path = self._markdown_src_directory / chapter_dir_name
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image_path, dest_dir / fig_file_name)

        # Markdown 参照: ![](NN_chapter/fig_NNN.png)
        return f"![]({chapter_dir_name}/{fig_file_name})", "", "", True

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        return False

    def get_block_type(self) -> str:
        return self.get_region_type()
