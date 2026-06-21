import typer
import shutil
import sys
from datetime import datetime
from abc import ABC, abstractmethod
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName, StepStatus, UnsealRunStatus
from ..ollama_client import OllamaClient
from ..unseal_echo import echo_except_report_at_run


class AbstractStep(ABC):
    """ステップ基底クラス"""

    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _setting: dict[str, Any]

    _target_setting: dict[str, Any]
    """setting.jsonの内容"""

    step_name: StepName
    """対象のステップの識別子"""

    report: dict[str, Any]
    """対象のステップのレポート（要約）"""

    step_result_manifest: dict[str, Any]
    """出力用manifest（詳細統計）"""

    def __init__(
        self, project_dir: Path, setting: dict[str, Any], step_name: StepName
    ) -> None:

        self._project_path = project_dir.resolve()
        self._setting = setting
        self._target_setting = setting.get("steps", {}).get(step_name, {})
        self.step_name = step_name
        self.report = {"step": step_name}
        self.step_result_manifest = {"status": StepStatus.PENDING, "summary": None}

    def executable(self, manifest: dict[str, Any]) -> bool:
        return True

    @abstractmethod
    def _get_cleanup_path(self) -> list[Path]:
        pass

    def _cleanup(self) -> None:
        for clean in self._get_cleanup_path():
            if clean.exists():
                if clean.is_dir():
                    shutil.rmtree(clean)
                else:
                    clean.unlink()

    def run(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        """ステップを実行"""
        try:
            self._cleanup()
            self.step_result_manifest["summary"] = {}
            self.run_step(manifest, ollama_client)
            self.step_result_manifest["completed_at"] = datetime.now().isoformat()
            self.step_result_manifest["status"] = StepStatus.COMPLETED
            self.report["status"] = UnsealRunStatus.SUCCESS

        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            self.report["status"] = UnsealRunStatus.ERROR
            self.report["error"] = str(e)
            self.report["summary"] = (
                f"{self.step_name} ステップでエラーが発生しました。"
            )
            echo_except_report_at_run(
                self.step_name, e, f"{self.step_name} ステップでエラーが発生しました。"
            )

    def _get_next_step(self) -> StepName | None:
        step_list: list[StepName] = StepName.get_ordered_list()
        next_index = step_list.index(self.step_name) + 1

        if next_index < len(step_list):
            return step_list[next_index]
        return None

    @abstractmethod
    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        pass

    @abstractmethod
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
        pass

    def _get_setting(self, key_path: str) -> Any:
        """ドット区切りのキーパスからsettingの値を取得する"""

        keys = key_path.split(".")
        current_value = self._setting

        for k in keys:
            if isinstance(current_value, dict):
                current_value = current_value.get(k)
            else:
                return None

        return current_value

    def _get_target_setting(self, key_path: str) -> Any:
        """ドット区切りのキーパスからsettingの値を取得する"""

        keys = key_path.split(".")
        current_value = self._target_setting

        for k in keys:
            if isinstance(current_value, dict):
                current_value = current_value.get(k)
            else:
                return None

        return current_value

    def _progress_page(self, total: int, count: int, done: bool):

        if done:
            sys.stderr.write(
                f"\r[{self.step_name}] {count}/{total} pages processed. Done.\n"
            )
            sys.stderr.flush()
        else:
            if count > 0:
                sys.stderr.write(
                    f"\r[{self.step_name}] {count}/{total} pages processed."
                )
                sys.stderr.flush()
