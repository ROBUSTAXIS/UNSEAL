from pathlib import Path
from typing import Any
from ..common_models.step_directory_utility import get_page_pattern
from ...json_io import load_json_path
from .chapter_formatter import ChapterFormatter


class DocumentFormatter:
    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _integrated_directory: Path
    """integratedの中間データ保管パス"""

    _chapter_formatters: dict[int, ChapterFormatter]

    _generated: dict[int, ChapterFormatter]

    def __init__(
        self,
        project_path: Path,
        markdown_src_directory: Path,
        integrated_directory: Path,
    ):
        self._project_path = project_path
        self._markdown_src_directory = markdown_src_directory
        self._integrated_directory = integrated_directory
        self._chapter_formatters = {}
        self._generated = {}

    def read_previous_step_info(self) -> None:
        integrators: dict[int, list[dict[str, Any]]] = self._create_integrators()

        chapter: int = 0

        for page_regions in integrators.values():
            for region in page_regions:
                target_chapter: ChapterFormatter | None = None
                if region.get("region_type") != "title":
                    # titleじゃなかったら、chapterは継続する
                    target_chapter = self._chapter_formatters.get(chapter, None)
                else:
                    heading_level: int = region.get("heading_level", 0)
                    if heading_level == 1:
                        # titleのheading_level=1 ならchapterを更新する
                        chapter += 1

                    target_chapter = self._chapter_formatters.get(chapter, None)

                if target_chapter is None:
                    target_chapter = ChapterFormatter(
                        self._project_path,
                        self._markdown_src_directory,
                        self._integrated_directory,
                    )
                    self._chapter_formatters[chapter] = target_chapter

                target_chapter.append_region(region)

    def _create_integrators(self) -> dict[int, list[dict[str, Any]]]:
        integrators: dict[int, list[dict[str, Any]]] = {}
        PAGE_PATTERN = get_page_pattern()

        for dir in self._integrated_directory.iterdir():
            if PAGE_PATTERN.match(dir.name):
                page_json: dict[str, Any] | None = load_json_path(dir)
                if page_json is not None:
                    page_number: int = page_json.get("page_number", 0)
                    if page_number > 0:
                        integrators[page_number] = page_json.get("regions", [])

        return dict(sorted(integrators.items()))

    def create_blocks(self) -> None:
        for chapter_formatter in self._chapter_formatters.values():
            chapter_formatter.create_blocks()

    def save_file(self) -> None:
        for chapter_number, chapter_formatter in self._chapter_formatters.items():
            chapter_formatter.save_markdown(chapter_number)
            chapter_formatter.save_block_id(chapter_number)
            self._generated[chapter_number] = chapter_formatter

    def has_frontmatter(self) -> bool:
        return 0 in self._generated

    def chapters_generated(self) -> int:

        chapters: int = len(self._generated)
        if self.has_frontmatter():
            chapters -= 1
        return chapters

    def total_characters(self) -> int:
        total_characters: int = 0
        for chapter_generated in self._generated.values():
            total_characters += chapter_generated.total_characters
        return total_characters

    def figures_embedded(self) -> int:

        embedded: int = 0
        for chapter_generated in self._generated.values():
            embedded += chapter_generated.figures_embedded()

        return embedded

    def tables_generated(self) -> int:

        generated: int = 0
        for chapter_generated in self._generated.values():
            generated += chapter_generated.tables_generated()

        return generated

    def formulas_embedded(self) -> int:

        embedded: int = 0
        for chapter_generated in self._generated.values():
            embedded += chapter_generated.formulas_embedded()

        return embedded

    def get_wornings(self) -> list[str]:
        wornings: list[str] = []
        for chapter_number, chapter_formatter in self._chapter_formatters.items():
            worning: list[str] = chapter_formatter.get_wornings()
            if len(worning) > 0:
                wornings.extend(worning)
        return wornings
