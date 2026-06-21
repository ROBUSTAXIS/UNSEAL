from typing import Any
from .block_id_factor import BlockIDFactor
from .abstract_block import AbstractBlock


class BlockIDManager:
    _blocks: list[BlockIDFactor]

    wornings: list[str]
    _generated_blocks: list[BlockIDFactor]

    def __init__(self):
        self._blocks = []
        self.wornings = []
        self._generated_blocks = []

    def create_blocks(self, regions: list[AbstractBlock]) -> None:
        current_block_id: BlockIDFactor = BlockIDFactor(len(self._blocks) + 1)
        # self._blocks.append(current_block_id)
        for region in regions:
            if not region.hidden():
                if current_block_id not in self._blocks:
                    self._blocks.append(current_block_id)

                if not current_block_id.should_merge(region):
                    current_block_id = BlockIDFactor(len(self._blocks) + 1)
                    self._blocks.append(current_block_id)

                current_block_id.merge(region)

    def get_markdown(self, chapter_number: int) -> str:
        markdown: str = ""

        self.wornings.clear()
        self._generated_blocks.clear()

        for block in self._blocks:
            block_data: str
            wornings: list[str]
            generated: bool = True
            block_data, wornings, generated = block.get_markdown(
                chapter_number,
            )
            markdown += block_data

            # current_lines = block.get_end_line()
            # if block_data:
            # current_lines = block.text_end_lines + 1
            # else:
            #    current_lines = block.text_end_lines

            if len(wornings):
                self.wornings.extend(wornings)

            if generated:
                self._generated_blocks.append(block)

        if len(self._generated_blocks) <= 0:
            self.wornings.append(f"[chapter:{chapter_number}]: 出力が空")

        return markdown

    def get_block_id(self) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []

        for block in self._blocks:
            block_data: dict[str, Any] = block.get_block_id()
            blocks.append(block_data)

        return blocks

    def figures_embedded(self) -> int:
        embedded: int = 0
        for block in self._generated_blocks:
            if block.contain_generated_region_type("figure"):
                embedded += 1
        return embedded

    def tables_generated(self) -> int:
        generated: int = 0
        for block in self._generated_blocks:
            if block.contain_generated_region_type("table"):
                generated += 1
        return generated

    def formulas_embedded(self) -> int:
        embedded: int = 0
        for block in self._generated_blocks:
            if block.contain_generated_region_type("isolate_formula"):
                embedded += 1
        return embedded
