from typing import Any
from pathlib import Path
from .abstract_region import AbstractRegion

# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class FigureRegion(AbstractRegion):
    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:
        self._image_relative_path = self._region.get("image", "")
        return current_list_number

    def get_result(self) -> dict[str, Any]:
        return {
            "image": self._image_relative_path,
        }

    def get_ocr_count(self) -> int:
        return 0

    def get_skipped_count(self) -> int:
        return 1

    def get_empty_text_count(self) -> int:
        return 0

    def get_math_expression_count(self) -> int:
        return 0

    def get_confidence(self) -> float:
        return 0.0

    def get_characters(self) -> int:
        return 0
