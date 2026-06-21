import numpy as np
from typing import Any
from pathlib import Path
from .page_ocr_statistics import PageOCRStatistics
from ...json_io import load_json_path, save_json_path
from typing import Callable

# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class DocumentStatistics:
    _project_path: Path
    _page_statistics: dict[int, PageOCRStatistics]

    ProgressCallback = Callable[[int, int, bool], None]

    def __init__(self, project_path: Path):
        self._project_path = project_path
        self._page_statistics = {}

    def load_page_statistics(self, input_path: Path, output_path: Path) -> None:

        layout_analysis: dict[str, Any] | None = load_json_path(input_path)

        if layout_analysis is not None:
            page_number: int = layout_analysis.get("page_number", -1)

            if page_number > 0:
                if page_number not in self._page_statistics:
                    self._page_statistics[page_number] = PageOCRStatistics(
                        self._project_path, output_path
                    )

                regions: list[dict[str, Any]] = layout_analysis.get("regions", [])
                self._page_statistics[page_number].set_regions(regions)

    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        progress_callback: ProgressCallback | None = None,
    ) -> None:

        total_target: int = len(self._page_statistics)
        page_count: int = 0

        current_list_number: int = 0
        for page_number, pageOCRStatistic in self._page_statistics.items():
            page_count += 1

            # 3. コールバックが渡されている場合のみ実行する安全な共通化
            if progress_callback is not None:
                # 呼び出し側が望む（total, count, bool）のシグネチャで実行
                progress_callback(total_target, page_count, False)

            current_list_number = pageOCRStatistic.read_text(
                det, rec, current_list_number
            )

    def save_page_statistics(self) -> None:

        for page_number, pageOCRStatistic in self._page_statistics.items():
            ocr_data: dict[str, Any] = pageOCRStatistic.get_result(page_number)
            save_json_path(pageOCRStatistic.output_path, ocr_data)

    def get_page_statistics(self) -> dict[int, PageOCRStatistics]:
        return self._page_statistics

    def get_pages_processed(self) -> int:
        return len(self._page_statistics)

    def get_ocr_count(self) -> int:
        return sum(p.get_ocr_count() for p in self._page_statistics.values())

    def get_skipped_count(self) -> int:
        return sum(p.get_skipped_count() for p in self._page_statistics.values())

    def get_empty_text_count(self) -> int:
        return sum(p.get_empty_text_count() for p in self._page_statistics.values())

    def get_math_expression_count(self) -> int:
        return sum(
            p.get_math_expression_count() for p in self._page_statistics.values()
        )

    def _get_confidences(self) -> list[float]:
        result: list[float] = []
        for p in self._page_statistics.values():
            result.extend(p.get_confidences())
        return result

    def get_confidence_avg(self) -> float:
        array = np.array(self._get_confidences())
        return float(np.mean(array)) if len(array) > 0 else 0.0

    def get_confidence_stdev(self) -> float:
        array = np.array(self._get_confidences())
        return float(np.std(array)) if len(array) > 0 else 0.0

    def get_characters(self) -> int:
        return sum(p.get_characters() for p in self._page_statistics.values())
