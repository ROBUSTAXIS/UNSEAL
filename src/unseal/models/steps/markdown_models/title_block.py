from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock


class TitleBlock(AbstractBlock):
    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:

        text: str = self._region.get("text", "")
        heading_level: int = self._region.get("heading_level", 0)

        formatted_text: str = ""
        worning: str = ""
        generated: bool = True

        if not text:
            worning = self._get_worning(chapter, block_id, "テキストが空")
            generated = False

        elif heading_level < 0:
            clean_text: str = text.replace("**", "")
            formatted_text = f"**{clean_text}**"

            worning = self._get_worning(
                chapter,
                block_id,
                f"不正な見出しレベル (heading_level={heading_level}) — テキスト: {text}",
            )
        elif heading_level == 0:
            formatted_text = f"**{text}**"
        else:
            formatted_text = f"{'#' * heading_level} {text}"

        return formatted_text, "", worning, generated

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        for region in regions:
            if region.get_region_type() != "title":
                return False
        return True

    def get_block_type(self) -> str:
        return self.get_region_type()
