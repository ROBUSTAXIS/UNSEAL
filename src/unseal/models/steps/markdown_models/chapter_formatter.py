from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock
from .default_block import DefaultBlock
from .figure_block import FigureBlock
from .formula_block import FormulaBlock
from .hidden_block import HiddenBlock
from .table_block import TableBlock
from .title_block import TitleBlock
from .caption_block import CaptionBlock
from .footnote_block import FootnoteBlock
from ..common_models.step_directory_utility import get_markdown_file_name
from ...json_io import save_list_path
from .block_id_manager import BlockIDManager
from ...user_info import get_markdown_header


class ChapterFormatter:
    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _integrated_directory: Path
    """integratedの中間データ保管パス"""

    _regions: list[AbstractBlock]

    _expression_count: int
    _fig_count: int
    _table_count: int

    _block_id_manager: BlockIDManager

    total_characters: int

    def __init__(
        self,
        project_path: Path,
        markdown_src_directory: Path,
        integrated_directory: Path,
    ):
        self._project_path = project_path
        self._markdown_src_directory = markdown_src_directory
        self._integrated_directory = integrated_directory
        self._regions = []
        self._expression_count = 0
        self._fig_count = 0
        self._table_count = 0
        self._block_id_manager = BlockIDManager()
        self.total_characters = 0

    def append_region(self, region: dict[str, Any]) -> None:
        region_type: str = region.get("region_type", "")

        if region_type == "title":
            self._regions.append(TitleBlock(self._project_path, region))
        elif region_type == "table":
            self._table_count += 1
            self._regions.append(
                TableBlock(
                    self._project_path,
                    region,
                    self._markdown_src_directory,
                    self._table_count,
                )
            )
        elif region_type == "figure":
            self._fig_count += 1
            self._regions.append(
                FigureBlock(
                    self._project_path,
                    region,
                    self._markdown_src_directory,
                    self._fig_count,
                )
            )
        elif region_type == "isolate_formula":
            self._expression_count += 1
            self._regions.append(
                FormulaBlock(
                    self._project_path,
                    region,
                    self._markdown_src_directory,
                    self._expression_count,
                )
            )
        elif region_type == "abandon":
            self._regions.append(HiddenBlock(self._project_path, region))
        elif "_caption" in region_type:
            self._regions.append(CaptionBlock(self._project_path, region))
        elif "_footnote" in region_type:
            self._regions.append(FootnoteBlock(self._project_path, region))
        else:
            self._regions.append(DefaultBlock(self._project_path, region))

    def create_blocks(self) -> None:
        self._block_id_manager.create_blocks(self._regions)

    def save_markdown(self, chapter_number) -> None:
        file_name: str = get_markdown_file_name(chapter_number)
        file: str = f"{file_name}.md"
        target_path: Path = self._markdown_src_directory / file

        markdown_header = get_markdown_header(self._project_path)
        # current_lines: int = markdown_header.count("\n")
        markdown: str = self._block_id_manager.get_markdown(chapter_number)

        target_path.parent.mkdir(parents=True, exist_ok=True)
        self.total_characters = len(markdown)

        target_path.write_text(markdown_header + markdown, encoding="utf-8")

    def save_block_id(self, chapter_number) -> None:
        file_name: str = get_markdown_file_name(chapter_number)
        file: str = f"{file_name}.blocks.json"
        target_path: Path = self._markdown_src_directory / file

        blocks: list[dict[str, Any]] = self._block_id_manager.get_block_id()

        save_list_path(target_path, blocks)

    def figures_embedded(self) -> int:
        return self._block_id_manager.figures_embedded()

    def tables_generated(self) -> int:
        return self._block_id_manager.tables_generated()

    def formulas_embedded(self) -> int:
        return self._block_id_manager.formulas_embedded()

    def get_wornings(self) -> list[str]:
        return self._block_id_manager.wornings
