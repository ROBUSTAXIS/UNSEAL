import shutil
import numpy as np
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .base_step import AbstractStep
from .common_models.step_directory_utility import (
    DirectoryName,
    sanitize_lang_code,
)
from ..ollama_client import OllamaClient
from .common_models.glossary_manager import GlossaryManager
from .common_models.markdown_structure import MarkdownRegionStructure
from ..user_info import get_markdown_header
from ..json_io import save_list_path
from .common_models.markdown_controller import MarkdownController


class TranslateStep(AbstractStep):
    _markdown_lang_directory: Path
    """中間データの出力先パス"""

    _markdown_src_directory: Path
    """翻訳前markdownファイルパス"""

    _glossary_path: Path
    """用語集ファイルパス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.TRANSLATE)
        lang: str = sanitize_lang_code(setting["target_language"])
        self._markdown_lang_directory = project_dir / DirectoryName.MARKDOWN / lang
        self._markdown_src_directory = project_dir / DirectoryName.MARKDOWN / "src"
        self._glossary_path = project_dir / "glossary.csv"

    def _get_cleanup_path(self) -> list[Path]:
        return [self._markdown_lang_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        source_language: str = self._get_setting("source_language")
        target_language: str = self._get_setting("target_language")
        chunk_size: int = self._get_target_setting("chunk_size")

        chunk_rate_before: float = 0.7
        chunk_rate_after: float = 1.0 - chunk_rate_before

        glossary_manager: GlossaryManager = GlossaryManager(self._glossary_path)
        glossary_manager.load_glossary(source_language, target_language)

        chapters_translated: int = 0
        total_characters: int = 0

        markdown_path: list[Path] = MarkdownController.get_markdown_path(
            self._markdown_src_directory
        )

        empty_glossary_keys: list[str] = []
        trans_char_rate: dict[str, float] = {}

        block_marker_missing: dict[str, list[int]] = {}

        markdown_header = get_markdown_header(self._project_path)

        for markdown_file in markdown_path:
            translated_block_list: list[MarkdownRegionStructure] = []

            md_ctrl: MarkdownController = MarkdownController()
            md_ctrl.load_block_from_markdown(markdown_file)

            block_ids: list[int] = md_ctrl.get_id_list()

            content: str = ""
            src_char_count: int = 0
            trans_char_count: int = 0

            skip_types: set[str] = {"figure", "formula"}

            for i, block_id in enumerate(block_ids):
                if md_ctrl.has_contents(block_id):
                    block_text: str = md_ctrl.get_contents(block_id)
                    block_type: str = md_ctrl.get_block_type(block_id)

                    # figure / formula で画像リンクのみの場合は翻訳スキップ
                    stripped = block_text.strip()
                    is_image_only = (
                        stripped.startswith("![")
                        and stripped.endswith(")")
                        and stripped.count("](") == 1
                    )
                    if block_type in skip_types and is_image_only:
                        ollama_result = block_text
                    elif block_type == "title":
                        # title は前後文脈なしで翻訳（ハルシネーション防止）
                        ollama_result = self._translate_request(
                            ollama_client,
                            glossary_manager,
                            block_text,
                            empty_glossary_keys,
                            "（なし）",
                            "（なし）",
                        )
                    else:
                        block_text_length = len(block_text)

                        before_text: str = ""
                        max_chunk_size_before: int = int(
                            (chunk_size - block_text_length) * chunk_rate_before
                        )
                        for j in range(i - 1, -1, -1):
                            before_block: str = md_ctrl.get_contents(block_ids[j])
                            if (
                                len(before_text) + len(before_block)
                                < max_chunk_size_before
                            ):
                                before_text = before_block + "\n" + before_text
                            else:
                                break
                        if len(before_text) == 0:
                            before_text = "（なし）"

                        after_text: str = ""
                        max_chunk_size_after: int = int(
                            (chunk_size - block_text_length) * chunk_rate_after
                        )
                        for j in range(i + 1, len(block_ids)):
                            after_block: str = md_ctrl.get_contents(block_ids[j])
                            if (
                                len(after_text) + len(after_block)
                                < max_chunk_size_after
                            ):
                                after_text = after_text + after_block + "\n"
                            else:
                                break
                        if len(after_text) == 0:
                            after_text = "（なし）"

                        ollama_result = self._translate_request(
                            ollama_client,
                            glossary_manager,
                            block_text,
                            empty_glossary_keys,
                            before_text,
                            after_text,
                        )

                    ollama_result = ollama_result.rstrip()
                    translated_region_structur: MarkdownRegionStructure = (
                        MarkdownRegionStructure(
                            block_id,
                            block_type,
                            ollama_result,
                            md_ctrl.get_comments(block_id),
                        )
                    )

                    translated_block_list.append(translated_region_structur)

                    comment: str = md_ctrl.get_comments(block_id)
                    if comment:
                        ollama_result += "\n"  # commentがある時は1つ
                        comment += "\n\n"
                    else:
                        ollama_result += "\n\n"  # commentがない時は2つ

                    content += md_ctrl.get_block_tag(block_id) + ollama_result + comment

                    src_char_count += len(block_text)
                    trans_char_count += len(ollama_result)

            if src_char_count > 0:
                trans_char_rate[markdown_file.name] = trans_char_count / src_char_count
            else:
                trans_char_rate[markdown_file.name] = 0

            save_file_path = self._markdown_lang_directory / markdown_file.name
            save_file_path.parent.mkdir(parents=True, exist_ok=True)

            total_characters += len(content)

            self._copy_image_directory(markdown_file)
            block_marker_missing[markdown_file.name] = self._save_block_id_file(
                markdown_file,
                block_ids,
                translated_block_list,
            )
            save_file_path.write_text(
                markdown_header + content,
                encoding="utf-8",
            )
            chapters_translated += 1

        self._create_report(
            chapters_translated,
            total_characters,
            trans_char_rate,
            block_marker_missing,
            empty_glossary_keys,
        )

    def _save_block_id_file(
        self,
        markdown_file: Path,
        src_block_ids: list[int],
        translated_block_list: list[MarkdownRegionStructure],
    ) -> list[int]:

        marker_missing: list[int] = []
        md_ctrl: MarkdownController = MarkdownController()
        md_ctrl.set_block_contents(
            self._markdown_lang_directory / markdown_file.name, translated_block_list
        )
        blocks: list[dict[str, Any]] = []

        for block_id in src_block_ids:
            if md_ctrl.has_contents(block_id):
                block: dict[str, Any] = md_ctrl.create_dictionary(block_id)
                blocks.append(block)
            else:
                marker_missing.append(block_id)

        save_list_path(md_ctrl.get_block_id_file_path(), blocks)
        return marker_missing

    def _copy_image_directory(self, markdown_file: Path) -> None:

        # .stem は「拡張子を除いたファイル名」を返します
        src_image_directory: Path = markdown_file.parent / markdown_file.stem

        if src_image_directory.exists():
            lang_image_directory: Path = (
                self._markdown_lang_directory / markdown_file.stem
            )
            shutil.copytree(
                src_image_directory, lang_image_directory, dirs_exist_ok=True
            )

    def _create_report(
        self,
        chapters_translated: int,
        total_characters: int,
        trans_char_rate: dict[str, float],
        block_marker_missing: dict[str, list[int]],
        empty_glossary_keys: list[str],
    ) -> None:

        warnings: list[str] = []

        # 対訳が設定されていない
        for empty_key in empty_glossary_keys:
            warnings.append(f"'{empty_key}' の対訳が設定されていない")

        anomaly_sigma: float = self._get_target_setting("anomaly_sigma")

        # 翻訳文字比率の統計
        rates = np.array(list(trans_char_rate.values()))
        avg_rate = float(np.mean(rates)) if len(rates) > 0 else 0.0
        stdev_rate = float(np.std(rates)) if len(rates) > 0 else 0.0

        # 異常検知
        anomaly_chapters = 0
        if stdev_rate > 0:
            lower = avg_rate - anomaly_sigma * stdev_rate
            upper = avg_rate + anomaly_sigma * stdev_rate
            for name, rate in trans_char_rate.items():
                if rate < lower or rate > upper:
                    anomaly_chapters += 1
                    warnings.append(
                        f"{name}: translate_character_rate={rate:.2f}"
                        f"（平均{avg_rate:.2f}、{anomaly_sigma}σ外）"
                    )

        # block_marker欠損の警告
        for name, missing_ids in block_marker_missing.items():
            if missing_ids:
                warnings.append(f"{name}: block_marker欠損 {missing_ids}")

        # manifest
        self.step_result_manifest["summary"] = {
            "chapters_translated": chapters_translated,
            "total_characters": total_characters,
            "translate_character_rate": trans_char_rate,
            "avg_translate_character_rate": round(avg_rate, 2),
            "translate_character_rate_stdev": round(stdev_rate, 2),
            "anomaly_chapters": anomaly_chapters,
            "block_marker_missing": block_marker_missing,
            "warnings": warnings,
        }
        # report
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "chapters_translated": chapters_translated,
            "total_characters": total_characters,
            "avg_translate_character_rate": round(avg_rate, 2),
            "translate_character_rate_stdev": round(stdev_rate, 2),
            "anomaly_chapters": anomaly_chapters,
            "warnings": warnings,
            "summary": f"翻訳の完了（{chapters_translated}章、{total_characters}文字）",
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
        }

    def _translate_request(
        self,
        ollama_client: OllamaClient,
        glossary_manager: GlossaryManager,
        content: str,
        empty_glossary_keys: list[str],
        before_contents: str,
        after_contents: str,
    ) -> str:
        glossary: list[str] = glossary_manager.get_glossary_text(
            content,
            empty_glossary_keys,
        )
        ollama_result: str = ollama_client.requests(
            self.step_name, content, glossary, False, [before_contents, after_contents]
        )

        return ollama_result

    # def get_markdown_path(self) -> list[Path]:
    # markdown_path: list[Path] = []
    # CHAPTER_PATTERN = get_markdown_pattern()
    # for dir in self._markdown_src_directory.iterdir():
    #     if not dir.is_dir():
    #         # ファイル名（00_frontmatter.md , 01_chapter.mdなど）がパターンに一致するか
    #         if CHAPTER_PATTERN.match(dir.name):
    #             markdown_path.append(dir)
    #
    # markdown_path.sort()
    # return markdown_path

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

        s_key: str = "steps.translate"
        append_func("settings", f"{s_key}.model", new_file, old_file, changes)
        append_func("settings", f"{s_key}.temperature", new_file, old_file, changes)
        append_func("settings", f"{s_key}.chunk_size", new_file, old_file, changes)
        append_func("settings", f"{s_key}.anomaly_sigma", new_file, old_file, changes)
        append_func("settings", f"{s_key}.system", new_file, old_file, changes)
        append_func("settings", f"{s_key}.prompt", new_file, old_file, changes)

        append_file_change_func(f"{s_key}.system", new_file, old_file, changes)
        append_file_change_func(f"{s_key}.prompt", new_file, old_file, changes)
