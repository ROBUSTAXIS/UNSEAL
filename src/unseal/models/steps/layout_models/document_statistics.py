import numpy as np
from .page_layout_statistics import PageLyoutStatistics
from pathlib import Path
from PIL import Image
from typing import Any


class DocumentStatistics:
    _project_path: Path

    regions_total: int
    """総region数"""

    counts_by_type: dict[str, int]
    """[ラベル名] = region数"""

    statistics_information: dict[int, PageLyoutStatistics]

    def __init__(self, project_path: Path) -> None:
        self._project_path = project_path
        self.regions_total = 0
        self.counts_by_type = {}
        self.statistics_information = {}

    def set_label_name(self, model_names: dict[int, str]) -> dict[int, str]:
        names: dict[int, str] = {}

        for cls_id, label_name in model_names.items():
            safe_label = label_name.replace(" ", "_")
            names[cls_id] = safe_label
            self.counts_by_type[safe_label] = 0
        return names

    def set_page(
        self,
        page_number: int | None,
        output_json_path: Path,
        page_width: int,
        page_height: int,
    ) -> None:
        if page_number is not None and page_number not in self.statistics_information:
            self.statistics_information[page_number] = PageLyoutStatistics(
                self._project_path, output_json_path, page_width, page_height
            )

    def get_region_count(self, page_number: int) -> int:
        return len(self.statistics_information[page_number].regions)

    def set_region(
        self,
        page_number: int,
        label: str,
        conf: float,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
    ) -> None:

        if page_number in self.statistics_information:
            self.statistics_information[page_number].set_region(
                label, conf, x1, y1, x2, y2
            )
            self.counts_by_type[label] += 1
            self.regions_total += 1

    def set_image(
        self,
        page_number: int,
        path: Path,
        img: Image.Image,
        crop_digit: int,
        margin: int,
    ) -> None:
        if page_number in self.statistics_information:
            self.statistics_information[page_number].set_image(
                path, img, crop_digit, margin
            )

    def expand_horizontal_gaps(
        self, page_number: int, margin: int
    ) -> dict[int, list[dict[str, Any]]]:

        if page_number in self.statistics_information:
            return self.statistics_information[page_number].expand_horizontal_gaps(
                margin
            )

        return {}

    def remove_duplicates(
        self,
        page_number: int,
        line_groups: dict[int, list[dict[str, Any]]],
        iou_threshold: float,
    ) -> None:
        if page_number in self.statistics_information:
            self.statistics_information[page_number].remove_duplicates(
                line_groups, iou_threshold
            )

    def merge_formula_regions(
        self, page_number: int, line_groups: dict[int, list[dict[str, Any]]]
    ) -> None:
        if page_number in self.statistics_information:
            self.statistics_information[page_number].merge_formula_regions(line_groups)

    def save_all(self) -> None:
        for page_number, page_stats in self.statistics_information.items():
            page_stats.save(page_number)

    def get_regions_per_page(self) -> float:
        pages: int = len(self.statistics_information)
        if pages != 0:
            return self.regions_total / len(self.statistics_information)
        return 0

    def get_coverage_ratio_avg(self) -> float:
        array = np.array(self._get_coverage_ratio_list())
        return float(np.mean(array)) if len(array) > 0 else 0.0

    def get_coverage_ratio_stdev(self) -> float:
        array = np.array(self._get_coverage_ratio_list())
        return float(np.std(array)) if len(array) > 0 else 0.0

    def get_overlap_ratio_avg(self) -> float:
        array = np.array(self._get_overlap_ratio_list())
        return float(np.mean(array)) if len(array) > 0 else 0.0

    def get_overlap_ratio_stdev(self) -> float:
        array = np.array(self._get_overlap_ratio_list())
        return float(np.std(array)) if len(array) > 0 else 0.0

    def get_confidence_stdev(self) -> float:
        array = np.array(self._get_confidence_list())
        return float(np.std(array)) if len(array) > 0 else 0.0

    def get_confidence_avg(self) -> float:
        array = np.array(self._get_confidence_list())
        return float(np.mean(array)) if len(array) > 0 else 0.0

    def _get_confidence_list(self) -> list[float]:

        array: list[float] = []

        for page, page_stats in self.statistics_information.items():
            array.extend(page_stats.get_confidence_list())

        return array

    def _get_coverage_ratio_list(self) -> list[float]:
        array: list[float] = []

        for page, page_stats in self.statistics_information.items():
            array.append(page_stats.get_coverage_ratio())

        return array

    def _get_overlap_ratio_list(self) -> list[float]:
        array: list[float] = []

        for page, page_stats in self.statistics_information.items():
            array.append(page_stats.get_overlap_ratio())

        return array
