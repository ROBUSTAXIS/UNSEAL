from typing import Any, Callable
from pathlib import Path
from ..enums import StepName, UnsealRunStatus
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName
from ..ollama_client import OllamaClient
from .markdown_models.document_formatter import DocumentFormatter


class MarkdownStep(AbstractStep):
    _markdown_src_directory: Path
    """中間データの出力先パス"""

    _integrated_directory: Path
    """integratedの中間データ保管パス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.MARKDOWN)
        self._markdown_src_directory = project_dir / DirectoryName.MARKDOWN / "src"
        self._integrated_directory = project_dir / DirectoryName.INTEGRATED

    def _get_cleanup_path(self) -> list[Path]:
        return [self._markdown_src_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        document_formatter: DocumentFormatter = DocumentFormatter(
            self._project_path, self._markdown_src_directory, self._integrated_directory
        )

        document_formatter.read_previous_step_info()
        document_formatter.create_blocks()
        document_formatter.save_file()

        self.create_report(document_formatter)

    def create_report(self, document_formatter: DocumentFormatter) -> None:
        has_frontmatter: bool = document_formatter.has_frontmatter()
        chapters_generated: int = document_formatter.chapters_generated()
        total_characters: int = document_formatter.total_characters()
        figures_embedded: int = document_formatter.figures_embedded()
        tables_generated: int = document_formatter.tables_generated()
        formulas_embedded: int = document_formatter.formulas_embedded()

        warnings: list[str] = document_formatter.get_wornings()
        # manifest
        self.step_result_manifest["summary"] = {
            "has_frontmatter": has_frontmatter,
            "chapters_generated": chapters_generated,
            "figures_embedded": figures_embedded,
            "tables_generated": tables_generated,
            "formulas_embedded": formulas_embedded,
        }

        # report (stdout)
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "status": UnsealRunStatus.SUCCESS,
            "summary": f"markdownファイルの作成完了（{chapters_generated}件）。"
            + (f"警告が{len(warnings)}件あります。" if warnings else ""),
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
            "metrics": {
                "chapters_generated": chapters_generated,
                "total_characters": total_characters,
                "figures_embedded": figures_embedded,
                "tables_generated": tables_generated,
                "formulas_embedded": formulas_embedded,
            },
            "warnings": warnings,
        }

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

        return
