import json
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName, UnsealRunStatus
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName
from ..ollama_client import OllamaClient
from .integrate_models.document_integrator import DocumentIntegrator
from .integrate_models.validator import HeadlineList


class IntegrateStep(AbstractStep):
    _integrated_directory: Path
    """中間データの出力先パス"""

    _layout_analysis_directory: Path
    """レイアウトータの出力先パス"""

    _ocr_directory: Path
    """OCRデータの保管パス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.INTEGRATE)

        self._integrated_directory = project_dir / DirectoryName.INTEGRATED
        self._layout_analysis_directory = project_dir / DirectoryName.LAYOUT_ANALYSIS
        self._ocr_directory = project_dir / DirectoryName.OCR_RESULTS

    def _get_cleanup_path(self) -> list[Path]:
        return [self._integrated_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        document_integrator: DocumentIntegrator = DocumentIntegrator(
            self._integrated_directory,
            self._layout_analysis_directory,
            self._ocr_directory,
        )

        document_integrator.read_previous_step_info()
        document_integrator.rebuild()
        document_integrator.merge_cross_page_sentences()

        document_content: dict[str, Any] = (
            document_integrator.create_headline_leveling_content()
        )

        content_json: str = json.dumps(document_content, ensure_ascii=False)
        ollama_result: str = ollama_client.requests(
            self.step_name, content_json, [], True
        )

        try:
            headline_level: dict[int, int] = HeadlineList.to_dictionary(ollama_result)
        except ValueError:
            import sys
            sys.stderr.write(f"[LLM request]\n{content_json}\n")
            sys.stderr.flush()
            raise
        document_integrator.apply_heading_levels(headline_level)

        document_integrator.create_output_file()

        self.create_report(document_integrator)

    def create_report(self, document_integrator: DocumentIntegrator) -> None:

        total_regions_before: int = document_integrator.get_total_regions_before()
        total_regions_after: int = document_integrator.get_total_regions_after()
        merged_count: int = document_integrator.get_merged_count()

        headline: dict[int, list[str]] = {}
        warnings: list[str] = []

        document_integrator.set_headline_level_information(headline, warnings)

        # heading_structure: level 1 は titles 付き、それ以外は count のみ
        heading_structure: list[dict[str, Any]] = []
        for level in sorted(headline.keys()):
            titles: list[str] = headline[level]
            if level == 1:
                heading_structure.append(
                    {"level": level, "count": len(titles), "titles": titles}
                )
            else:
                heading_structure.append({"level": level, "count": len(titles)})

        # 設計書メトリクス用の集計
        headings_count: int = sum(len(titles) for titles in headline.values())
        chapters_detected: int = len(headline.get(1, []))
        heading_levels: dict[str, int] = {
            f"h{level}": len(titles) for level, titles in sorted(headline.items())
        }
        level_skip_count: int = len(warnings)

        # manifest
        self.step_result_manifest["summary"] = {
            "total_regions_before": total_regions_before,
            "total_regions_after": total_regions_after,
            "merged_count": merged_count,
            "heading_structure": heading_structure,
            "warnings": warnings,
        }

        # report (stdout)
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "status": UnsealRunStatus.SUCCESS,
            "summary": f"統合完了（マージ {merged_count}件、{total_regions_before}→{total_regions_after} regions）。"
            + (f"警告が{len(warnings)}件あります。" if warnings else ""),
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
            "metrics": {
                "total_regions_before": total_regions_before,
                "total_regions_after": total_regions_after,
                "merged_count": merged_count,
                "chapters_detected": chapters_detected,
                "headings_count": headings_count,
                "heading_levels": heading_levels,
                "level_skip_count": level_skip_count,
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

        s_key: str = "steps.integrate"
        append_func("settings", f"{s_key}.model", new_file, old_file, changes)
        append_func("settings", f"{s_key}.temperature", new_file, old_file, changes)
        append_func("settings", f"{s_key}.system", new_file, old_file, changes)
        append_func("settings", f"{s_key}.prompt", new_file, old_file, changes)

        append_file_change_func(f"{s_key}.system", new_file, old_file, changes)
        append_file_change_func(f"{s_key}.prompt", new_file, old_file, changes)
