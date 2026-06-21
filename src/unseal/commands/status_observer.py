import typer
from typing import Optional
from pathlib import Path
from typing import Any
from ..models.json_io import load_json_path, load_project_json
from ..models.unseal_echo import echo_json, echo_error_report, echo_except_report
from ..models.enums import StepName, StepStatus


class StatusObserver:
    """
    manifest.json を読み、プロジェクトの進捗を標準出力するクラス。\n
    """

    # | code | 意味 |
    # | 0 | 成功 |
    # | 1 | 実行エラー（モデルエラー、ファイル I/O エラー、中断等） |
    # | 2 | 引数エラー（不正なオプション、存在しないパス等） |

    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _manifest_path: Path
    """manifest.jsonのパス"""

    _input_type_current_directory: bool = True
    """プロジェクトディレクトリの指定方法がカレントディレクトリ"""

    def run(self, project_dir: Optional[Path]) -> None:

        try:
            # 1. パスの決定
            self._set_path(project_dir)

            # 2. settings.json , manifest.jsonの読み込み
            setting: dict[str, Any] = self._load_setting()
            manifest: dict[str, Any] = self._load_manifest()

            # 3.情報を取得する
            step_list: list[StepName] = StepName.get_ordered_list()
            step_count: int = len(step_list)

            steps_data: Any = manifest.get("steps", {})

            completed_step_list: list[StepName] = []  # 最初に空のリストで初期化しておく
            last_step: StepName | None = None
            next_step: StepName | None = None

            warnings: dict[str, Any] = {}

            for step_name in step_list:
                step_info = steps_data.get(step_name, {})
                if step_info.get("status") == StepStatus.COMPLETED:
                    last_step = step_name
                    completed_step_list.append(step_name)
                    step_warnings: list[str] = step_info.get("summary", {}).get(
                        "warnings", []
                    )
                    if step_warnings:
                        warnings[step_name] = step_warnings
                elif step_info.get("status") == StepStatus.ERROR:
                    last_step = step_name
                    next_step = step_name
                    break
                else:
                    next_step = step_name
                    break

            completed_step_count: int = len(completed_step_list)

            last_status: dict[str, Any] | None = None
            if last_step is not None:
                last_status = {
                    "step": last_step,
                    "status": steps_data.get(last_step, {}).get("status", None),
                }

            next_status: dict[str, Any] | None = None
            next_action: str | None = None
            if next_step is not None:
                next_step_setting: Any = setting.get("steps", {}).get(next_step, None)
                next_action = f"unseal run --step {next_step}"

                next_status = {
                    "step": next_step,
                    "status": steps_data.get(next_step, {}).get("status", None),
                    "settings": next_step_setting,
                }

            status: dict[str, Any] = {
                "project_dir": self._get_directory_message(False),
                "created_at": manifest["created_at"],
                "total_pages": manifest["total_pages"],
                "source_language": setting["source_language"],
                "target_language": setting["target_language"],
                "domain": setting["domain"],
                "completed_steps": completed_step_list,
                "last_step_status": last_status,
                "next_step_status": next_status,
                "warnings": warnings,
                "summary": f"{completed_step_count}/{step_count} ステップ完了。",
                "next_action": next_action,
            }

            # 4.取得した情報を出力する
            echo_json(status)

        except typer.Exit:
            raise  # 既存の typer.Exit はそのまま通す
        except Exception as e:
            echo_except_report(e, "status コマンドの実行に失敗しました。")

    def _set_path(self, project_dir: Optional[Path]) -> None:

        if project_dir:
            self._project_path = project_dir.resolve()
            self._input_type_current_directory = False
        else:
            # ディレクトリが指定されていない場合はカレントディレクトリ
            self._project_path = Path.cwd().resolve()
            self._input_type_current_directory = True

        self._manifest_path = self._project_path / "manifest.json"

    def _load_manifest(self) -> dict[str, Any]:

        try:
            manifest: dict[str, Any] | None = load_json_path(self._manifest_path)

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
            echo_except_report(e, "settings.json の読み込みに失敗しました。")

    def _get_directory_message(self, show_current: bool) -> str:
        if show_current and self._input_type_current_directory:
            return "current directory"
        else:
            return str(self._project_path).replace("\\", "/")
