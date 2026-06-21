from typing import Any, Callable
from pathlib import Path
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName
from ..enums import StepName
from ..ollama_client import OllamaClient
from .common_models.step_directory_utility import sanitize_lang_code
from .common_models.glossary_manager import GlossaryManager
from .common_models.markdown_controller import MarkdownController
from ..json_io import save_json_path
from .evalute_models.validator import ReviewList


class EvaluateStep(AbstractStep):
    _evaluate_directory: Path
    """中間データの出力先パス"""

    _markdown_src_directory: Path
    """翻訳前markdownファイルパス"""

    _markdown_lang_directory: Path
    """翻訳後markdownファイルパス"""

    _glossary_path: Path
    """用語集ファイルパス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.EVALUATE)

        self._evaluate_directory = project_dir / DirectoryName.EVALUATE

        lang: str = sanitize_lang_code(setting["target_language"])
        self._markdown_lang_directory = project_dir / DirectoryName.MARKDOWN / lang
        self._markdown_src_directory = project_dir / DirectoryName.MARKDOWN / "src"
        self._glossary_path = project_dir / "glossary.csv"

    def _get_cleanup_path(self) -> list[Path]:
        return [self._evaluate_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        source_language: str = self._get_setting("source_language")
        target_language: str = self._get_setting("target_language")
        chunk_size: int = self._get_setting("steps.translate.chunk_size")

        glossary_manager: GlossaryManager = GlossaryManager(self._glossary_path)
        glossary_manager.load_glossary(source_language, target_language)

        markdown_path: list[Path] = MarkdownController.get_markdown_path(
            self._markdown_src_directory
        )

        empty_glossary_keys: list[str] = []

        issues_by_type, issues_by_severity = self.create_issues()
        llm_questions: list[dict[str, Any]] = []
        chapters_evaluated: int = 0

        warnings: list[str] = []

        for markdown_file in markdown_path:
            unknown_type_map: dict[int, str] = {}

            src_md_ctrl: MarkdownController = MarkdownController()
            src_md_ctrl.load_block_from_markdown(markdown_file)

            lang_md_ctrl: MarkdownController = MarkdownController()
            lang_md_ctrl.load_block_from_markdown(
                self._markdown_lang_directory / markdown_file.name
            )

            ollama_results, parse_warnings = self.get_evalute_results(
                ollama_client,
                chunk_size,
                glossary_manager,
                empty_glossary_keys,
                src_md_ctrl,
                lang_md_ctrl,
            )

            for warning in parse_warnings:
                warnings.append(f"{markdown_file.name}: {warning}")

            for result in ollama_results:
                block_id: int = result.get("block_id", 0)
                issue_type: str = result.get("type", "")
                if issue_type in issues_by_type:
                    issues_by_type[issue_type] += 1
                else:
                    issues_by_type[issue_type] = 1
                    if block_id not in unknown_type_map:
                        unknown_type_map[block_id] = issue_type

                severity: int = self._target_setting.get("severity_map", {}).get(
                    issue_type, 0
                )
                # self._get_target_setting(f"severity_map.{issue_type}")

                result["severity"] = severity
                if str(severity) in issues_by_severity.keys():
                    issues_by_severity[str(severity)] += 1
                else:
                    issues_by_severity[str(severity)] = 1
                    if block_id not in unknown_type_map:
                        unknown_type_map[block_id] = issue_type

                question = result.get("llm_questions", "")
                if question:
                    llm_questions.append(
                        {
                            "chapter": markdown_file.name,
                            "block_id": block_id,
                            "question": question,
                        }
                    )

            chapter_data: dict[str, Any] = {
                "chapter": markdown_file.name,
                "llm_findings": ollama_results,
            }

            path: Path = self._evaluate_directory / f"{markdown_file.stem}.json"
            save_json_path(path, chapter_data)
            chapters_evaluated += 1
            for _id, _type in unknown_type_map.items():
                warnings.append(
                    f"{markdown_file.name}で不明なtypeを検出: block_id: {_id}, type: {_type}"
                )

        self.create_report(
            chapters_evaluated,
            issues_by_type,
            issues_by_severity,
            llm_questions,
            warnings,
        )

    def create_report(
        self,
        chapters_evaluated: int,
        issues_by_type: dict[str, int],
        issues_by_severity: dict[str, int],
        llm_questions: list[dict[str, Any]],
        warnings: list[str],
    ) -> None:
        severity_threshold: int = self._get_target_setting("severity_threshold") or 2
        total_issues: int = 0

        # 閾値以上の issues だけ集計
        filtered_by_type: dict[str, int] = {}
        for issue_type, count in issues_by_type.items():
            severity_value: int = self._target_setting.get("severity_map", {}).get(
                issue_type, 0
            )
            if severity_value >= severity_threshold:
                filtered_by_type[issue_type] = count
                total_issues += count

        filtered_by_severity: dict[str, int] = {}
        for severity_str, count in issues_by_severity.items():
            if int(severity_str) >= severity_threshold:
                filtered_by_severity[severity_str] = count

        # manifest
        self.step_result_manifest["summary"] = {
            "chapters_evaluated": chapters_evaluated,
            "issues_by_type": filtered_by_type,
            "issues_by_severity": filtered_by_severity,
            "total_issues": total_issues,
            "llm_questions": llm_questions,
            "warnings": warnings,
        }
        # report
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "chapters_evaluated": chapters_evaluated,
            "total_issues": total_issues,
            "llm_questions_count": len(llm_questions),
            "warnings": warnings,
            "summary": f"翻訳評価の完了（{chapters_evaluated}章、{total_issues}件の問題を検出）",
            "next_step": next_step,
            "next_action": "evaluate の結果を確認し、必要に応じて設定またはプロンプトを変更して下さい",
        }

    def create_issues(self) -> tuple[dict[str, int], dict[str, int]]:
        issues_by_type: dict[str, int] = {}
        issues_by_severity: dict[str, int] = {}
        severity_map: dict[str, Any] = self._get_target_setting("severity_map")
        for n in severity_map.keys():
            issues_by_type[n] = 0
            severity: str = str(self._get_target_setting("severity_map").get(n, 0))
            issues_by_severity[severity] = 0
        return issues_by_type, issues_by_severity

    def get_evalute_results(
        self,
        ollama_client,
        chunk_size,
        glossary_manager,
        empty_glossary_keys,
        src_md_ctrl,
        lang_md_ctrl,
    ) -> tuple[list[dict[str, Any]], list[str]]:

        llm_contents: str = ""
        ollama_results: list[dict[str, Any]] = []
        warnings: list[str] = []

        for block_id in src_md_ctrl.get_id_list():
            block_type: str = src_md_ctrl.get_block_type(block_id)
            src_contents: str = ""
            lang_contents: str = ""
            if src_md_ctrl.has_contents(block_id):
                src_contents = src_md_ctrl.get_contents(block_id)
            if lang_md_ctrl.has_contents(block_id):
                lang_contents = lang_md_ctrl.get_contents(block_id)

            prompt = self.create_prompt(
                block_id, block_type, src_contents, lang_contents
            )

            if len(llm_contents) > 0 and len(llm_contents) + len(prompt) > chunk_size:
                # 現在のチャンクを送信
                result, result_warnings = self._evaluate_request(
                    ollama_client,
                    glossary_manager,
                    llm_contents,
                    empty_glossary_keys,
                )
                ollama_results.extend(result)
                warnings.extend(result_warnings)
                llm_contents = prompt
            else:
                llm_contents += prompt

        if len(llm_contents) > 0:
            # 現在のチャンクを送信
            result, result_warnings = self._evaluate_request(
                ollama_client,
                glossary_manager,
                llm_contents,
                empty_glossary_keys,
            )
            ollama_results.extend(result)
            warnings.extend(result_warnings)

        return ollama_results, warnings

    def _evaluate_request(
        self,
        ollama_client: OllamaClient,
        glossary_manager: GlossaryManager,
        content: str,
        empty_glossary_keys: list[str],
    ) -> tuple[list[dict[str, Any]], list[str]]:
        glossary: list[str] = glossary_manager.get_glossary_text(
            content,
            empty_glossary_keys,
        )
        ollama_result: str = ollama_client.requests(
            self.step_name, content, glossary, True
        )

        # glossary_step と同じ規約: to_list は契約違反時に ValueError を送出する。
        # 呼び出し側で catch して warning を記録し、そのチャンクはスキップ（[]）する。
        # warning はパイプラインを停止させる（非 force 時）ので、契約違反が頻発する場合は
        # プロンプトまたはチャンクサイズの見直しシグナルになる。
        try:
            return ReviewList.to_list(ollama_result), []
        except ValueError as e:
            import sys
            sys.stderr.write(f"[LLM request]\n{content}\n")
            sys.stderr.flush()
            return [], [f"LLMレスポンスのパースに失敗（スキップ） - {e}"]

    def create_prompt(
        self, block_id: int, block_type: str, src_contents: str, lang_contents: str
    ) -> str:
        # --- block 5 (plain_text) ---
        # [原文]
        # The involute curve defines the tooth profile geometry.

        # [翻訳]
        # 漸開線は歯形の幾何学的形状を定義する。
        if src_contents or lang_contents:
            return (
                f"--- block {block_id} ({block_type}) ---\n"
                f"[原文]\n"
                f"{src_contents}\n"
                "\n"
                f"[翻訳]\n"
                f"{lang_contents}\n\n"
            )
        else:
            return ""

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

        s_key: str = "steps.evaluate"
        append_func("settings", f"{s_key}.model", new_file, old_file, changes)
        append_func("settings", f"{s_key}.temperature", new_file, old_file, changes)
        append_func(
            "settings", f"{s_key}.severity_threshold", new_file, old_file, changes
        )

        s_s_key: str = f"{s_key}.severity_map"
        append_func(
            "settings", f"{s_s_key}.structural_error", new_file, old_file, changes
        )
        append_func("settings", f"{s_s_key}.omission", new_file, old_file, changes)
        append_func("settings", f"{s_s_key}.addition", new_file, old_file, changes)
        append_func(
            "settings", f"{s_s_key}.mistranslation", new_file, old_file, changes
        )

        append_func("settings", f"{s_key}.system", new_file, old_file, changes)
        append_func("settings", f"{s_key}.prompt", new_file, old_file, changes)

        append_file_change_func(f"{s_key}.system", new_file, old_file, changes)
        append_file_change_func(f"{s_key}.prompt", new_file, old_file, changes)
