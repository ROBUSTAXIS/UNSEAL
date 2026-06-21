import json
from typing import Any
from pathlib import Path
from .step_directory_utility import get_markdown_pattern
from .markdown_structure import MarkdownRegionStructure


class MarkdownController:
    _markdown_file_path: Path

    block_contents: dict[int, MarkdownRegionStructure]

    def __init__(self):
        self._markdown_file_path = Path()
        self.block_contents = {}

    def load_block_from_markdown(self, markdown_file_path: Path) -> None:
        self._markdown_file_path = markdown_file_path
        block_file_path: Path = self.get_block_id_file_path()
        if block_file_path.exists():
            # 2. JSONの読み込みと変換
            data: Any = {}
            with block_file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)

            for item in data:
                block_id: int = item.get("block_id", 0)
                if block_id > 0:
                    self.block_contents[block_id] = (
                        MarkdownRegionStructure.create_from_dict(item)
                    )

    def set_block_contents(
        self,
        markdown_file_path: Path,
        translated_block_list: list[MarkdownRegionStructure],
    ) -> None:
        self._markdown_file_path = markdown_file_path

        for block in translated_block_list:
            if block.id not in self.block_contents:
                self.block_contents[block.id] = block

    def has_contents(self, block_id: int) -> bool:
        return block_id in self.block_contents

    def get_block_type(self, block_id: int) -> str:
        block_type: str = ""
        if block_id in self.block_contents:
            block_type = self.block_contents[block_id].block_type
        return block_type

    def get_contents(self, block_id: int) -> str:
        contents: str = ""
        if block_id in self.block_contents:
            contents = self.block_contents[block_id].block
        return contents

    def get_comments(self, block_id: int) -> str:
        comments: str = ""
        if block_id in self.block_contents:
            comments = self.block_contents[block_id].comment
        return comments

    def get_block_tag(self, block_id: int) -> str:
        return f"<!-- block:{block_id} -->\n"

    def create_dictionary(self, block_id: int) -> dict[str, Any]:

        if self.has_contents(block_id):
            return self.block_contents[block_id].create_dictionary()
        else:
            return {}

    # def set_translated_contents(self, block_id: int, translate: str) -> str:
    #     contents: str = f"<!-- block:{block_id} -->\n{translate}\n"
    #     for structure in self.block_contents[block_id]:
    #         if structure.comment:
    #             contents += f"{structure.comment}\n"
    #     return contents

    # def get_contents_with_comment(self, block_id: int) -> str:

    #     contents: str = ""
    #     for structure in self.block_contents[block_id]:
    #         if structure.comment:
    #             contents += f"{structure.block}\n{structure.comment}\n"
    #         else:
    #             contents += f"{structure.block}\n"
    #     return contents

    def get_id_list(self) -> list[int]:
        return sorted(self.block_contents.keys())

    # def get_contents_without_block_marker(self, block_id: int) -> str:
    #     # 現在保持している「マーカー付き」のテキスト
    #     full_content = self._block_contents[block_id]

    #     # マーカー部分を空文字に置換して返す
    #     # ^ で先頭から始まるマーカーだけを消し、余計な空白を trim する
    #     ID_EXTRACT_PATTERN: str = r"<!-- block:\d+ -->"
    #     cleaned_content = re.sub(ID_EXTRACT_PATTERN, "", full_content).lstrip()

    #     return cleaned_content

    # def get_line_count(self, block_id: int) -> int:
    #     return self._block_contents[block_id].count("\n")

    # def _create_block_contents(self, content: str) -> dict[int, str]:
    #     # マーカーの直前で分割するためのパターン
    #     BLOCK_PATTERN: str = r"(?=<!-- block:\d+ -->)"
    #     # IDを抽出するためのパターン（最初のマーカーだけを対象にする）
    #     ID_EXTRACT_PATTERN: str = r"<!-- block:(\d+) -->"

    #     chunks: list[str] = re.split(BLOCK_PATTERN, content)

    #     result: dict[int, str] = {}
    #     for block_content in chunks:
    #         # チャンクの先頭にあるはずのIDを抽出
    #         match = re.search(ID_EXTRACT_PATTERN, block_content)
    #         if match:
    #             block_id = int(match.group(1))  # (\d+) の部分を取得
    #             result[block_id] = block_content

    #     return result

    # def load_block_id_list(self) -> list[tuple[int, str]]:
    #     block_file_path: Path = self.get_block_id_file_path()
    #     # ファイルが存在しない場合のハンドリング
    #     if not block_file_path.exists():
    #         return []
    #     # 2. JSONの読み込みと変換
    #     with block_file_path.open("r", encoding="utf-8") as f:
    #         data = json.load(f)

    #         # [ ] を使うことで tuple[int, str] を生成して返す
    #         return [(item["block_id"], item["type"]) for item in data]

    def get_block_id_file_path(self) -> Path:
        return self._markdown_file_path.with_name(
            self._markdown_file_path.name.replace(".md", ".blocks.json")
        )

    @classmethod
    def get_markdown_path(cls, markdown_directory: Path) -> list[Path]:
        markdown_path: list[Path] = []
        CHAPTER_PATTERN = get_markdown_pattern()
        for dir in markdown_directory.iterdir():
            if not dir.is_dir():
                # ファイル名（00_frontmatter.md , 01_chapter.mdなど）がパターンに一致するか
                if CHAPTER_PATTERN.match(dir.name):
                    markdown_path.append(dir)

        markdown_path.sort()
        return markdown_path
