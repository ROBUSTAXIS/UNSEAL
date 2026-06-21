import numpy as np
from typing import Any
from pathlib import Path
from PIL import Image
from ...json_io import save_json_path
from ..common_models.step_directory_utility import DirectoryName

# surya
from surya.table_rec import TableRecPredictor


class PageLyoutStatistics:
    _project_path: Path
    output_json_path: Path
    regions: list[dict[str, Any]]
    """
    ページ番号,region情報
    
    region情報:
        "region_type": "title",
        "confidence": 0.95,
        "bbox": {
            "upper_left": { "x": 100, "y": 50 },
            "lower_right": { "x": 500, "y": 90 }
        },
        "image": "crops/page_001/region_000.png"

    """

    img_width: int
    img_height: int

    covered_pixels: int
    overlap_pixels: int

    def __init__(
        self,
        project_path: Path,
        output_json_path: Path,
        page_width: int,
        page_height: int,
    ) -> None:
        self._project_path = project_path
        self.output_json_path = output_json_path
        self.regions = []
        self.img_width = page_width
        self.img_height = page_height
        self.covered_pixels = 0
        self.overlap_pixels = 0

    def _find(self, parent: list[int], i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def _union(self, parent: list[int], a: int, b: int) -> None:
        ra, rb = self._find(parent, a), self._find(parent, b)
        if ra != rb:
            parent[ra] = rb

    def expand_horizontal_gaps(self, margin: int) -> dict[int, list[dict[str, Any]]]:
        """隣接領域間の水平方向の隙間を等分し、bboxを拡張する。

        目的: YOLO が検出した bbox が狭く、テキストが切れるのを防ぐ。
              拡張後の bbox で crop することで、OCR に渡す画像を広げる。
              set_image が crop 時にさらに box_margin を加算するため、
              ここでは中点まで拡張するだけでよい。

        処理:
            1. 拡張対象の領域を抽出（table, figure は対象外）
            2. y方向の重なりが margin を超える領域を Union-Find で同一行にグループ化
               （margin 以下の微小な重なりはノイズとして無視）
            3. 各グループ内で x1 昇順にソート
            4. 隣接ペアの隙間を中点で等分し、bbox を拡張
               - グループの左端の領域: x1 を 0 まで拡張
               - グループの右端の領域: x2 を img_width まで拡張
        """

        try:
            # 1. 拡張対象の領域を抽出
            skip_types = ("table", "figure")
            target_regions = [
                r for r in self.regions if r["region_type"] not in skip_types
            ]

            # 2. y方向の重なりでグループ化（Union-Find）
            line_groups: dict[int, list[dict[str, Any]]] = self.create_line_group(
                margin, target_regions
            )

            if len(line_groups) == 0:
                return line_groups

            # 3. 各グループ内でソート
            line_groups_left = {
                k: sorted(v.copy(), key=lambda r: r["bbox"]["upper_left"]["x"])
                for k, v in line_groups.items()
            }

            line_groups_right = {
                k: sorted(v.copy(), key=lambda r: r["bbox"]["lower_right"]["x"])
                for k, v in line_groups.items()
            }

            # for group in line_groups.values():
            #     group.sort(key=lambda r: r["bbox"]["upper_left"]["x"])

            # 4. 隣接ペアの隙間を等分
            self._expand_region(line_groups_left, line_groups_right)

            return line_groups
        except Exception as e:
            raise RuntimeError("領域の拡張処理に失敗しました") from e

    def remove_duplicates(
        self, line_groups: dict[int, list[dict[str, Any]]], iou_threshold: float
    ) -> None:

        containment_threshold: float = 0.8
        remove_set: set[int] = set()

        for group in line_groups.values():
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    remove_target = self._calc_overlap(
                        group[i], group[j], iou_threshold, containment_threshold
                    )
                    if remove_target is not None:
                        remove_set.add(id(remove_target))

        self.regions = [r for r in self.regions if id(r) not in remove_set]

    def merge_formula_regions(
        self, line_groups: dict[int, list[dict[str, Any]]]
    ) -> None:
        """isolate_formula と同じ行グループの formula_caption を統合する。

        formula_caption の bbox を isolate_formula にマージし、
        formula_caption を regions から除去する。
        """
        remove_set: set[int] = set()

        for group in line_groups.values():
            # グループ内の isolate_formula を探す
            formulas = [r for r in group if r["region_type"] == "isolate_formula"]
            captions = [r for r in group if r["region_type"] == "formula_caption"]

            if not formulas or not captions:
                continue

            # 各 caption を最も Y が近い formula にマージ
            for caption in captions:
                cap_cy = (
                    caption["bbox"]["upper_left"]["y"]
                    + caption["bbox"]["lower_right"]["y"]
                ) // 2

                best_formula = min(
                    formulas,
                    key=lambda f: abs(
                        (f["bbox"]["upper_left"]["y"] + f["bbox"]["lower_right"]["y"])
                        // 2
                        - cap_cy
                    ),
                )

                # bbox を和集合にマージ
                best_formula["bbox"]["upper_left"]["x"] = min(
                    best_formula["bbox"]["upper_left"]["x"],
                    caption["bbox"]["upper_left"]["x"],
                )
                best_formula["bbox"]["upper_left"]["y"] = min(
                    best_formula["bbox"]["upper_left"]["y"],
                    caption["bbox"]["upper_left"]["y"],
                )
                best_formula["bbox"]["lower_right"]["x"] = max(
                    best_formula["bbox"]["lower_right"]["x"],
                    caption["bbox"]["lower_right"]["x"],
                )
                best_formula["bbox"]["lower_right"]["y"] = max(
                    best_formula["bbox"]["lower_right"]["y"],
                    caption["bbox"]["lower_right"]["y"],
                )

                remove_set.add(id(caption))

        self.regions = [r for r in self.regions if id(r) not in remove_set]

    def _calc_overlap(
        self,
        region_a: dict[str, Any],
        region_b: dict[str, Any],
        iou_threshold: float,
        containment_threshold: float,
    ) -> dict[str, Any] | None:
        """2つのリージョンの重複を判定し、除去対象を返す。

        - IoU > 閾値: bbox を和集合にマージし、confidence が高い方に統合。低い方を返す
        - 包含率 > 閾値: bbox を和集合にマージし、面積が大きい方に統合。小さい方を返す
        - どちらも該当しない場合: None
        """
        a_x1 = region_a["bbox"]["upper_left"]["x"]
        a_y1 = region_a["bbox"]["upper_left"]["y"]
        a_x2 = region_a["bbox"]["lower_right"]["x"]
        a_y2 = region_a["bbox"]["lower_right"]["y"]

        b_x1 = region_b["bbox"]["upper_left"]["x"]
        b_y1 = region_b["bbox"]["upper_left"]["y"]
        b_x2 = region_b["bbox"]["lower_right"]["x"]
        b_y2 = region_b["bbox"]["lower_right"]["y"]

        inter_x1 = max(a_x1, b_x1)
        inter_y1 = max(a_y1, b_y1)
        inter_x2 = min(a_x2, b_x2)
        inter_y2 = min(a_y2, b_y2)

        inter_area = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        if inter_area == 0:
            return None

        area_a = (a_x2 - a_x1) * (a_y2 - a_y1)
        area_b = (b_x2 - b_x1) * (b_y2 - b_y1)
        union_area = area_a + area_b - inter_area
        min_area = min(area_a, area_b)

        iou = inter_area / union_area if union_area > 0 else 0.0
        if iou > iou_threshold:
            # IoU: bbox を和集合にマージし、confidence が高い方に統合
            keep, remove = (
                (region_a, region_b)
                if region_a["confidence"] >= region_b["confidence"]
                else (region_b, region_a)
            )
            keep["bbox"]["upper_left"]["x"] = min(a_x1, b_x1)
            keep["bbox"]["upper_left"]["y"] = min(a_y1, b_y1)
            keep["bbox"]["lower_right"]["x"] = max(a_x2, b_x2)
            keep["bbox"]["lower_right"]["y"] = max(a_y2, b_y2)

            return remove

        containment = inter_area / min_area if min_area > 0 else 0.0
        if containment > containment_threshold:
            # 包含: bbox をマージし、面積が大きい方に統合
            keep, remove = (
                (region_b, region_a) if area_a <= area_b else (region_a, region_b)
            )
            keep["bbox"]["upper_left"]["x"] = min(a_x1, b_x1)
            keep["bbox"]["upper_left"]["y"] = min(a_y1, b_y1)
            keep["bbox"]["lower_right"]["x"] = max(a_x2, b_x2)
            keep["bbox"]["lower_right"]["y"] = max(a_y2, b_y2)

            return remove

        return None

    def _expand_region(
        self,
        line_groups_left: dict[int, list[dict[str, Any]]],
        line_groups_right: dict[int, list[dict[str, Any]]],
    ):

        expand_rate: float = 0.2

        width_map: dict[int, int] = {}
        for group_id, group in line_groups_left.items():
            for region in group:
                width: int = (
                    region["bbox"]["lower_right"]["x"]
                    - region["bbox"]["upper_left"]["x"]
                )
                width_map[id(region)] = width

        for group_id, group in line_groups_left.items():
            target: dict[str, Any] = group[0]
            width: int = width_map[id(target)]
            expand_limit: int = int(width * expand_rate)

            new_x1: int = max(target["bbox"]["upper_left"]["x"] - expand_limit, 0)
            target["bbox"]["upper_left"]["x"] = new_x1

        for group_id, group in line_groups_right.items():
            target: dict[str, Any] = group[-1]
            width: int = width_map[id(target)]
            expand_limit: int = int(width * expand_rate)

            new_x2: int = min(
                target["bbox"]["lower_right"]["x"] + expand_limit, self.img_width
            )
            target["bbox"]["lower_right"]["x"] = new_x2

            # for r in group:
            #     x1 = r["bbox"]["upper_left"]["x"]
            #     x2 = r["bbox"]["lower_right"]["x"]
            #     sys.stderr.write(f"    after:  {r['region_type']} x1={x1} x2={x2}\n")
            #     if x2 < x1:
            #         sys.stderr.write(f"    *** ERROR: x2 < x1 ***\n")

    def create_line_group(
        self, margin: int, target_regions: list[dict[str, Any]]
    ) -> dict[int, list[dict[str, Any]]]:
        region_count: int = len(target_regions)

        if region_count == 0:
            return {}

        group_map: list[int] = list(range(region_count))

        for i in range(region_count):
            for j in range(i + 1, region_count):
                # y方向の重なり量を計算
                y1_i = target_regions[i]["bbox"]["upper_left"]["y"]
                y2_i = target_regions[i]["bbox"]["lower_right"]["y"]
                y1_j = target_regions[j]["bbox"]["upper_left"]["y"]
                y2_j = target_regions[j]["bbox"]["lower_right"]["y"]

                overlap_y = min(y2_i, y2_j) - max(y1_i, y1_j)
                if overlap_y > margin:
                    self._union(group_map, i, j)

        # 行グループごとに集める
        line_groups: dict[int, list[dict[str, Any]]] = {}
        for i in range(region_count):
            root = self._find(group_map, i)
            if root not in line_groups:
                line_groups[root] = []
            line_groups[root].append(target_regions[i])
        return line_groups

    def save(self, page_number: int) -> None:
        layout_analysis = {
            "page_number": page_number,
            "regions": self.regions,
        }
        save_json_path(self.output_json_path, layout_analysis)

    def set_region(
        self,
        label: str,
        conf: float,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
    ) -> None:

        region_information: dict[str, Any] = {
            "region_type": label,
            "confidence": conf,
            "bbox": {
                "upper_left": {
                    "x": x1,
                    "y": y1,
                },
                "lower_right": {
                    "x": x2,
                    "y": y2,
                },
            },
            "image": None,
        }

        self.regions.append(region_information)

    def set_image(
        self, path: Path, img: Image.Image, crop_digit: int, margin: int
    ) -> None:

        directory: str = f"{DirectoryName.CROPS}/{path.stem}"
        img_count: int = 1
        for region in self.regions:
            image: str = f"{directory}/region_{(img_count):0{crop_digit}d}.png"
            # crop() は (left, top, right, bottom) のタプルを受け取る

            x1: int = region.get("bbox", {}).get("upper_left", {}).get("x", -1)
            y1: int = region.get("bbox", {}).get("upper_left", {}).get("y", -1)
            x2: int = region.get("bbox", {}).get("lower_right", {}).get("x", -1)
            y2: int = region.get("bbox", {}).get("lower_right", {}).get("y", -1)

            if x1 >= 0 and y1 >= 0 and x2 >= 0 and y2 >= 0:
                cropped_img = img.crop(
                    (
                        max(x1 - margin, 0),
                        max(y1 - margin, 0),
                        min(x2 + margin, img.width),
                        min(y2 + margin, img.height),
                    )
                )
                # 切り出した画像を保存
                image_path: Path = self._project_path / image
                image_path.parent.mkdir(parents=True, exist_ok=True)
                cropped_img.save(image_path)

                region["image"] = image

                img_count += 1

    def compute_pixels(self) -> None:
        canvas = np.zeros((self.img_height, self.img_width), dtype=np.uint8)
        for region in self.regions:
            x1, y1 = (
                region["bbox"]["upper_left"]["x"],
                region["bbox"]["upper_left"]["y"],
            )
            x2, y2 = (
                region["bbox"]["lower_right"]["x"],
                region["bbox"]["lower_right"]["y"],
            )
            canvas[y1:y2, x1:x2] += 1

        self.covered_pixels = int(np.count_nonzero(canvas))  # 1回以上塗られた
        self.overlap_pixels = int(np.sum(canvas >= 2))  # 2回以上塗られた

    def recognize_table_structure(
        self, table_predictor: TableRecPredictor, padding: int
    ) -> None:

        for region in self.regions:
            if region.get("region_type") == "table":
                image_relative_path: str | None = region.get("image", None)
                if image_relative_path is not None:
                    image_path: Path = self._project_path / image_relative_path
                    if image_path.exists():
                        with Image.open(image_path) as table_img:
                            table_results = table_predictor([table_img])
                            for result in table_results:
                                rows: list[dict[str, Any]] = (
                                    self._create_table_rows_data(result.rows)
                                )
                                columns: list[dict[str, Any]] = (
                                    self._create_table_columns_data(result.cols)
                                )
                                cells: list[dict[str, Any]] = (
                                    self._create_table_cells_data(
                                        image_path,
                                        table_img,
                                        image_relative_path,
                                        padding,
                                        result.cells,
                                    )
                                )
                                region["table_structure"] = {
                                    "rows": rows,
                                    "columns": columns,
                                    "cells": cells,
                                }

    def _create_table_cells_data(
        self,
        image_path: Path,
        table_img,
        image_relative_path: str,
        padding: int,
        result_cells,
    ) -> list[dict[str, Any]]:
        array = []
        cell_dir = image_path.parent / image_path.stem  # crops/page_001/region_003/
        cell_dir.mkdir(parents=True, exist_ok=True)

        for cell in result_cells:
            cell_image_name = f"cell_{cell.row_id}_{cell.col_id}.png"
            cell_image_path = cell_dir / cell_image_name
            cell_rel = f"{image_relative_path.replace('.png', '')}/{cell_image_name}"

            # cell.polygon から bbox を算出して切り出し
            xs = [p[0] for p in cell.polygon]
            ys = [p[1] for p in cell.polygon]
            x1 = min(xs) + padding
            y1 = min(ys) + padding
            x2 = max(xs) - padding
            y2 = max(ys) - padding
            # padding がセルサイズを超える場合は padding なしにフォールバック
            if x1 >= x2 or y1 >= y2:
                x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
            cropped = table_img.crop((x1, y1, x2, y2))
            cropped.save(cell_image_path)  # 切り出し画像の保存

            array.append(
                {
                    "row_id": cell.row_id,
                    "col_id": cell.col_id,
                    "row_span": cell.rowspan,
                    "col_span": cell.colspan,
                    "is_header": cell.is_header,
                    "image": cell_rel,
                }
            )
        return array

    def _create_table_columns_data(self, result_cols) -> list[dict[str, Any]]:
        array: list[dict[str, Any]] = []
        for col in result_cols:
            array.append(
                {
                    "id": col.col_id,
                    "polygon": [{"x": p[0], "y": p[1]} for p in col.polygon],
                    "is_header": col.is_header,
                }
            )
        return array

    def _create_table_rows_data(self, result_rows) -> list[dict[str, Any]]:
        array: list[dict[str, Any]] = []
        for row in result_rows:
            array.append(
                {
                    "id": row.row_id,
                    "polygon": [{"x": p[0], "y": p[1]} for p in row.polygon],
                    "is_header": row.is_header,
                }
            )
        return array

    def get_coverage_ratio(self) -> float:
        if self.img_width != 0 and self.img_height != 0:
            return self.covered_pixels / (self.img_width * self.img_height)
        return 1

    def get_overlap_ratio(self) -> float:
        if self.covered_pixels != 0:
            return self.overlap_pixels / self.covered_pixels
        return 1

    def get_confidence_list(self) -> list[float]:
        return [r["confidence"] for r in self.regions]

    def count_low_confidence(self, threshold: float) -> int:
        # 閾値以下のときに True (1) になるので、その合計を出す
        return sum(1 for r in self.regions if r["confidence"] < threshold)
