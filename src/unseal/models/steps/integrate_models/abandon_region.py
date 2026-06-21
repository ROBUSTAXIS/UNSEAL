import re
from typing import Any
from .default_region import DefaultRegion
from .headline_leveling import HeadlineLeveling


class AbandonRegion(DefaultRegion):
    _headlineLeveling: HeadlineLeveling

    def __init__(self, layout_region: dict[str, Any]):
        super().__init__(layout_region)

        self._headlineLeveling = HeadlineLeveling()

    def create_headline_leveling_content(self, id: int) -> dict[str, Any]:
        return self._headlineLeveling.create_content(self.region, r"^[A-Z0-9]", id, 5)

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        level: int = self._headlineLeveling.apply(self.region, headline_level)
        if level > 0:
            self.region["region_type"] = "title"

    def set_headline_level_information(
        self,
        page_number: int,
        latest_headline_depth: int,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> int:
        return self._headlineLeveling.set_information(
            self.region,
            page_number,
            latest_headline_depth,
            headline_level,
            warnings,
        )
