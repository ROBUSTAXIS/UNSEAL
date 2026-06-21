import shutil
import csv
import typer
import time
from typing import Any
from datetime import datetime
from pathlib import Path
from collections import deque
from .steps.base_step import AbstractStep
from .enums import StepName
from .json_io import save_json_path, load_json_path


class SnapshotManager:
    TIME_FORMAT: str = "%Y%m%d_%H%M%S"

    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _snapshot_directory: Path
    """スナップショットが保持されているディレクトリ"""

    _snapshot_path: Path
    """対象となるスナップショットの保存パス"""

    _last_snapshot_path: Path | None = None
    """前回実行時のスナップショットの保存パス"""

    def __init__(self, project_dir: Path) -> None:

        self._project_path = project_dir.resolve()
        self._snapshot_directory = self._project_path / ".unseal" / "snapshots"

        timestamp: str = datetime.now().strftime(SnapshotManager.TIME_FORMAT)
        self._snapshot_path: Path = self._snapshot_directory / timestamp

    def save_config(self, setting: dict[str, Any]) -> None:
        # self._snapshot_path に各種設定を保存

        # 同一秒のスナップショットが存在する場合は待機してリトライ
        try_max_count = 6
        try_count = 0
        while self._snapshot_path.exists():
            try_count += 1
            if try_count > try_max_count:
                raise RuntimeError(
                    f"スナップショットディレクトリの作成に失敗しました（{try_max_count}回リトライ）: {self._snapshot_path}"
                )
            time.sleep(1.5)
            timestamp: str = datetime.now().strftime(SnapshotManager.TIME_FORMAT)
            self._snapshot_path = self._snapshot_directory / timestamp

        self._snapshot_path.mkdir(parents=True, exist_ok=True)
        self._cleanup_snapshots(64)

        self._copy_project_files("settings.json")  # settings.json
        self._copy_project_files("glossary.csv")  # glossary.csv

        steps: dict = setting.get("steps", {})
        for step_name in StepName.get_ordered_list():  # prompts/ 配下のファイル
            step_config: dict = steps.get(step_name, {})

            src_system = step_config.get("system")
            if src_system is not None:
                self._copy_project_files(src_system)

            src_prompt = step_config.get("prompt")
            if src_prompt is not None:
                self._copy_project_files(src_prompt)

    def save_step_report(self, step_name: StepName, report: dict[str, Any]) -> None:
        # self._snapshot_path にステップのstdoutを保存
        try:
            destination: Path = self._snapshot_path / f"stdout_{step_name}.json"
            save_json_path(destination, report)
        except Exception as e:
            typer.echo(
                f"[warning] {step_name} のレポート保存に失敗 ({destination}): {e}",
                err=True,
            )

    def _copy_project_files(self, project_file: str) -> None:
        source: Path = self._project_path / project_file  # 転送元
        destination: Path = self._snapshot_path / project_file  # 転送先
        try:
            if source.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                # コピー実行（上書き）
                shutil.copy2(source, destination)
        except Exception as e:
            typer.echo(
                f"[warning] {source} → {destination} のバックアップに失敗: {e}",
                err=True,
            )

    def _cleanup_snapshots(self, count: int) -> None:

        if not self._snapshot_directory.exists():
            return

        # snapshots: list[Path] = [p for p in self._snapshot_directory.iterdir() if p.is_dir()]
        # 同じ意味らしい
        snapshots: list[Path] = []
        for p in self._snapshot_directory.iterdir():
            if p.is_dir():
                snapshots.append(p)

        snapshots.sort()  # [古い, ..., 新しい] の順になる

        if len(snapshots) > count:
            # リストの末尾から数えて count 個分を除外して、残りの（古い）部分を全部取り出す
            delete_snapshots = snapshots[:-count]
            # リストのインデックス:
            # [ 0, 1, 2, 3, 4, 5 ] | [ 6, 7, 8, ... , 69 ]
            # <----- 削除対象 -----> | <--- 残したい64個 --->
            #   ※snapshots[:-64]   |    snapshots[-64:]

            for old_path in delete_snapshots:
                try:
                    shutil.rmtree(old_path)
                except Exception as e:
                    typer.echo(
                        f"[warning] 期限切れスナップショットの削除に失敗: {old_path}: {e}",
                        err=True,
                    )

        snapshots = snapshots[-count:]
        self._last_snapshot_path = None
        if len(snapshots) >= 2:
            # -1 は今回追加されたフォルダ
            # -2 は前回追加されたフォルダ
            self._last_snapshot_path = snapshots[-2]

    def save_changes(self, changes: list[dict[str, Any]]) -> None:

        try:
            report: dict[str, Any] = {"config_changes_since_last_run": None}
            if len(changes) > 0:
                report["config_changes_since_last_run"] = changes

            destination: Path = (
                self._snapshot_path / "config_changes_since_last_run.json"
            )
            save_json_path(destination, report)
        except Exception as e:
            typer.echo(
                f"[warning] {self._last_snapshot_path} → {self._snapshot_path} の差分の記録に失敗: {e}",
                err=True,
            )

    def add_settings_changes(
        self,
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        steps: deque[AbstractStep],
        changes: list[dict[str, Any]],
    ) -> None:

        self.append("settings", "input_type", new_file, old_file, changes)
        self.append("settings", "source_language", new_file, old_file, changes)
        self.append("settings", "target_language", new_file, old_file, changes)
        self.append("settings", "language", new_file, old_file, changes)
        self.append("settings", "domain", new_file, old_file, changes)
        self.append("settings", "document_type", new_file, old_file, changes)

        for step in steps:
            step.add_settings_changes(
                self.append,
                self.append_file_change,
                new_file,
                old_file,
                changes,
            )

    def append_file_change(
        self,
        key_path: str,
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        changes: list[dict[str, Any]],
    ) -> None:

        if self._last_snapshot_path is None:
            return

        new_value, old_value = self._resolve_key_path(key_path, new_file, old_file)

        # パスとして有効な値（文字列）が取れているかチェック
        if not isinstance(new_value, str) or not isinstance(old_value, str):
            return

        new_path: Path = self._snapshot_path / new_value
        old_path: Path = self._last_snapshot_path / old_value

        try:
            if new_path.exists() and old_path.exists():
                if new_path.read_bytes() != old_path.read_bytes():
                    changes.append({"file": new_value, "changed": True})

        except Exception as e:
            typer.echo(
                f"[warning] {new_value} の差分検出に失敗: {e}",
                err=True,
            )

    def _resolve_key_path(
        self,
        key_path: str,
        new_file: dict[str, Any],
        old_file: dict[str, Any],
    ) -> tuple[Any, Any]:
        """ドット区切りのキーパスから新旧の値を取得する"""
        keys = key_path.split(".")
        new_value = new_file
        old_value = old_file
        for k in keys:
            if isinstance(new_value, dict):
                new_value = new_value.get(k)
            else:
                new_value = None
            if isinstance(old_value, dict):
                old_value = old_value.get(k)
            else:
                old_value = None
        return new_value, old_value

    def add_glossary_changes(self, changes: list[dict[str, Any]]) -> None:

        if self._snapshot_path is None or self._last_snapshot_path is None:
            return None

        try:
            new_file_path = self._snapshot_path / "glossary.csv"
            old_file_path = self._last_snapshot_path / "glossary.csv"

            if self._get_csv_diff(new_file_path, old_file_path):
                changes.append({"file": "glossary.csv", "changed": True})
        except Exception as e:
            typer.echo(f"[warning] glossary.csv の差分検出に失敗: {e}", err=True)

    def _load_csv_content(self, path: Path) -> set[frozenset]:
        """CSVを読み込み、順序不問の集合として返す"""
        if not path.exists():
            return set()
        with path.open(encoding="utf-8-sig") as f:
            # 各行を (key, value) のタプルにし、それを凍結(frozenset)して集合に入れる
            return {frozenset(row.items()) for row in csv.DictReader(f)}

    def _get_csv_diff(self, new_path: Path, old_path: Path) -> bool:
        """中身に変化があるかどうかだけを判定"""
        new_set = self._load_csv_content(new_path)
        old_set = self._load_csv_content(old_path)

        # 両方なければ変化なし
        if not new_set and not old_set:
            return False

        # 片方だけある、または中身が違えば変化あり
        return new_set != old_set

    def append(
        self,
        file_name: str,
        key_path: str,
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        changes: list[dict[str, Any]],
    ) -> None:

        new_value, old_value = self._resolve_key_path(key_path, new_file, old_file)

        # 値に変化があれば記録
        if new_value != old_value:
            changes.append(
                {
                    "file": f"{file_name}.json",
                    "field": key_path,
                    "from": old_value,
                    "to": new_value,
                }
            )

    def get_setting_files(
        self, file_name: str
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """
        現在のスナップショットと直前のスナップショットから、指定された設定ファイルを読み込む。

        両方のファイルが正常に読み込め、かつ内容に差異がある場合のみ、新旧のデータをタプルで返す。
        どちらかのファイルが存在しない、あるいは内容が同一の場合は None を返す。

        Args:
            file_name (str): 取得対象のファイル名（例: "settings.json"）

        Returns:
            tuple[dict[str, Any], dict[str, Any]] | None:
                (新しい設定, 古い設定) のタプル。比較不要な場合は None。
        """

        # 1. パスの存在確認（ガード）
        if self._snapshot_path is None or self._last_snapshot_path is None:
            return None

        # 2. ファイルの読み込みと存在確認
        new_file = load_json_path(self._snapshot_path / file_name)
        old_file = load_json_path(self._last_snapshot_path / file_name)

        # 3. どちらかが読み込めない（ファイル不在含む）なら比較しない
        if new_file is None or old_file is None:
            return None

        # 4. 内容が同じなら比較の必要なし
        if new_file == old_file:
            return None

        # ここを通過した時だけ、確実な dict のタプルが返る
        return new_file, old_file
