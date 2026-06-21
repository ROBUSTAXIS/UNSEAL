from typing import Any, Callable
from pathlib import Path
from ..enums import StepName
from .base_step import AbstractStep
from .common_models.step_directory_utility import DirectoryName, get_page_pattern
from .ocr_models.document_statistics import DocumentStatistics
from ..ollama_client import OllamaClient

# surya
import torch
from surya.foundation import FoundationPredictor
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class OCRStep(AbstractStep):
    _layout_analysis_directory: Path
    """レイアウトデータの保管パス"""

    _ocr_directory: Path
    """中間データの出力先パス"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        super().__init__(project_dir, setting, StepName.OCR)

        self._layout_analysis_directory = project_dir / DirectoryName.LAYOUT_ANALYSIS
        self._ocr_directory = project_dir / DirectoryName.OCR_RESULTS

    def _get_cleanup_path(self) -> list[Path]:
        return [self._ocr_directory]

    def run_step(self, manifest: dict[str, Any], ollama_client: OllamaClient) -> None:
        self._ocr_directory.mkdir(
            parents=True, exist_ok=True
        )  # 出力ディレクトリの作成。存在する場合は生成しない。

        statistics: DocumentStatistics = DocumentStatistics(self._project_path)

        self.ocr_document(statistics)

        self.create_report(statistics)

    def create_report(self, statistics: DocumentStatistics):
        sigma: float = self._get_target_setting("anomaly_sigma")
        processed: int = statistics.get_pages_processed()
        ocr_count: int = statistics.get_ocr_count()
        skipped_count: int = statistics.get_skipped_count()
        empty_text_count: int = statistics.get_empty_text_count()
        math_expression_count: int = statistics.get_math_expression_count()
        confidence_avg: float = statistics.get_confidence_avg()
        confidence_stdev: float = statistics.get_confidence_stdev()
        confidence_min_threshold: float = confidence_avg - confidence_stdev * sigma
        characters: int = statistics.get_characters()

        # warnings 生成
        warnings: list[str] = []
        anomaly_pages: int = 0
        sum_low_count = 0
        for page_number, page_stat in statistics.get_page_statistics().items():
            page_confidences = page_stat.get_confidences()
            low_count = sum(1 for c in page_confidences if c < confidence_min_threshold)
            if low_count > 0:
                warnings.append(f"page {page_number}: low_confidence {low_count}件")
                sum_low_count += low_count
                anomaly_pages += 1
        # manifest
        self.step_result_manifest["summary"] = {
            "pages_processed": processed,
            "total_ocr_regions": ocr_count,
            "skipped_regions": skipped_count,
            "empty_text_count": empty_text_count,
            "math_expressions": math_expression_count,
            "total_characters": characters,
            "avg_confidence": confidence_avg,
            "confidence_stdev": confidence_stdev,
            "low_confidence_count": sum_low_count,
            "anomaly_pages": anomaly_pages,
            "warnings": warnings,
        }
        # report (stdout)
        next_step: StepName | None = self._get_next_step()
        self.report = {
            "step": self.step_name,
            "total_ocr_regions": ocr_count,
            "avg_confidence": confidence_avg,
            "confidence_stdev": confidence_stdev,
            "low_confidence_count": sum_low_count,
            "anomaly_pages": anomaly_pages,
            "warnings": warnings,
            "summary": f"OCR 完了（{processed}ページ）。"
            + (f"警告が{len(warnings)}件あります。" if warnings else ""),
            "next_step": next_step,
            "next_action": f"unseal run --step {next_step}",
        }

    def ocr_document(self, statistics: DocumentStatistics):
        foundation: FoundationPredictor = (
            FoundationPredictor()
        )  # surya.foundation クラスの生成
        det_predictor: DetectionPredictor = DetectionPredictor()  # 検出器の生成
        rec_predictor: RecognitionPredictor = RecognitionPredictor(
            foundation
        )  # 文解析器の生成

        # stdout を汚さないよう tqdm を抑制（進捗は _progress_page で stderr に出す）
        det_predictor.disable_tqdm = True
        rec_predictor.disable_tqdm = True  # foundation にも伝播する

        # 正規表現パターンの準備
        # ^page_ : 先頭が page_ で始まる
        # \d+    : 1文字以上の数字（001でも1でもOK）
        # \.json : .json で終わる（. はエスケープが必要）
        # $      : 文字列の終わり
        PAGE_PATTERN = get_page_pattern()
        pages: list[Path] = []
        for dir in self._layout_analysis_directory.iterdir():
            if not dir.is_dir():
                if PAGE_PATTERN.match(dir.name):
                    pages.append(dir)

        total_target: int = len(pages)
        page_count: int = 0

        for dir in pages:
            page_count += 1

            output_path: Path = self._ocr_directory / f"{dir.stem}.json"
            statistics.load_page_statistics(dir, output_path)

        statistics.read_text(det_predictor, rec_predictor, self._progress_page)
        statistics.save_page_statistics()

        del rec_predictor
        del det_predictor
        del foundation
        torch.cuda.empty_cache()
        self._progress_page(total_target, page_count, True)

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

        s_key: str = "steps.ocr"
        append_func("settings", f"{s_key}.anomaly_sigma", new_file, old_file, changes)
