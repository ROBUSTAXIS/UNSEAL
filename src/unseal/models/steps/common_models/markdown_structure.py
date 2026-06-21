from __future__ import annotations
from typing import Any


class MarkdownRegionStructure:
    id: int
    block_type: str
    block: str
    comment: str

    def __init__(
        self,
        id_data: int,
        block_type_data: str,
        block_data: str,
        comment_data: str = "",
    ) -> None:
        self.id = id_data
        self.block_type = block_type_data
        self.block = block_data
        self.comment = comment_data

    @classmethod
    def create_from_dict(cls, dic: dict[str, Any]) -> MarkdownRegionStructure:

        return MarkdownRegionStructure(
            dic.get("block_id", 0),
            dic.get("type", ""),
            dic.get("block", ""),
            dic.get("comment", ""),
        )

    def create_dictionary(self) -> dict[str, Any]:
        return {
            "block_id": self.id,
            "type": self.block_type,
            "block": self.block,
            "comment": self.comment,
        }

    def add_text(self, block_data: str, comment_data: str) -> None:
        if block_data:
            self.block += f"{block_data}\n"
        if comment_data:
            self.comment += f"{comment_data}\n"

    def add_dict(self, block_dict: dict[str, str]) -> None:
        block_data: str = block_dict.get("block", "")
        comment_data: str = block_dict.get("comment", "")
        self.add_text(block_data, comment_data)

    # @classmethod
    # def create(cls, block_dict: dict[str, str]) -> MarkdownRegionStructure | None:
    #     block_data = block_dict.get("block")
    #     comment_data = block_dict.get("comment", "")
    #     if block_data is None:
    #         return None

    #     return cls(block_data, comment_data)
