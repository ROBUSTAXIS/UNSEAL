import typer
from typing import Optional
from pathlib import Path
from typing import Any, NoReturn
from ..models.json_io import load_project_json, save_project_json
from ..models.enums import StepName, StepStatus, UnsealRunStatus
from ..models.unseal_echo import echo_error_report, echo_except_report, echo_json
from ..models.ollama_client import OllamaClient
from ..models.steps import StepFactory, AbstractStep
from ..models.snapshot_manager import SnapshotManager
from collections import deque


class StepController:
    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _input_type_current_directory: bool = True
    """プロジェクトディレクトリの指定方法がカレントディレクトリ"""

    def run(
        self,
        project_dir: Optional[Path],
        step: Optional[str],
        to_step: Optional[str],
        force: bool,
    ) -> None:

        ollama_client: OllamaClient | None = None
        try:
            # stepとto_stepが入力されている
            # stepとto_stepが両方入力されてい
            if (bool(step) and bool(to_step)) or (not bool(step) and not bool(to_step)):
                echo_error_report(
                    "",
                    "--step か --to のどちらか一方を指定してください。",
                    "unseal run --step <STEP_NAME> | run [PROJECT_DIR] --to <STEP_NAME>",
                )

            # 1. パスの決定
            self._set_path(project_dir)

            # 2. settings.json , manifest.jsonの読み込み
            setting: dict[str, Any] = self._load_setting()
            manifest: dict[str, Any] = self._load_manifest()

            # 3. 実行対象のステップを取得する
            steps: deque[AbstractStep] = StepFactory.create_steps(
                self._project_path,
                self._input_type_current_directory,
                step,
                to_step,
                setting,
                manifest,
            )

            # 4. 実行対象のステップが無ければ終了する
            if len(steps) == 0:
                self._echo_all_step_completed(setting)
            else:
                # 5. ステップを実行する

                ollama_client = OllamaClient(self._project_path, setting)
                self._run_steps(steps, force, manifest, setting, ollama_client)

        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            echo_except_report(e, "run コマンドの実行に失敗しました。")
        finally:
            if ollama_client is not None:
                ollama_client.stop()

    def _reset_manifest(
        self, reset_start_step_name: StepName, manifest: dict[str, Any]
    ) -> None:

        step_list: list[StepName] = StepName.get_ordered_list()
        start_index: int = step_list.index(reset_start_step_name)
        for step_name in step_list[start_index:]:
            manifest["steps"][step_name]["status"] = StepStatus.PENDING

        save_project_json(self._project_path, "manifest", manifest)

    def _echo_all_step_completed(self, setting) -> NoReturn:
        """すべてのステップが完了済み"""
        markdown_path: str = str(
            self._project_path / "markdown" / setting["target_language"]
        ).replace("\\", "/")

        report: dict[str, Any] = {
            "status": UnsealRunStatus.SUCCESS,
            "summary": "すべてのステップが完了済みです。",
            "next_action": f"{markdown_path} のMarkdownファイルを確認してください",
        }
        echo_json(report)
        raise typer.Exit(0)

    def _run_steps(
        self,
        steps: deque[AbstractStep],
        force: bool,
        manifest: dict[str, Any],
        setting: dict[str, Any],
        ollama_client: OllamaClient,
    ) -> None:
        """指定されたステップを実行する"""

        # スナップショットオブジェクト
        snapshot: SnapshotManager = SnapshotManager(self._project_path)

        self.snapshot_diff(steps, setting, snapshot)

        # step[0]以降のmanufestを　すべて（指定された最後のステップにかからわず最後まで）
        # pending にリセットする
        self._reset_manifest(steps[0].step_name, manifest)

        while steps:
            # 先頭から一つ取り出す（同時に deque からは削除される）
            current_step: AbstractStep = steps.popleft()

            try:
                # 各ステップを実行する
                current_step.run(manifest, ollama_client)
                echo_json(current_step.report)
            except KeyboardInterrupt:
                current_step.report["status"] = UnsealRunStatus.CANCELED
                echo_json(current_step.report)
                raise typer.Exit(1)
            finally:
                # manifest 書き出し（ステップが組み立てた詳細データをそのまま使う）
                manifest["steps"][current_step.step_name] = (
                    current_step.step_result_manifest
                )
                save_project_json(self._project_path, "manifest", manifest)
                snapshot.save_step_report(current_step.step_name, current_step.report)

            # 後続のステップがある
            if len(steps) != 0:
                # "status" : "error"の場合は停止する
                status: Any = current_step.report.get("status")
                if status == UnsealRunStatus.ERROR:
                    break  # force でも停止

                #  force が指定されていない場合、警告が出ていれば停止する
                if not force:
                    warnings: list[str] = current_step.report.get("warnings", [])
                    if len(warnings) != 0:
                        break

    def snapshot_diff(
        self,
        steps: deque[AbstractStep],
        setting: dict[str, Any],
        snapshot: SnapshotManager,
    ):
        changes: list[dict[str, Any]] = []
        try:
            snapshot.save_config(setting)

            settings = snapshot.get_setting_files("settings.json")
            if settings is not None:
                new_settings, old_settings = settings
                snapshot.add_settings_changes(
                    new_settings, old_settings, steps, changes
                )

            snapshot.add_glossary_changes(changes)

            if len(changes) > 0:
                echo_json({"config_changes_since_last_run": changes})

        finally:
            snapshot.save_changes(changes)

    def _set_path(self, project_dir: Optional[Path]) -> None:

        if project_dir:
            self._project_path = project_dir.resolve()
            self._input_type_current_directory = False
        else:
            # ディレクトリが指定されていない場合はカレントディレクトリ
            self._project_path = Path.cwd().resolve()
            self._input_type_current_directory = True

    def _load_manifest(self) -> dict[str, Any]:
        try:
            manifest: dict[str, Any] | None = load_project_json(
                self._project_path, "manifest"
            )

            if manifest is None:
                directory_message: str = self._get_directory_message(True)
                echo_error_report(
                    f"manifest.json not found in {directory_message}",
                    "指定されたディレクトリは UNSEAL プロジェクトではありません。",
                    "プロジェクトディレクトリに cd するか、PROJECT_DIR を指定してください。",
                )

            return manifest
        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            echo_except_report(e, "manifest.jsonの読み込みに失敗しました。")

    def _load_setting(self) -> dict[str, Any]:
        try:
            setting: dict[str, Any] | None = load_project_json(
                self._project_path, "settings"
            )

            if setting is None:
                directory_message: str = self._get_directory_message(True)
                echo_error_report(
                    f"settings.json not found in {directory_message}",
                    "指定されたディレクトリは UNSEAL プロジェクトではありません。",
                    "プロジェクトディレクトリに cd するか、PROJECT_DIR を指定してください。",
                )

            return setting
        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            echo_except_report(e, "settings.jsonの読み込みに失敗しました。")

    def _get_directory_message(self, show_current: bool) -> str:
        if show_current and self._input_type_current_directory:
            return "current directory"
        else:
            return str(self._project_path).replace("\\", "/")
