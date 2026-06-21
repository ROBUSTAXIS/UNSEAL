from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .common_models.step_directory_utility import DirectoryName
from .base_step import AbstractStep
from ..ollama_client import OllamaClient


class FigureStep(AbstractStep):
    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.FIGURE)

    def _get_cleanup_path(self) -> list[Path]:
        return []

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        # manifest から layout の by_type を取得
        layout_summary = manifest.get("steps", {}).get("layout", {}).get("summary", {})
        by_type: dict[str, int] = layout_summary.get("by_type", {})
        figures_count: int = by_type.get("figure", 0)
        tables_count: int = by_type.get("table", 0)

        # crops ディレクトリの画像サイズ合計
        total_bytes: int = 0
        crops_dir: Path = self._project_path / DirectoryName.CROPS
        if crops_dir.exists():
            for img in crops_dir.rglob("*.png"):
                total_bytes += img.stat().st_size
        total_size_mb: float = round(total_bytes / (1024 * 1024), 1)

        # manifest
        self.step_result_manifest["summary"] = {
            "figures_count": figures_count,
            "tables_count": tables_count,
            "total_size_mb": total_size_mb,
            "note": "Phase 1: no processing (images kept as-is from layout step)",
        }

        # report (stdout)
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "summary": f"図形処理完了（図 {figures_count}件、表 {tables_count}件、画像合計 {total_size_mb} MB）。",
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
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
