from __future__ import annotations
from pathlib import Path
from typing import Any
from abc import ABC, abstractmethod


class AbstractBlock(ABC):
    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _region: dict[str, Any]

    def __init__(self, project_path: Path, region: dict[str, Any]):
        self._project_path = project_path
        self._region = region

    @abstractmethod
    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:
        pass

    def get_region_type(self) -> str:
        return self._region.get("region_type", "")

    def hidden(self) -> bool:
        return False

    @abstractmethod
    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        pass

    @abstractmethod
    def get_block_type(self) -> str:
        pass

    def _get_worning(self, chapter: int, block_id: int, message: str) -> str:
        return (
            f"[chapter:{chapter} block:{block_id}] {self.get_region_type()}: {message}"
        )
