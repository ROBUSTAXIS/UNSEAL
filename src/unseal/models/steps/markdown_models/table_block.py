import shutil
import re
from pathlib import Path
from typing import Any
from .abstract_block import AbstractBlock
from ..common_models.step_directory_utility import get_markdown_file_name

_MATH_TAG_PATTERN = re.compile(r"<math>(.*?)</math>")


class TableBlock(AbstractBlock):
    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _table_number: int

    def __init__(
        self,
        project_path: Path,
        region: dict[str, Any],
        markdown_src_directory: Path,
        table_number: int,
    ):
        super().__init__(project_path, region)
        self._markdown_src_directory = markdown_src_directory
        self._table_number = table_number

    def create_markdown(
        self, chapter: int, block_id: int
    ) -> tuple[str, str, str, bool]:

        table: str = ""
        worning: str = ""
        generated: bool = True
        if self._is_markdown_style():
            table, worning, generated = self._create_md_style(chapter, block_id)
        else:
            table, worning, generated = self._create_image_style(chapter, block_id)

        return table, "", worning, generated

    def _is_markdown_style(self) -> bool:

        table_structure: dict[str, Any] = self._region.get("table_structure", {})

        rows: list[dict[str, Any]] = table_structure.get("rows", [])
        columns: list[dict[str, Any]] = table_structure.get("columns", [])
        cells: list[dict[str, Any]] = table_structure.get("cells", [])

        if len(rows) <= 1 or len(columns) <= 0:
            return False

        for cell in cells:
            if cell.get("row_span", 1) != 1 or cell.get("col_span", 1) != 1:
                return False
        return len(cells) > 0

    def _create_md_style(self, chapter: int, block_id: int) -> tuple[str, str, bool]:
        worning: str = ""
        generated: bool = True

        table_structure: dict[str, Any] = self._region.get("table_structure", {})

        rows: list[dict[str, Any]] = table_structure.get("rows", [])
        columns: list[dict[str, Any]] = table_structure.get("columns", [])
        cells: list[dict[str, Any]] = table_structure.get("cells", [])

        row_count: int = len(rows)
        col_count: int = len(columns)

        # --- 2Dグリッド構築 ---
        table_data: list[list[str]] = self.create_table_data(
            cells, row_count, col_count
        )
        if len(table_data) <= 0:
            worning = self._get_worning(chapter, block_id, "表データが無い")
            generated = False

        # --- Markdown 組み立て ---
        lines: list[str] = []
        for i, row in enumerate(table_data):
            if len(table_data) > 1 and i == 1:
                lines.append("| " + " | ".join([":---"] * col_count) + " |")

            lines.append("| " + " | ".join(row) + " |")

        table_md: str = "\n".join(lines)
        return "\n" + table_md.strip(), worning, generated

    def create_table_data(
        self,
        cells: list[dict[str, Any]],
        row_count: int,
        col_count: int,
    ) -> list[list[str]]:

        table_data: list[list[str]] = []

        for _ in range(row_count):
            # 1行分のリスト（横方向）を作成して空文字で埋める
            row: list[str] = [""] * col_count
            # 外枠のリストに追加する
            table_data.append(row)
        # textを埋め込む
        for cell in cells:
            row_id: int = cell.get("row_id", -1)
            col_id: int = cell.get("col_id", -1)
            if row_id >= 0 and col_id >= 0:
                text: str = cell.get("text", "")
                has_math = _MATH_TAG_PATTERN.search(text) is not None
                if has_math:
                    table_data[row_id][col_id] = _MATH_TAG_PATTERN.sub(r"$\1$", text)
                else:
                    is_header: bool = cell.get("is_header", False)
                    if is_header and text:
                        clean_text: str = text.replace("**", "")
                        text = f"**{clean_text}**"
                    table_data[row_id][col_id] = text

        return table_data

    def _create_image_style(self, chapter: int, block_id: int) -> tuple[str, str, bool]:
        worning: str = self._get_worning(
            chapter, block_id, "Markdown変換不可のためフォールバック画像を使用"
        )
        generated: bool = True

        image: str = self._region.get("image", "")
        if not image:
            worning = self._get_worning(
                chapter, block_id, "Markdown変換不可。フォールバック画像パスが未設定"
            )
            generated = False
            return "", worning, generated

        image_path: Path = self._project_path / image
        if not image_path.exists():
            worning = self._get_worning(
                chapter,
                block_id,
                f"Markdown変換不可。フォールバック画像ファイルが見つからない ({image_path})",
            )
            generated = False
            return "", worning, generated

        # コピー先: markdown/src/NN_chapter/fig_NNN.png
        chapter_dir_name: str = get_markdown_file_name(chapter)

        table_file_name: str = f"table_{self._table_number:03d}{image_path.suffix}"
        dest_dir: Path = self._markdown_src_directory / chapter_dir_name
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image_path, dest_dir / table_file_name)

        # Markdown 参照: ![](NN_chapter/fig_NNN.png)
        return f"![]({chapter_dir_name}/{table_file_name})", worning, generated

    def should_merge(self, regions: list[AbstractBlock]) -> bool:
        return False

    def get_block_type(self) -> str:
        return self.get_region_type()
