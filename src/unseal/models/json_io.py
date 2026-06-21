import json
from pathlib import Path
from typing import Any


def save_project_json(project_path: Path, filename: str, data: dict[str, Any]) -> None:
    """データをJSONファイルとして保存する。"""

    # 保存先のパス（例: プロジェクトフォルダ直下の manifest.json）
    json_path: Path = project_path / f"{filename}.json"

    save_json_path(json_path, data)


def save_json_path(file_path: Path, data: dict[str, Any]) -> None:
    # 親ディレクトリがなければ作成する、という親切心を追加
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def load_project_json(project_path: Path, filename: str) -> dict[str, Any] | None:
    """JSONファイルを読み込む。"""

    # 保存先のパス（例: プロジェクトフォルダ直下の manifest.json）
    json_path: Path = project_path / f"{filename}.json"

    return load_json_path(json_path)


def load_json_path(file_path: Path) -> dict[str, Any] | None:
    if not file_path.exists():
        return None
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_list_path(file_path: Path, data: list[dict[str, Any]]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def load_list_path(file_path: Path) -> list[dict[str, Any]] | None:
    if not file_path.exists():
        return None
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)
