from typing import Any
from .abstract_region import AbstractRegion
from .headline_leveling import HeadlineLeveling


class TitleRegion(AbstractRegion):
    _headlineLeveling: HeadlineLeveling

    def __init__(self, layout_region: dict[str, Any]):
        super().__init__(layout_region)
        self._headlineLeveling = HeadlineLeveling()

    def bind_ocr(self, ocr_map: dict[str, Any]) -> None:

        image_relative_path: str = self.region.get("image", "")
        if image_relative_path in ocr_map:
            title: str = ocr_map[image_relative_path].get("text", "")
            self._headlineLeveling._lines = title.count("\n") + 1
            self.region["text"] = title.replace("\n", " ")

    def merge(self, feature: list[AbstractRegion]) -> None:
        return

    def create_headline_leveling_content(self, id: int) -> dict[str, Any]:
        return self._headlineLeveling.create_content(self.region, r"[a-zA-Z0-9]", id, 1)

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        self._headlineLeveling.apply(self.region, headline_level)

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
