import csv
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .base_step import AbstractStep
from ..ollama_client import OllamaClient
from .common_models.step_directory_utility import DirectoryName, get_markdown_pattern
from .glossary_models.validator import GlossaryList
from .common_models.markdown_controller import MarkdownController


class GlossaryStep(AbstractStep):
    _glossary_path: Path

    _markdown_src_directory: Path
    """マークダウンファイルの保管先パス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.GLOSSARY)
        self._markdown_src_directory = project_dir / DirectoryName.MARKDOWN / "src"
        self._glossary_path = project_dir / "glossary.csv"

    def _get_cleanup_path(self) -> list[Path]:
        # ユーザー編集データ保護のため削除対象にしない
        return []

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:

        # en,ja,context,risk_type,reason,candidates
        source_language: str = self._get_setting("source_language")
        target_language: str = self._get_setting("target_language")

        lang_keys: list[str] = [source_language, target_language]
        info_keys: list[str] = ["context", "risk_type", "reason", "candidates"]

        # 既存エントリのキーセットを作成
        existing_keys: set[str] = set()

        current_glossary_list: list[dict[str, Any]] = self.load_current_csv(
            source_language, target_language, lang_keys, info_keys, existing_keys
        )

        before_count: int = len(current_glossary_list)

        warnings: list[str] = []
        new_glossary_list: list[dict[str, Any]] = self.llm_request(
            ollama_client,
            source_language,
            target_language,
            lang_keys,
            info_keys,
            warnings,
        )

        self.merge_glossary(
            current_glossary_list,
            new_glossary_list,
            source_language,
            existing_keys,
        )

        self.save_glossary_file(lang_keys + info_keys, current_glossary_list)

        terms_extracted: int = len(new_glossary_list)
        terms_added: int = len(current_glossary_list) - before_count
        self.create_report(target_language, terms_extracted, terms_added, warnings)

    def create_report(
        self,
        target_language: str,
        terms_extracted: int,
        terms_added: int,
        warnings: list[str] | None = None,
    ):
        if warnings is None:
            warnings = []
        # manifest
        self.step_result_manifest["summary"] = {
            "terms_extracted": terms_extracted,
            "terms_added": terms_added,
        }

        # report (stdout)
        next_step: StepName | None = self._get_next_step()

        message: str = "新しい専門用語は見つかりませんでした"
        next_action: str = f"unseal run --step {next_step}"

        if terms_added > 0:
            message = f"{terms_added}件の専門用語が glossary.csv に追加されました"
            next_action = (
                f"glossary.csv の {target_language} 列を確認・編集してください。"
            )
        self.report = {
            "step": self.step_name,
            "summary": f"用語抽出の完了（{message}）",
            "next_step": next_step,
            "next_action": next_action,
            "metrics": {
                "terms_extracted": terms_extracted,
                "terms_added": terms_added,
            },
            "warnings": warnings,
        }

    def save_glossary_file(
        self, ordered_fieldnames: list[str], current_glossary_list: list[dict[str, Any]]
    ):
        # 'w'モードで開き、newline="" を指定するのがCSV操作の鉄則
        with self._glossary_path.open("w", encoding="utf-8-sig", newline="") as f:
            # 1. ヘッダー（辞書のキー）を指定
            writer = csv.DictWriter(f, fieldnames=ordered_fieldnames)

            # 2. ヘッダーを書き込む
            writer.writeheader()

            # 3. データを一括で書き込む
            writer.writerows(current_glossary_list)

    @staticmethod
    def _dedup_key(term: str) -> str:
        """重複排除キーを生成する。変更時はここだけ修正する。"""
        return term

    def merge_glossary(
        self,
        current_glossary_list: list[dict[str, Any]],
        new_glossary_list: list[dict[str, Any]],
        source_language: str,
        existing_keys: set[str],
    ):
        for row in new_glossary_list:
            key = self._dedup_key(row[source_language])
            if key not in existing_keys:
                existing_keys.add(key)
                current_glossary_list.append(row)

    def requests(
        self,
        markdown_file: Path,
        ollama_client: OllamaClient,
        content: str,
        warnings: list[str],
    ) -> list[dict[str, Any]]:
        ollama_result: str = ""
        reader: list[dict[str, Any]] = []
        try:
            ollama_result = ollama_client.requests(self.step_name, content, [], True)
            reader: list[dict[str, Any]] = GlossaryList.to_list(ollama_result)
            return reader
        except ValueError as e:
            import sys
            sys.stderr.write(f"[LLM request]\n{content}\n")
            sys.stderr.flush()
            warnings.append(
                f"{markdown_file.name}: LLMレスポンスのパースに失敗（スキップ） - {e}"
            )

        return []

    def llm_request(
        self,
        ollama_client: OllamaClient,
        source_language: str,
        target_language: str,
        lang_keys: list[str],
        info_keys: list[str],
        warnings: list[str] | None = None,
    ) -> list[dict[str, Any]]:

        if warnings is None:
            warnings = []

        chunk_size: int = self._get_target_setting("chunk_size")

        existing_keys: set[str] = set()

        markdown_path: list[Path] = self.get_markdown_path()

        new_glossary_list: list[dict[str, Any]] = []

        reader: list[dict[str, Any]] = []

        for markdown_file in markdown_path:
            md_ctrl: MarkdownController = MarkdownController()
            md_ctrl.load_block_from_markdown(markdown_file)
            block_ids: list[int] = md_ctrl.get_id_list()

            content: str = ""
            src_char_count: int = 0

            for block_id in block_ids:
                if md_ctrl.has_contents(block_id):
                    block_text: str = md_ctrl.get_contents(block_id)
                    current_length = len(content)
                    block_length = len(block_text)

                    if current_length == 0:
                        content = block_text
                    elif current_length + block_length <= chunk_size:
                        content += block_text
                    else:
                        src_char_count += len(content)
                        reader.extend(
                            self.requests(
                                markdown_file, ollama_client, content, warnings
                            )
                        )

                        content = block_text

            if len(content) > 0:
                src_char_count += len(content)
                reader.extend(
                    self.requests(markdown_file, ollama_client, content, warnings)
                )

            for row in reader:
                new_glossary: dict[str, Any] = {}
                for lang in lang_keys:
                    if lang == source_language:
                        new_glossary[lang] = row.get("term", "")
                    elif lang == target_language:
                        new_glossary[lang] = row.get("translation", "")
                    else:
                        new_glossary[lang] = ""

                for info in info_keys:
                    if info == "candidates":
                        candidates: list[str] = row.get(info, [])
                        new_glossary[info] = "|".join(candidates)
                    else:
                        new_glossary[info] = row.get(info, "")

                key = self._dedup_key(row.get("term", ""))
                if key not in existing_keys:
                    existing_keys.add(key)
                    new_glossary_list.append(new_glossary)

        return new_glossary_list

    def load_current_csv(
        self,
        source_language: str,
        target_language: str,
        lang_keys: list[str],
        info_keys: list[str],
        existing_keys: set[str],
    ) -> list[dict[str, Any]]:
        current_glossary_list: list[dict[str, Any]] = []
        if self._glossary_path.exists():
            with self._glossary_path.open("r", encoding="utf-8-sig", newline="") as f:
                # DictReader を使うと、1行目をヘッダーとして認識する
                reader = csv.DictReader(f)

                if reader.fieldnames is not None:
                    for key in reader.fieldnames:
                        if key not in info_keys and key not in lang_keys:
                            lang_keys.append(key)

                for row in reader:
                    # row は
                    #   {
                    #       "en": "pitch",
                    #       "ja": "ピッチ",
                    #       "context","The pitch of the gear..."
                    #       "risk_type": "ambiguity",
                    #       "reason": "pitch circle（ピッチ円）と thread pitch（ねじピッチ）で訳語が異なる",
                    #       "candidates": "ピッチ円|ねじピッチ|歯のピッチ",
                    #   }
                    #  のような辞書

                    # CSV のフィールド数超過（カンマ含む未クォート値等）で
                    # DictReader が None キーに余剰を格納するケースを除去
                    row.pop(None, None)

                    if not row.get(source_language, ""):
                        row[source_language] = ""

                    if not row.get(target_language, ""):
                        row[target_language] = ""

                    key = self._dedup_key(row[source_language])
                    if key not in existing_keys:
                        existing_keys.add(key)
                        current_glossary_list.append(row)

        return current_glossary_list

    def get_markdown_path(self) -> list[Path]:
        markdown_path: list[Path] = []
        CHAPTER_PATTERN = get_markdown_pattern()
        for dir in self._markdown_src_directory.iterdir():
            if not dir.is_dir():
                # ファイル名（00_frontmatter.md , 01_chapter.mdなど）がパターンに一致するか
                if CHAPTER_PATTERN.match(dir.name):
                    markdown_path.append(dir)
        return markdown_path

    def add_settings_changes(
        self,
        append_func: Callable[
            [str, str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        append_file_change_func: Callable[
            [str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        changes: list[dict[str, Any]],
    ) -> None:

        s_key: str = "steps.glossary"
        append_func("settings", f"{s_key}.model", new_file, old_file, changes)
        append_func("settings", f"{s_key}.temperature", new_file, old_file, changes)
        append_func("settings", f"{s_key}.system", new_file, old_file, changes)
        append_func("settings", f"{s_key}.prompt", new_file, old_file, changes)

        append_file_change_func(f"{s_key}.system", new_file, old_file, changes)
        append_file_change_func(f"{s_key}.prompt", new_file, old_file, changes)
