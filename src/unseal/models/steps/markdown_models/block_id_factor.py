from typing import Any
from .abstract_block import AbstractBlock
from ..common_models.markdown_structure import MarkdownRegionStructure


class BlockIDFactor:
    _regions: list[AbstractBlock]

    _id: int

    _structure: MarkdownRegionStructure | None

    # block_tag_lines: int
    # text_start_lines: int
    # text_end_lines: int
    # comment_start_lines: int
    # comment_end_lines: int

    _block_type: str

    _generated_regions: list[AbstractBlock]

    def __init__(self, id: int):
        self._regions = []
        self._id = id

        self._structure = None

        self._block_type = ""
        self._generated_regions = []

    def should_merge(self, region: AbstractBlock) -> bool:
        if not self._regions:
            return True

        return region.should_merge(self._regions)

    def merge(self, region: AbstractBlock) -> None:
        if len(self._regions) == 0:
            self._block_type = region.get_block_type()

        self._regions.append(region)

    def get_markdown(self, chapter_number: int) -> tuple[str, list[str], bool]:

        wornings: list[str] = []
        self._generated_regions.clear()
        generated: bool = True
        new_line = "\n"
        markdown: str = ""

        if len(self._regions) > 0:
            markdown = f"<!-- block:{self._id} -->{new_line}"

            for region in self._regions:
                block: str
                comment: str
                worning: str
                block, comment, worning, generated = region.create_markdown(
                    chapter_number, self._id
                )
                if self._structure is None:
                    self._structure = MarkdownRegionStructure(
                        self._id, self._block_type, block, comment
                    )
                else:
                    self._structure.add_text(block, comment)
                if block:
                    if not comment:
                        markdown += f"{block}{new_line}"
                    else:
                        markdown += f"{block}{new_line}{comment}{new_line}"
                if worning:
                    wornings.append(worning)
                if generated:
                    self._generated_regions.append(region)

            markdown += new_line

        return markdown, wornings, (len(self._generated_regions) > 0)

    def get_block_id(self) -> dict[str, Any]:
        if self._structure is None:
            return {}
        else:
            return self._structure.create_dictionary()

    def contain_generated_region_type(self, region_type: str) -> bool:
        for region in self._generated_regions:
            if region.get_region_type() == region_type:
                return True
        return False
