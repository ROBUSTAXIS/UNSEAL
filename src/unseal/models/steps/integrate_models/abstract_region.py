from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any


class AbstractRegion(ABC):
    region: dict[str, Any]

    def __init__(self, layout_region: dict[str, Any]):
        self.region = layout_region

    @abstractmethod
    def bind_ocr(self, ocr_map: dict[str, Any]) -> None:
        pass

    @abstractmethod
    def merge(self, feature: list[AbstractRegion]) -> None:
        pass

    @abstractmethod
    def create_headline_leveling_content(self, id: int) -> dict[str, Any]:
        pass

    @abstractmethod
    def apply_heading_levels(self, headline_level: dict[int, int]) -> None:
        pass

    @abstractmethod
    def set_headline_level_information(
        self,
        page_number: int,
        latest_headline_depth: int,
        headline_level: dict[int, list[str]],
        warnings: list[str],
    ) -> int:
        pass

    def region_type(self) -> str:
        return self.region.get("region_type", "")

    def _get_min_x(self) -> int:
        """bbox.upper_left.x"""
        return self.region.get("bbox", {}).get("upper_left", {}).get("x", 0)

    def _set_min_x(self, value: int) -> None:
        self.region["bbox"]["upper_left"]["x"] = value

    def _get_min_y(self) -> int:
        """bbox.upper_left.y"""
        return self.region.get("bbox", {}).get("upper_left", {}).get("y", 0)

    def _set_min_y(self, value: int) -> None:
        self.region["bbox"]["upper_left"]["y"] = value

    def _get_max_x(self) -> int:
        """bbox.lower_right.x"""
        return self.region.get("bbox", {}).get("lower_right", {}).get("x", 0)

    def _set_max_x(self, value: int) -> None:
        self.region["bbox"]["lower_right"]["x"] = value

    def _get_max_y(self) -> int:
        """bbox.lower_right.y"""
        return self.region.get("bbox", {}).get("lower_right", {}).get("y", 0)

    def _set_max_y(self, value: int) -> None:
        self.region["bbox"]["lower_right"]["y"] = value

    def _get_bbox_height(self) -> int:
        return self._get_max_y() - self._get_min_y()

    def __eq__(self, other):
        # 同じかどうかを判定（座標と型が一致するかなど）
        if not isinstance(other, AbstractRegion):
            return False
        return (self._get_min_y() == other._get_min_y()) and (
            self._get_min_x() == other._get_min_x()
        )

    def __lt__(self, other: "AbstractRegion") -> bool:
        """ソート順（<）の定義"""
        if not isinstance(other, AbstractRegion):
            return NotImplemented

        # 1. まずは Y 座標（上端）で比較
        if self._get_min_y() != other._get_min_y():
            return self._get_min_y() < other._get_min_y()

        # 2. Y が同じなら X 座標（左端）で比較
        return self._get_min_x() < other._get_min_x()

    def overlap(self, other: "AbstractRegion") -> bool:
        return not (
            self._get_min_x() > other._get_max_x()  # 相手の右
            or self._get_max_x() < other._get_min_x()  # 相手の左
            or self._get_min_y() > other._get_max_y()  # 相手の下
            or self._get_max_y() < other._get_min_y()  # 相手の上
        )
