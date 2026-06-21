import shutil
from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock
from ..common_models.step_directory_utility import get_markdown_file_name


class FormulaBlock(AbstractBlock):
    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _expression_number: int

    def __init__(
        self,
        project_path: Path,
        region: dict[str, Any],
        markdown_src_directory: Path,
        expression_number: int,
    ):
        super().__init__(project_path, region)
        self._markdown_src_directory = markdown_src_directory
        self._expression_number = expression_number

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

        expression_file_name: str = (
            f"eq_{self._expression_number:03d}{image_path.suffix}"
        )
        dest_dir: Path = self._markdown_src_directory / chapter_dir_name
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image_path, dest_dir / expression_file_name)

        # Markdown 参照: ![](NN_chapter/eq_NNN.png)
        link: str = f"![]({chapter_dir_name}/{expression_file_name})"
        comment: str = self._create_comment(chapter, block_id)
        return link, comment, "", True

    def _create_comment(self, chapter: int, block_id: int) -> str:

        text: str = self._region.get("text", "")
        if not text:
            return ""

        # Surya の <math>...</math> タグを除去して中身の LaTeX だけ取り出す
        latex: str = text.replace("<math>", "").replace("</math>", "").strip()
        if not latex:
            return ""

        return f"<!-- \n$$\n{latex}\n$$ -->"

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        return False

    def get_block_type(self) -> str:
        return self.get_region_type().replace("isolate_", "")
