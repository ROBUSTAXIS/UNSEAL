import re
from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock

_MATH_TAG_PATTERN = re.compile(r"<math>(.*?)</math>")


class DefaultBlock(AbstractBlock):
    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:
        text: str = self._region.get("text", "")
        if not text:
            return "", "", self._get_worning(chapter, block_id, "テキストが空"), False

        # <math>...</math> をインライン数式 $...$ に変換
        return _MATH_TAG_PATTERN.sub(r"$\1$", text), "", "", True

    def should_merge(self, regions: list[AbstractBlock]) -> bool:

        page: int = self._region.get("page_number", 0)
        if len(regions) > 0:
            first: AbstractBlock = regions[0]
            first_page: int = first._region.get("page_number", -1)
            return first.get_region_type() == "title" and page == first_page

            # first_type: AbstractBlock = regions[0].get_region_type()
            # last_type: AbstractBlock = regions[len(regions)-1].get_region_type()
            # return first_type == "title" and (last_type == "title" or last_type == "plain_text")
        return False

    def get_block_type(self) -> str:
        return "plain_text"
