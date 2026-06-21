import re
from abc import ABC, abstractmethod
from typing import Any
from pathlib import Path
from PIL import Image

# surya
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor


class AbstractRegion(ABC):
    _BULLET_PATTERN = re.compile(r"^\s*[•·‣⁃◦▪]\s?")
    _NUMBERED_DOT_PATTERN = re.compile(r"^\s*(\d+)\.\s")
    _NUMBERED_PAREN_PATTERN = re.compile(r"^\s*\((\d+)\)\s")

    _project_path: Path
    _region: dict[str, Any]
    _image_relative_path: str

    def __init__(self, project_path: Path, region: dict[str, Any]):
        self._project_path = project_path
        self._region = region
        self._image_relative_path = ""

    def _ocr_img(
        self,
        image_path: Path,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        retry_min_size: float = 1024,
        retry_threshold: float = 0.5,
    ) -> tuple[list[str], float]:

        text: list[str] = []
        min_conf: float = 0.0

        if image_path.exists() and image_path.suffix.lower() == ".png":
            # 元画像を読み込む
            with Image.open(image_path) as img:
                # 1回目
                text, min_conf = self._run_ocr(img, det, rec)

                # confidence が低ければアップスケールしてリトライ
                if min_conf < retry_threshold and retry_min_size > 1:
                    retry_text, retry_conf = self._run_ocr(
                        img, det, rec, min_size=retry_min_size
                    )
                    if retry_conf > min_conf:
                        text, min_conf = retry_text, retry_conf

        return text, min_conf

    def _run_ocr(
        self,
        img: Image.Image,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        min_size: float = -1,
    ) -> tuple[list[str], float]:

        ocr_img = self._convert_image_size(img, min_size)
        ocr_results = rec([ocr_img], det_predictor=det)
        if ocr_img is not img:
            del ocr_img

        text: list[str] = []
        confidences: list[float] = []
        for result in ocr_results:
            for line in result.text_lines:
                text.append(line.text)
                if line.confidence is not None:
                    confidences.append(line.confidence)

        min_conf = min(confidences) if confidences else 0.0
        return text, min_conf

    def _convert_image_size(
        self, img: Image.Image, min_size: float = -1
    ) -> Image.Image:

        aspect: float = 20  # 20  # 横：縦 = 20 : 1 を上限にする

        width, height = img.size

        if min_size > 1:
            current_max = max(width, height)

            if current_max < min_size:
                scale_factor: float = min_size / current_max
                new_width = int(width * scale_factor)
                new_height = int(height * scale_factor)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # サイズ変数を更新
                width, height = new_width, new_height
                current_max = min_size

        if width / height > aspect:
            new_height: int = int(width / aspect)

            square_img: Image.Image = Image.new(
                "RGB", (width, new_height), color="white"
            )
            x_offset: int = 0
            y_offset: int = (new_height - height) // 2  # 切り捨て除算（整数除算）

            # 白背景に貼り付け
            square_img.paste(img, (x_offset, y_offset))

            del img
            return square_img

        return img

    def _join_text(self, text: list[str], current_list_number: int) -> tuple[str, int]:
        if not text:
            return "", current_list_number

        region_type: str = self._region.get("region_type", "")
        first_line: str = text[0]
        if region_type == "plain_text" and self._BULLET_PATTERN.match(first_line):
            first_line = self._BULLET_PATTERN.sub("- ", first_line, count=1)

        # 先頭行が番号付きリストならcurrent_list_numberを初期化
        if region_type == "plain_text":
            num = self._extract_list_number(first_line)
            if num == 1 or num == current_list_number + 1:
                current_list_number = num

        result: str = first_line

        for i in range(1, len(text)):
            current_line = text[i]

            # 前の行の末尾が "-" かつ、現在の行の先頭が小文字 → ハイフン結合
            if result.endswith("-") and current_line[:1].islower():
                result = result[:-1] + current_line
            # plain_text で箇条書き記号が行頭 → 改行を保持し "- " に置換
            elif region_type == "plain_text" and self._BULLET_PATTERN.match(
                current_line
            ):
                current_line = self._BULLET_PATTERN.sub("- ", current_line, count=1)
                result += "\n" + current_line
            else:
                # plain_text で番号付きリスト → 連番なら改行を保持
                num = (
                    self._extract_list_number(current_line)
                    if region_type == "plain_text"
                    else -1
                )
                if num == 1 or num == current_list_number + 1:
                    current_list_number = num
                    result += "\n" + current_line
                else:
                    result += " " + current_line

        return result, current_list_number

    def _extract_list_number(self, line: str) -> int:
        """行から番号付きリストの番号を抽出する。マッチしない場合は -1。"""
        m = self._NUMBERED_DOT_PATTERN.match(line)
        if m:
            return int(m.group(1))
        m = self._NUMBERED_PAREN_PATTERN.match(line)
        if m:
            return int(m.group(1))
        return -1

    @abstractmethod
    def read_text(
        self,
        det: DetectionPredictor,
        rec: RecognitionPredictor,
        current_list_number: int,
    ) -> int:
        pass

    @abstractmethod
    def get_result(self) -> dict[str, Any]:
        pass

    @abstractmethod
    def get_ocr_count(self) -> int:
        pass

    @abstractmethod
    def get_skipped_count(self) -> int:
        pass

    @abstractmethod
    def get_empty_text_count(self) -> int:
        pass

    @abstractmethod
    def get_math_expression_count(self) -> int:
        pass

    @abstractmethod
    def get_confidence(self) -> float:
        pass

    @abstractmethod
    def get_characters(self) -> int:
        pass
