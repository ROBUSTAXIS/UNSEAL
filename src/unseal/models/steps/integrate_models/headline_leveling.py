import re
from typing import Any


class HeadlineLeveling:
    _headline_id: int
    _lines: int

    def __init__(self):
        self._headline_id = 0
        self._lines = 0

    def _get_max_y(self, region: dict[str, Any]) -> int:
        """bbox.lower_right.y"""
        return region.get("bbox", {}).get("lower_right", {}).get("y", 0)

    def _get_min_y(self, region: dict[str, Any]) -> int:
        """bbox.upper_left.y"""
        return region.get("bbox", {}).get("upper_left", {}).get("y", 0)

    def _get_bbox_height(self, region: dict[str, Any]) -> int:
        return self._get_max_y(region) - self._get_min_y(region)

    def create_content(
        self,
        region: dict[str, Any],
        condition: str,
        id: int,
        min_length: int,
    ) -> dict[str, Any]:
        # {"id": 1, "text": "Chapter 1 Coordinate Transformation", "text_height": 45},
        title: str = region["text"].replace(" ", "")
        if title and len(title) >= min_length and re.search(condition, region["text"]):
            self._headline_id = id
            return {
                "id": self._headline_id,
                "text": region["text"],
                "text_height": self._get_text_height(region, self._lines),
            }
        else:
            return {}

    def _get_text_height(self, region: dict[str, Any], lines: int) -> int:
        bbox_height: int = self._get_bbox_height(region)
        if lines <= 1:
            return bbox_height

        spacing_ratio: float = 0.2
        return int(bbox_height / (lines + (lines - 1) * spacing_ratio))

    def apply(self, region: dict[str, Any], headline_level: dict[int, int]) -> int:
        if self._headline_id > 0 and self._headline_id in headline_level:
            level: int = headline_level[self._headline_id]
            region["heading_level"] = level
            return level
        return 0

    def set_information(
        self,
        region: dict[str, Any],
        page_number: int,
        latest_headline_depth: int,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> int:

        current_level: int = region.get("heading_level", 0)

        if current_level > 0:
            if current_level not in headline_level:
                headline_level[current_level] = []

            headline_level[current_level].append(region.get("text", ""))

            # 見出しレベルが2段以上上がっている　かつ　直前の見出しレベルが1以上
            if current_level > latest_headline_depth + 1 and latest_headline_depth > 0:
                warnings.append(
                    f"{page_number}ページの見出しレベルが不適切です。 h{latest_headline_depth}→h{current_level}"
                )

            return current_level
        return latest_headline_depth
