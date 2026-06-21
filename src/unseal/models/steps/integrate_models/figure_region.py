from typing import Any
from .abstract_region import AbstractRegion


class FigureRegion(AbstractRegion):
    def __init__(self, layout_region: dict[str, Any]):
        super().__init__(layout_region)

    def bind_ocr(self, ocr_map: dict[str, Any]) -> None:
        return

    def merge(self, feature: list[AbstractRegion]) -> None:
        return

    def create_headline_leveling_content(self, id: int) -> dict[str, Any]:
        return {}

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        return

    def set_headline_level_information(
        self,
        page_number: int,
        latest_headline_depth: int,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> int:
        return latest_headline_depth
