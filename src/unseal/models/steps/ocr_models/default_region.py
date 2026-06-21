from typing import Any
from pathlib import Path
from .abstract_region import AbstractRegion


# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class DefaultRegion(AbstractRegion):
    _text: str
    _confidence: float

    def __init__(self, project_path: Path, region: dict[str, Any]):
        super().__init__(project_path, region)
        self._text = ""
        self._confidence = 0

    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:
        return self._read_text_default(det, rec, current_list_number)

    def _read_text_default(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:
        self._image_relative_path = self._region.get("image", "")
        if self._image_relative_path:
            image_path: Path = self._project_path / self._image_relative_path
            lines, confidence = self._ocr_img(image_path, det, rec)

            text, current_list_number = self._join_text(lines, current_list_number)

            region_type: str = self._region.get("region_type", "")

            if region_type == "title":
                text = text.replace("<b>", "").replace("</b>", "")
            else:
                text = text.replace("<b>", "**").replace("</b>", "**")

            text = text.replace("<i>", "*").replace("</i>", "*")
            text = text.replace("<u>", "").replace("</u>", "")
            text = text.replace("<sub>", "$_{").replace("</sub>", "}$")
            text = text.replace("<sup>", "$^{").replace("</sup>", "}$")

            text = text.replace('<math display="block">', "<math>")

            self._text = text
            self._confidence = confidence

        return current_list_number

    def get_result(self) -> dict[str, Any]:
        return {
            "image": self._image_relative_path,
            "text": self._text,
            "confidence": self._confidence,
        }

    def get_ocr_count(self) -> int:
        return 1

    def get_skipped_count(self) -> int:
        return 0

    def get_empty_text_count(self) -> int:
        return 1 if self._text == "" else 0

    def get_math_expression_count(self) -> int:
        return self._text.count("<math>")

    def get_confidence(self) -> float:
        return self._confidence

    def get_characters(self) -> int:
        return len(self._text)
