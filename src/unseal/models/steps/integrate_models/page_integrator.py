import re
from typing import Any
from pathlib import Path
from ...json_io import load_json_path, save_json_path
from .abstract_region import AbstractRegion
from .figure_region import FigureRegion
from .table_region import TableRegion
from .title_region import TitleRegion
from .default_region import DefaultRegion
from .abandon_region import AbandonRegion
from collections import defaultdict

_FIGURE_CAPTION_PATTERN = re.compile(r"(?i)^fig(?:ure)?\.?\s*\d+")
_TABLE_CAPTION_PATTERN = re.compile(r"(?i)^table\.?\s*\d+")


class PageIntegrator:
    _integrated_path: Path
    """中間データの出力先パス"""

    _layout_analysis_path: Path
    """レイアウトータの出力先パス"""

    _ocr_path: Path
    """OCRデータの保管パス"""

    _integrate_region_sauce: dict[str, Any]

    _ocr_result: dict[str, Any]

    _integrated: list[AbstractRegion]

    merged_count: int
    """マージされた重複の数"""

    def __init__(
        self,
        integrated_directory: Path,
        layout_analysis_path: Path,
        ocr_directory: Path,
    ):

        self._integrated_path = (
            integrated_directory / f"{layout_analysis_path.stem}.json"
        )
        self._layout_analysis_path = layout_analysis_path
        self._ocr_path = ocr_directory / f"{layout_analysis_path.stem}.json"

        self._integrate_region_sauce = {}
        self._ocr_result = {}
        self.merged_count = 0

        self._integrated = []

    def read_previous_step_info(self) -> int:
        page_number: int = -1
        layout_analysis: dict[str, Any] | None = load_json_path(
            self._layout_analysis_path
        )

        if layout_analysis is not None:
            self._integrate_region_sauce = layout_analysis
            p_num = self._integrate_region_sauce.get("page_number", 0)
            ocr_result: dict[str, Any] | None = load_json_path(self._ocr_path)
            if ocr_result is not None and ocr_result.get("page_number", 0) == p_num:
                self._ocr_result = ocr_result
                page_number = p_num

        return page_number

    def create_integrated(self) -> None:
        self._integrated = []

        layout_regions: list[dict[str, Any]] = self._integrate_region_sauce.get(
            "regions", []
        )
        ocr_results: list[dict[str, Any]] = self._ocr_result.get("results", [])

        ocr_map = {r["image"]: r for r in ocr_results}

        for region in layout_regions:
            region_type: str = region.get("region_type", "")

            # Fig/Table キャプションの誤分類を補正
            if region_type in ("title", "plain_text"):
                image_path: str = region.get("image", "")
                if image_path in ocr_map:
                    text: str = ocr_map[image_path].get("text", "")
                    if _FIGURE_CAPTION_PATTERN.match(text):
                        region["region_type"] = "figure_caption"
                        region_type = "figure_caption"
                    elif _TABLE_CAPTION_PATTERN.match(text):
                        region["region_type"] = "table_caption"
                        region_type = "table_caption"

            region_data: AbstractRegion
            if region_type == "figure":
                region_data = FigureRegion(region)
            elif region_type == "table":
                region_data = TableRegion(region)
            elif region_type == "title":
                region_data = TitleRegion(region)
            elif region_type == "abandon":
                region_data = AbandonRegion(region)
            else:
                region_data = DefaultRegion(region)

            region_data.bind_ocr(ocr_map)
            self._integrated.append(region_data)

    def remove_integrated_at(self, index: int) -> None:
        if -len(self._integrated) <= index < len(self._integrated):
            del self._integrated[index]

    def remove_integrated(self, target: AbstractRegion) -> None:
        self._integrated = [r for r in self._integrated if r is not target]

    def top_region(self, skip_type: list[str]) -> AbstractRegion:
        for integrated in self._integrated:
            region_type: str = integrated.region.get("region_type", "")
            if region_type not in skip_type:
                return integrated

        return self._integrated[0]

    def end_region(self, skip_type: list[str]) -> AbstractRegion:
        for integrated in reversed(self._integrated):
            region_type: str = integrated.region.get("region_type", "")
            if region_type not in skip_type:
                return integrated

        return self._integrated[-1]

    def sort_bbox(self) -> None:
        self._integrated.sort()

    def merge(self) -> None:
        plain_text_region: list[AbstractRegion] = []
        for reg in self._integrated:
            if reg.region.get("region_type", "") == "plain_text":
                plain_text_region.append(reg)

        # 初期化：各リージョンが自分自身のグループを指すようにする
        parent: dict[int, int] = {i: i for i in range(len(plain_text_region))}

        # 全ペアをチェックして、重なっていたらUnion
        n = len(plain_text_region)
        for i in range(n):
            for j in range(i + 1, n):
                if plain_text_region[i].overlap(plain_text_region[j]):
                    _union(parent, i, j)

        # 連結成分（グループ）ごとにまとめる
        groups: defaultdict[int, list[AbstractRegion]] = defaultdict(list)
        for i in range(n):
            root: int = _find(parent, i)
            groups[root].append(plain_text_region[i])

        for group in groups.values():
            if len(group) > 1:
                group.sort()
                top_part: AbstractRegion = group[0]
                # top_part (0番目) 以外のリストを取得
                other_parts: list[AbstractRegion] = group[1:]

                top_part.merge(other_parts)

                for part in other_parts:
                    self._integrated.remove(part)

                self.merged_count += len(other_parts)

    def create_headline_leveling_content(self, id: int) -> list[dict[str, Any]]:
        page_content: list[dict[str, Any]] = []
        for region in self._integrated:
            content: dict[str, Any] = region.create_headline_leveling_content(
                id + len(page_content)
            )
            if content:
                page_content.append(content)
        return page_content

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        for region in self._integrated:
            region.apply_heading_levels(headline_level)

    def save_output_file(self, page_number: int) -> None:
        regions: list[dict[str, Any]] = []

        for node in self._integrated:
            regions.append(node.region)

        result: dict[str, Any] = {"page_number": page_number, "regions": regions}

        save_json_path(self._integrated_path, result)

    def get_total_regions_before(self) -> int:

        layout_regions: list[dict[str, Any]] = self._integrate_region_sauce.get(
            "regions", []
        )

        return len(layout_regions)

    def get_total_regions_after(self) -> int:
        return len(self._integrated)

    def set_headline_level_information(
        self,
        page_number: int,
        latest_headline_depth: int,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> int:

        current_level: int = latest_headline_depth

        for reg in self._integrated:
            current_level = reg.set_headline_level_information(
                page_number, current_level, headline_level, warnings
            )
        return current_level


def _find(parent: dict[int, int], i: int) -> int:
    if parent[i] == i:
        return i
    parent[i] = _find(parent, parent[i])  # 経路圧縮
    return parent[i]


def _union(parent: dict[int, int], i: int, j: int) -> None:
    root_i: int = _find(parent, i)
    root_j: int = _find(parent, j)
    if root_i != root_j:
        parent[root_i] = root_j
