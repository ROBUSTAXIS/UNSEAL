import difflib
from typing import Any
from .abstract_region import AbstractRegion
from .headline_leveling import HeadlineLeveling

# plain_text から見出しを検出するパターン
# "1. ", "1.1 ", "Chapter 1", "Section 2", "Appendix A" 等
_HEADING_PREFIX = (
    r"^(\d{1,2}\.(\d{1,2}\.)*\s+[A-Z]"  # "1. Direct...", "1.1 Systems..."
    r"|\d{1,2}\s+[A-Z]"  # "4 Direct..." (ドットなし)
    r"|Chapter\s+\d+"
    r"|Section\s+\d+"
    r"|Appendix\s+[A-Z]"
    r")"
)


class DefaultRegion(AbstractRegion):
    _headlineLeveling: HeadlineLeveling | None

    def __init__(self, layout_region: dict[str, Any]):
        super().__init__(layout_region)
        self._headlineLeveling = None

    def bind_ocr(self, ocr_map: dict[str, Any]) -> None:

        image_relative_path: str = self.region.get("image", "")
        if image_relative_path in ocr_map:
            self.region["text"] = ocr_map[image_relative_path].get("text", "")

    def merge(self, feature: list[AbstractRegion]) -> None:

        if len(feature) > 0:
            self.region["merged_images"] = []

        for region in feature:
            self.merge_region(region)
            self.merge_text(region)

            self.region["merged_images"].append(region.region.get("image", ""))

    def _init_headline_leveling(self) -> None:
        """テキストが見出しプレフィックスを持ち改行なしなら HeadlineLeveling を生成。"""
        text: str = self.region.get("text", "").strip()
        if text and "\n" not in text:
            self._headlineLeveling = HeadlineLeveling()

    def create_headline_leveling_content(self, id: int) -> dict[str, Any]:
        if self.region["region_type"] == "plain_text":
            self._init_headline_leveling()
            if self._headlineLeveling is not None:
                return self._headlineLeveling.create_content(
                    self.region, _HEADING_PREFIX, id, 5
                )
        return {}

    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        if self._headlineLeveling is not None:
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
        if self._headlineLeveling is not None:
            return self._headlineLeveling.set_information(
                self.region,
                page_number,
                latest_headline_depth,
                headline_level,
                warnings,
            )
        return latest_headline_depth

    def merge_text(self, other: AbstractRegion):
        text1: str = self.region["text"]
        text2: str = other.region["text"]
        s = difflib.SequenceMatcher(None, text1, text2)

        if s.ratio() > 0.9:
            self.region["text"] = text1 if len(text1) >= len(text2) else text2
            return

        # 最長の共通部分を取得
        match = s.find_longest_match(0, len(text1), 0, len(text2))

        # 共通部分が末尾と先頭で重なっているか確認
        if match.a + match.size == len(text1) and match.b == 0:
            self.region["text"] = text1 + text2[match.size :]
        else:
            # 重なりがなければ普通に結合（またはスペースを挟む）
            self.region["text"] = text1 + "\n" + text2

    def merge_region(self, other: AbstractRegion) -> None:
        if other._get_min_x() < self._get_min_x():
            self._set_min_x(other._get_min_x())
        if self._get_max_x() < other._get_max_x():
            self._set_max_x(other._get_max_x())
        if other._get_min_y() < self._get_min_y():
            self._set_min_y(other._get_min_y())
        if self._get_max_y() < other._get_max_y():
            self._set_max_y(other._get_max_y())
