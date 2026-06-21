from typing import Any
from pathlib import Path
from .page_integrator import PageIntegrator
from .abstract_region import AbstractRegion
from ..common_models.step_directory_utility import get_page_pattern


class DocumentIntegrator:
    _integrated_directory: Path
    """中間データの出力先パス"""

    _layout_analysis_directory: Path
    """レイアウトータの出力先パス"""

    _ocr_directory: Path
    """OCRデータの保管パス"""

    _page_integrators: dict[int, PageIntegrator]

    def __init__(
        self,
        integrated_directory: Path,
        layout_analysis_directory: Path,
        ocr_directory: Path,
    ):
        self._integrated_directory = integrated_directory
        self._layout_analysis_directory = layout_analysis_directory
        self._ocr_directory = ocr_directory
        self._page_integrators = {}

    def read_previous_step_info(self) -> None:
        PAGE_PATTERN = get_page_pattern()

        for dir in self._layout_analysis_directory.iterdir():
            if not dir.is_dir():
                # ファイル名（page_001.jsonなど）がパターンに一致するか
                if PAGE_PATTERN.match(dir.name):
                    page: PageIntegrator = PageIntegrator(
                        self._integrated_directory, dir, self._ocr_directory
                    )

                    page_number: int = page.read_previous_step_info()

                    if page_number > 0 and page_number not in self._page_integrators:
                        page.create_integrated()
                        self._page_integrators[page_number] = page

    def rebuild(self) -> None:

        self._page_integrators = dict(sorted(self._page_integrators.items()))

        for page_integrator in self._page_integrators.values():
            page_integrator.sort_bbox()
            page_integrator.merge()
            page_integrator.sort_bbox()

    def merge_cross_page_sentences(self) -> None:

        last_integrator: PageIntegrator | None = None
        for page, current_integrator in self._page_integrators.items():
            if last_integrator is not None:
                last_end: AbstractRegion = last_integrator.end_region(["abandon"])
                current_top: AbstractRegion = current_integrator.top_region(
                    ["abandon"]
                )

                last_region_type: str = last_end.region.get("region_type", "")
                current_region_type: str = current_top.region.get("region_type", "")

                connect: bool = False
                if (
                    last_region_type == "plain_text"
                    and current_region_type == "plain_text"
                ):
                    last_text: str = last_end.region.get("text", "")
                    current_text: str = current_top.region.get("text", "")
                    connect = self._is_sentence_fragment(last_text, current_text)

                if connect:
                    current_integrator.remove_integrated(current_top)
                    last_end.region["text"] += f" {current_text}"

            last_integrator = current_integrator

    def _is_sentence_fragment(self, last_text: str, current_text: str) -> bool:
        """前ページ末尾と次ページ先頭がページまたぎの文断片かどうかを判定する。

        条件:
        - 前ブロック末尾が文末記号（.!?:;）で終わらない
        - 次ブロックが小文字始まり
        """
        if not last_text or not current_text:
            return False

        last_char: str = last_text.rstrip()[-1]
        first_char: str = current_text.lstrip()[0]

        sentence_end: bool = last_char in ".!?:;"
        starts_lower: bool = first_char.islower()

        return not sentence_end and starts_lower

    def create_headline_leveling_content(self) -> dict[str, Any]:
        document_content: list[dict[str, Any]] = []

        for page_number, page_integrator in self._page_integrators.items():
            page_content: list[dict[str, Any]] = (
                page_integrator.create_headline_leveling_content(
                    len(document_content) + 1
                )
            )

            if len(page_content) > 0:
                document_content.extend(page_content)
        return {"inputs": document_content}

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        for page_integrator in self._page_integrators.values():
            page_integrator.apply_heading_levels(headline_level)

    def create_output_file(self) -> None:
        self._integrated_directory.mkdir(parents=True, exist_ok=True)
        for page_number, page_integrator in self._page_integrators.items():
            page_integrator.save_output_file(page_number)

    def get_merged_count(self) -> int:
        merged_count: int = 0
        for page_integrator in self._page_integrators.values():
            merged_count += page_integrator.merged_count
        return merged_count

    def get_total_regions_before(self) -> int:
        total: int = 0
        for page_integrator in self._page_integrators.values():
            total += page_integrator.get_total_regions_before()
        return total

    def get_total_regions_after(self) -> int:
        total: int = 0
        for page_integrator in self._page_integrators.values():
            total += page_integrator.get_total_regions_after()
        return total

    def set_headline_level_information(
        self,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> None:
        current_level: int = 0
        for page_number, page_integrator in self._page_integrators.items():
            current_level = page_integrator.set_headline_level_information(
                page_number, current_level, headline_level, warnings
            )
