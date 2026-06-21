import csv
import re
from pathlib import Path


class GlossaryManager:
    _glossary_path: Path
    """用語集ファイルパス"""

    _word_map: dict[str, str]

    def __init__(self, glossary_path: Path):
        self._glossary_path = glossary_path
        self._word_map = {}

    def load_glossary(self, source_language: str, target_language: str) -> None:
        self._word_map.clear()

        if self._glossary_path.exists():
            with self._glossary_path.open("r", encoding="utf-8-sig", newline="") as f:
                # DictReader を使うと、1行目をヘッダーとして認識する
                reader = csv.DictReader(f)
                for row in reader:
                    source: str = row.get(source_language, "")
                    target: str = row.get(target_language, "")

                    if source and (source not in self._word_map):
                        self._word_map[source] = target

    def get_glossary_text(self, text: str, empty_glossary_keys: list[str]) -> list[str]:

        glossary_list: list[str] = []

        for source, target in self._word_map.items():
            pattern = rf"\b{re.escape(source)}\b"
            if re.search(pattern, text):
                if target:
                    glossary_list.append(f"{source} ⇒ {target}")
                elif source not in empty_glossary_keys:
                    empty_glossary_keys.append(source)

        return glossary_list
