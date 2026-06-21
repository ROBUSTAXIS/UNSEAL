import typer
import re
from PIL import Image
from typing import Optional
from pathlib import Path
from ..enums import InputType, StepStatus
from typing import Any
from .base_initializer import AbstractInitializer


class ImageModeInitializer(AbstractInitializer):
    def __init__(self, target: Path, output: Optional[Path], standalone: bool):
        super().__init__(target, output, standalone, InputType.IMAGES)

    def _validate_project_path(self) -> bool:
        return self.project_path.resolve() != self._target.resolve()

    @staticmethod
    def _natural_keys(path: Path) -> list[int | str]:
        """自然ソート用のキーを生成する"""

        return [
            int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", path.name)
        ]

    def _get_target_files(self) -> list[Path]:

        images: list[Path]

        target_exts = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}

        if self._target.exists():
            images = [
                p
                for p in self._target.rglob("*")
                if p.is_file() and p.suffix.lower() in target_exts
            ]
        else:
            images = []

        # 自然ソートを適用
        images.sort(key=self._natural_keys)
        return images

    def copy_target_files(self) -> int:

        # 保存先ディレクトリを作成（存在してもOKにする）
        destination = self.project_path / "image_source"
        destination.mkdir(parents=True, exist_ok=True)

        images: list[Path] = self._get_target_files()
        total = len(images)

        format: int = len(str(total))

        # 10枚以上なら進捗を表示するフラグ
        show_progress = total >= 10
        for i, image in enumerate(images, start=1):
            # 進捗表示
            if show_progress:
                # パーセント計算
                percent = int((i / total) * 100)
                # \r で上書き、行の残りを消去しながら進捗を表示
                typer.secho(
                    f"\r画像をコピー中... {percent}% ({i}/{total})", fg="cyan", nl=False
                )

            # 新しいファイル名の生成 (例: 001.jpg, 002.png)
            # zfill(3) で 001, 002 のように3桁揃えにする

            new_name = f"page_{str(i).zfill(format)}.png"
            with Image.open(image) as img:
                img.save(destination / new_name)

        # 最後に表示を整える
        if show_progress:
            typer.echo("")  # 改行

        typer.secho(
            f"完了: {total}枚の画像を {destination.name} に保存しました。", fg="green"
        )

        return total

    def _get_imaging_status(self, src_pages: int, completed_at: str) -> dict[str, Any]:
        return {
            "status": StepStatus.COMPLETED,
            "completed_at": completed_at,
            "summary": {
                "pages_generated": src_pages,
            },
        }

    def _get_report_target_key(self) -> str:
        return "input_images"

    def _get_report_next_step(self) -> str:
        return "layout"
