from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock


class FootnoteBlock(AbstractBlock):
    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:
        text: str = self._region.get("text", "")
        if not text:
            return "", "", self._get_worning(chapter, block_id, "テキストが空"), False

        if "**" not in text:
            text = f"**{text}**"
        return "\n" + text, "", "", True

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        return False

    def get_block_type(self) -> str:
        return self.get_region_type().replace("_footnote", "")
