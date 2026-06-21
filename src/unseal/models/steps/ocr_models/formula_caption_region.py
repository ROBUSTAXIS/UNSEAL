from typing import Any
from pathlib import Path
from .default_region import DefaultRegion

# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class FormulaCaptionRegion(DefaultRegion):
    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)

    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:
        new_current_list_number: int = self._read_text_default(
            det, rec, current_list_number
        )

        if self._confidence < 0.64:
            self._text = ""
            new_current_list_number = current_list_number
        return new_current_list_number
