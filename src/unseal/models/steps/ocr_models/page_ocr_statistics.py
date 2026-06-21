from typing import Any
from pathlib import Path
from .default_region import DefaultRegion
from .figure_region import FigureRegion
from .abstract_region import AbstractRegion
from .formula_caption_region import FormulaCaptionRegion

# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class PageOCRStatistics:
    _project_path: Path
    output_path: Path
    _ocr_regions: list[AbstractRegion]

    def __init__(self, project_path: Path, output_path: Path):
        self._project_path = project_path
        self.output_path = output_path
        self._ocr_regions = []

    def set_regions(self, regions: list[dict[str, Any]]) -> None:
        for region in regions:
            region_type: str = region.get("region_type", "")
            if region_type == "table":
                for cell in region.get("table_structure", {}).get("cells", []):
                    self._ocr_regions.append(DefaultRegion(self._project_path, cell))
            elif region_type == "figure":
                self._ocr_regions.append(FigureRegion(self._project_path, region))
            elif region_type == "formula_caption":
                self._ocr_regions.append(
                    FormulaCaptionRegion(self._project_path, region)
                )
            else:
                self._ocr_regions.append(DefaultRegion(self._project_path, region))

    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:

        for result in self._ocr_regions:
            current_list_number = result.read_text(det, rec, current_list_number)
        return current_list_number

    def get_result(self, page_number: int) -> dict[str, Any]:

        page_result: list[dict[str, Any]] = []
        for result in self._ocr_regions:
            page_result.append(result.get_result())

        return {
            "page_number": page_number,
            "results": page_result,
        }

    def get_ocr_count(self) -> int:
        return sum(r.get_ocr_count() for r in self._ocr_regions)

    def get_skipped_count(self) -> int:
        return sum(r.get_skipped_count() for r in self._ocr_regions)

    def get_empty_text_count(self) -> int:
        return sum(r.get_empty_text_count() for r in self._ocr_regions)

    def get_math_expression_count(self) -> int:
        return sum(r.get_math_expression_count() for r in self._ocr_regions)

    def get_confidences(self) -> list[float]:
        return [r.get_confidence() for r in self._ocr_regions if r.get_ocr_count() == 1]

    def get_characters(self) -> int:
        return sum(r.get_characters() for r in self._ocr_regions)
