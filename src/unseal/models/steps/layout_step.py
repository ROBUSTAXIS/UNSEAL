import re
import sys
import numpy as np
from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName
from PIL import Image
from .layout_models.document_statistics import DocumentStatistics
from ..ollama_client import OllamaClient

# DocLayout-YOLO
import torch
import functools
import ultralytics.nn.tasks
from huggingface_hub import hf_hub_download
from doclayout_yolo import YOLOv10

# surya
from surya.table_rec import TableRecPredictor


class LayoutStep(AbstractStep):
    _image_source_directory: Path
    """イメージの格納パス"""

    _layout_analysis_directory: Path
    """中間データの出力先パス"""

    _crops_directory: Path
    """中間データの出力先パス"""

    __repo_id: str = "juliozhao/DocLayout-YOLO-DocStructBench"
    __filename: str = "doclayout_yolo_docstructbench_imgsz1024.pt"

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.LAYOUT)

        self._image_source_directory = project_dir / DirectoryName.IMAGE_SOURCE
        self._layout_analysis_directory = project_dir / DirectoryName.LAYOUT_ANALYSIS
        self._crops_directory = project_dir / DirectoryName.CROPS

        # YOLOv10DetectionModel のエイリアス作成
        #   filepath = hf_hub_download(...,filename="xxx.pt",
        #   model = YOLOv10(filepath)
        #   これを実行すると Pythonが .pt ファイルを読み込みに行く
        #   ファイルを読み込む際に内部で YOLOv10DetectionModel をロードしに行く
        #   PythonはPCにインストールされている ultralytics ライブラリの中を探しに行く。
        #   公式の ultralytics には、YOLOv10DetectionModel クラスはない
        #   そこで ultralytics.nn.tasks の中に YOLOv10DetectionModel がない場合は
        #       ultralytics.nn.tasks.DetectionModel が YOLOv10DetectionModel として振る舞うように設定
        #       これによって警告を抑制する
        if not hasattr(ultralytics.nn.tasks, "YOLOv10DetectionModel"):
            setattr(
                ultralytics.nn.tasks,
                "YOLOv10DetectionModel",
                ultralytics.nn.tasks.DetectionModel,
            )

        # torch.load のセキュリティ制限の解除
        torch.load = functools.partial(torch.load, weights_only=False)

    def _get_cleanup_path(self) -> list[Path]:
        return [self._layout_analysis_directory, self._crops_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:

        info: DocumentStatistics = DocumentStatistics(self._project_path)

        self.YOLO_phase(info, manifest)
        self.table_structure_phase(info)

        info.save_all()

        self.create_information(info)

    def create_information(self, info: DocumentStatistics) -> None:
        regions_per_page: float = info.get_regions_per_page()

        coverage_ratio_avg: float = info.get_coverage_ratio_avg()
        coverage_ratio_stdev: float = info.get_coverage_ratio_stdev()

        overlap_ratio_avg: float = info.get_overlap_ratio_avg()
        overlap_ratio_stdev: float = info.get_overlap_ratio_stdev()

        confidence_avg: float = info.get_confidence_avg()
        confidence_stdev: float = info.get_confidence_stdev()

        sigma: float = self._get_target_setting("anomaly_sigma")
        coverage_ratio_min_threshold: float = (
            coverage_ratio_avg - coverage_ratio_stdev * sigma
        )
        overlap_ratio_max_threshold: float = (
            overlap_ratio_avg + overlap_ratio_stdev * sigma
        )
        confidence_min_threshold: float = confidence_avg - confidence_stdev * sigma

        warnings: list[str] = []
        low_confidence_count: int = 0
        anomaly_pages: int = 0

        for page_number, page_stats in info.statistics_information.items():
            page_coverage: float = page_stats.get_coverage_ratio()
            page_overlap: float = page_stats.get_overlap_ratio()
            is_anomaly: bool = False
            if page_coverage < coverage_ratio_min_threshold:
                warnings.append(
                    f"page {page_number}: coverage_ratio={page_coverage:.2f}（平均{coverage_ratio_avg:.2f}、{sigma}σ外）"
                )
                is_anomaly = True
            if page_overlap > overlap_ratio_max_threshold:
                warnings.append(
                    f"page {page_number}: overlap_ratio={page_overlap:.2f}（平均{overlap_ratio_avg:.2f}、{sigma}σ外）"
                )
                is_anomaly = True
            # low_confidence のページ集中
            page_low_count = page_stats.count_low_confidence(confidence_min_threshold)
            if page_low_count > 0:
                low_confidence_count += page_low_count
                warnings.append(
                    f"page {page_number}: low_confidence {page_low_count}件"
                )
                is_anomaly = True
            if is_anomaly:
                anomaly_pages += 1

        # manifest summary
        self.step_result_manifest["summary"] = {
            "total_regions": info.regions_total,
            "by_type": info.counts_by_type,
            "regions_per_page": regions_per_page,
            "avg_coverage_ratio": coverage_ratio_avg,
            "avg_overlap_ratio": overlap_ratio_avg,
            "avg_confidence": confidence_avg,
            "confidence_stdev": confidence_stdev,
            "low_confidence_count": low_confidence_count,
            "anomaly_pages": anomaly_pages,
            "warnings": warnings,
        }

        # report (stdout)
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "total_regions": info.regions_total,
            "avg_confidence": confidence_avg,
            "confidence_stdev": confidence_stdev,
            "low_confidence_count": low_confidence_count,
            "anomaly_pages": anomaly_pages,
            "warnings": warnings,
            "summary": f"レイアウト解析が完了。検出領域数:{info.regions_total} 異常値ページ:{anomaly_pages}件",
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
        }

    def table_structure_phase(self, info: DocumentStatistics) -> None:

        table_predictor: TableRecPredictor = TableRecPredictor()
        table_predictor.disable_tqdm = True

        self._progress_table(info, False)

        padding: int = self._get_target_setting("cell_padding")
        for page_number, page_stats in info.statistics_information.items():
            page_stats.recognize_table_structure(table_predictor, padding)

        del table_predictor
        torch.cuda.empty_cache()

        self._progress_table(info, True)

    def _progress_table(self, info: DocumentStatistics, done: bool):
        table_count = sum(
            1
            for ps in info.statistics_information.values()
            if any(r.get("region_type") == "table" for r in ps.regions)
        )
        if table_count > 0:
            if done:
                sys.stderr.write(" done\n")
            else:
                sys.stderr.write(
                    f"\r[{self.step_name}] table structure recognition ({table_count} tables)"
                )
            sys.stderr.flush()

    def YOLO_phase(self, info: DocumentStatistics, manifest: dict[str, Any]) -> None:
        # --- モデルロード ---
        inference_device = "cuda" if torch.cuda.is_available() else "cpu"

        filepath = hf_hub_download(
            repo_id=self.__repo_id,
            filename=self.__filename,
        )

        model = YOLOv10(filepath)
        model.to(inference_device)

        # ---  画像解析 (推論) ---
        image_paths = sorted(self._image_source_directory.glob("*.png"))

        params = {
            "device": inference_device,
            "imgsz": self._get_target_setting("imgsz"),
            "conf": self._get_target_setting("conf"),
            "iou": self._get_target_setting("iou"),
            "verbose": False,
        }

        self.step_result_manifest["summary"] = {
            "total_regions": info.regions_total,
            "by_type": info.counts_by_type,
        }
        self.report["total_regions"] = info.regions_total

        model_names: dict[int, str] = info.set_label_name(model.names)  # type: ignore[assignment]

        margin: int = self._get_target_setting("box_margin")
        total_images: int = len(image_paths)

        for img_index, path in enumerate(image_paths, 1):
            output_json_path: Path = (
                self._layout_analysis_directory / f"{path.stem}.json"
            )
            page_number: int | None = self._get_page_number(path)

            if not output_json_path.exists() and page_number is not None:
                self._progress_page(total_images, img_index, False)

                # 元画像を読み込む
                with Image.open(path) as img:
                    masked: Image.Image = self._mask_margins(img)  # 白塗り
                    masked_np: np.ndarray = np.array(masked)
                    results = model.predict(masked_np, **params)

                    box_count = len(results[0].boxes)
                    crop_digit = max(len(str(box_count)), 1)

                    # 元画像を読み込む
                    # with Image.open(path) as img:
                    info.set_page(
                        page_number, output_json_path, masked.width, masked.height
                    )

                    for result in results:
                        for box in result.boxes:
                            cls_id = int(box.cls[0])
                            label = model_names[cls_id]
                            conf = float(box.conf[0])
                            xyxy = box.xyxy[0].tolist()  # [x1, y1, x2, y2]

                            # 座標の確定
                            x1 = int(round(min(xyxy[0], xyxy[2])))
                            y1 = int(round(min(xyxy[1], xyxy[3])))
                            x2 = int(round(max(xyxy[0], xyxy[2])))
                            y2 = int(round(max(xyxy[1], xyxy[3])))

                            # bboxの設定
                            info.set_region(page_number, label, conf, x1, y1, x2, y2)

                    # bbox拡張
                    line_groups: dict[int, list[dict[str, Any]]] = (
                        info.expand_horizontal_gaps(page_number, margin)
                    )

                    info.remove_duplicates(
                        page_number,
                        line_groups,
                        self._get_target_setting("iou"),
                    )

                    info.merge_formula_regions(page_number, line_groups)

                    # 拡張後のbboxでcrop
                    info.set_image(page_number, path, masked, crop_digit, margin)

                    self.step_result_manifest["summary"] = {
                        "total_regions": info.regions_total,
                        "by_type": info.counts_by_type,
                    }
                    self.report["total_regions"] = info.regions_total

                # メトリクス計算
                info.statistics_information[page_number].compute_pixels()

        self._progress_page(total_images, total_images, True)

        self.step_result_manifest["summary"] = {
            "total_regions": info.regions_total,
            "by_type": info.counts_by_type,
        }
        self.report["total_regions"] = info.regions_total

        # 全ページの推論完了
        del model
        torch.cuda.empty_cache()

    def _mask_margins(self, img: Image.Image) -> Image.Image:
        """ページ画像のマージン部分を白塗りする。

        元画像と同サイズの白画像を作成し、コンテンツ領域のみ貼り付ける。
        マージン部分のノイズ（数式番号、ページ番号、スタンプ等）が
        YOLO に検出されなくなる。座標は維持される。

        page_margin: 上下左右のマージン幅（ピクセル）。未設定ならマスクなし。
        """
        page_margin: dict[str, int] | None = self._get_target_setting("page_margin")
        if not page_margin:
            return img

        w, h = img.size
        left: int = page_margin.get("left", 0)
        top: int = page_margin.get("top", 0)
        right: int = w - page_margin.get("right", 0)
        bottom: int = h - page_margin.get("bottom", 0)

        masked: Image.Image = Image.new("RGB", (w, h), "white")
        cropped: Image.Image = img.crop((left, top, right, bottom))
        masked.paste(cropped, (left, top))

        return masked

    def _get_page_number(self, image_path: Path) -> int | None:
        # 文字列の中から数字の塊をすべて探す
        match = re.search(r"\d+", image_path.stem)

        if match:
            return int(match.group())
        return None

    def add_settings_changes(
        self,
        append_func: Callable[
            [str, str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        append_file_change_func: Callable[
            [str, dict[str, Any], dict[str, Any], list[dict[str, Any]]], None
        ],
        new_file: dict[str, Any],
        old_file: dict[str, Any],
        changes: list[dict[str, Any]],
    ) -> None:

        s_key: str = "steps.layout"
        append_func("settings", f"{s_key}.conf", new_file, old_file, changes)
        append_func("settings", f"{s_key}.iou", new_file, old_file, changes)
        append_func("settings", f"{s_key}.imgsz", new_file, old_file, changes)
        append_func("settings", f"{s_key}.box_margin", new_file, old_file, changes)
        append_func("settings", f"{s_key}.cell_padding", new_file, old_file, changes)
        append_func("settings", f"{s_key}.anomaly_sigma", new_file, old_file, changes)
