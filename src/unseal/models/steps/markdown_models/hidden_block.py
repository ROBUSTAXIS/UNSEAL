from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock


class HiddenBlock(AbstractBlock):
    _MIN_OUTPUT_LENGTH: int = 20

    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:
        text: str = self._region.get("text", "")
        if len(text.strip()) >= self._MIN_OUTPUT_LENGTH:
            quoted: str = "> " + text.replace("\n", "\n> ")
            return quoted, "", "", True
        return "", "", "", False

    def hidden(self) -> bool:
        text: str = self._region.get("text", "")
        return len(text.strip()) < self._MIN_OUTPUT_LENGTH

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        return False

    def get_block_type(self) -> str:
        return "plain_text"
