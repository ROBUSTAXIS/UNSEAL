"""
unseal テスト用フィクスチャ。

テスト用の PDF・画像を動的に生成し、外部ファイルに依存しない。
user_info の Windows API 呼び出しはモックで回避する。
"""

import json
import shutil
import pytest
import fitz  # PyMuPDF
from pathlib import Path
from typing import Any
from PIL import Image
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus, InputType
from unseal.models.steps.imaging_step import ImagingStep
from unseal.models.ollama_client import OllamaClient


# テスト用 PDF の格納ディレクトリ
TEST_SPEC_DIR: Path = Path(__file__).resolve().parent.parent.parent / "test_spec"


@pytest.fixture
def runner():
    """Typer の CliRunner を返す。"""
    return CliRunner()


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    """3ページのテスト用 PDF を生成して返す。"""
    pdf_path = tmp_path / "test_doc.pdf"
    doc = fitz.open()
    for i in range(3):
        page = doc.new_page(width=595, height=842)  # A4
        page.insert_text((72, 72), f"Page {i + 1}")
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture
def sample_pdf_1page(tmp_path: Path) -> Path:
    """1ページのテスト用 PDF を生成して返す。"""
    pdf_path = tmp_path / "single.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "Page 1")
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture
def sample_images(tmp_path: Path) -> Path:
    """テスト用の画像ディレクトリを生成して返す（PNG 3枚）。"""
    img_dir = tmp_path / "scans"
    img_dir.mkdir()
    for i in range(1, 4):
        img = Image.new("RGB", (100, 100), color=(i * 80, 0, 0))
        img.save(img_dir / f"img_{i}.png")
    return img_dir


@pytest.fixture
def mixed_format_images(tmp_path: Path) -> Path:
    """複数フォーマットの画像ディレクトリ（png, jpg, tiff）。"""
    img_dir = tmp_path / "mixed"
    img_dir.mkdir()
    img = Image.new("RGB", (100, 100), color=(255, 0, 0))
    img.save(img_dir / "a.png")
    img.save(img_dir / "b.jpg")
    img.save(img_dir / "c.tiff")
    return img_dir


@pytest.fixture
def natural_sort_images(tmp_path: Path) -> Path:
    """自然順ソートの検証用画像ディレクトリ。"""
    img_dir = tmp_path / "natural"
    img_dir.mkdir()
    # img_2 が img_10 より前に来ることを検証
    for name in ["img_1.png", "img_2.png", "img_10.png", "img_20.png"]:
        img = Image.new("RGB", (100, 100), color=(0, 0, 255))
        img.save(img_dir / name)
    return img_dir


@pytest.fixture(autouse=True)
def mock_user_info():
    """Windows API を使う user_info をモックする。"""
    with patch(
        "unseal.commands.project_initializer.create_user_info",
        return_value=("testuser", "Test User"),
    ):
        yield


# ============================================================
# imaging テスト用フィクスチャ
# ============================================================


def _default_settings(dpi: int = 300, page_start=None, page_end=None) -> dict[str, Any]:
    """imaging テスト用の最小限 settings を返す。"""
    return {
        "input_type": InputType.PDF,
        "source_language": "en",
        "target_language": "ja",
        "language": {"en": "英語", "ja": "日本語"},
        "domain": None,
        "document_type": None,
        "steps": {
            StepName.IMAGING: {
                "dpi": dpi,
                "page_start": page_start,
                "page_end": page_end,
            },
        },
    }


def _default_manifest(source: str, total_pages: int) -> dict[str, Any]:
    """imaging テスト用の最小限 manifest を返す。"""
    return {
        "document_name": Path(source).stem,
        "created_at": "2026-01-01T00:00:00",
        "total_pages": total_pages,
        "source": source,
        "steps": {
            step: {"status": StepStatus.PENDING, "summary": None}
            for step in StepName
        },
    }


def create_test_pdf(
    path: Path,
    pages: int = 3,
    width: float = 595,
    height: float = 842,
) -> Path:
    """テスト用 PDF を生成する。ページごとにサイズを変えたい場合は直接 fitz を使う。"""
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=width, height=height)
        page.insert_text((72, 72), f"Page {i + 1}")
    doc.save(str(path))
    doc.close()
    return path


def setup_imaging_project(
    tmp_path: Path,
    pdf_name: str = "test_doc.pdf",
    pages: int = 3,
    width: float = 595,
    height: float = 842,
    dpi: int = 300,
    page_start=None,
    page_end=None,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """imaging テスト用のプロジェクトディレクトリを構築する。

    Returns:
        (project_dir, manifest, settings)
    """
    project_dir = tmp_path / "project"
    project_dir.mkdir()

    # PDF を生成してプロジェクトにコピー
    pdf_path = project_dir / pdf_name
    create_test_pdf(pdf_path, pages=pages, width=width, height=height)

    # manifest / settings を生成
    manifest = _default_manifest(pdf_name, pages)
    settings = _default_settings(dpi=dpi, page_start=page_start, page_end=page_end)

    # JSON ファイルとして保存
    (project_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    (project_dir / "settings.json").write_text(
        json.dumps(settings, indent=4, ensure_ascii=False), encoding="utf-8"
    )

    return project_dir, manifest, settings


def setup_imaging_project_prebuilt(
    base_path: Path,
    pdf_name: str = "ADA290344.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """imaging テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/01_imaging/<doc_stem>/ に init 済み状態の
    プロジェクトが事前に生成されている前提。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "01_imaging" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/01_imaging/generate_all.bat を実行してください。"
        )

    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


@pytest.fixture
def dummy_ollama() -> OllamaClient:
    """imaging では Ollama を使わないのでモックを返す。"""
    mock = MagicMock(spec=OllamaClient)
    mock.stop = MagicMock()
    return mock


# ============================================================
# layout テスト用フィクスチャ
# ============================================================


def _layout_settings(
    dpi: int = 300,
    conf: float = 0.37,
    iou: float = 0.45,
    imgsz: int = 1024,
    box_margin: int = 5,
    cell_padding: int = 16,
    anomaly_sigma: float = 2.0,
) -> dict[str, Any]:
    """layout テスト用の settings を返す。"""
    return {
        "input_type": InputType.PDF,
        "source_language": "en",
        "target_language": "ja",
        "language": {"en": "英語", "ja": "日本語"},
        "domain": None,
        "document_type": None,
        "steps": {
            StepName.IMAGING: {
                "dpi": dpi,
                "page_start": None,
                "page_end": None,
            },
            StepName.LAYOUT: {
                "conf": conf,
                "iou": iou,
                "imgsz": imgsz,
                "box_margin": box_margin,
                "cell_padding": cell_padding,
                "anomaly_sigma": anomaly_sigma,
            },
        },
    }


def setup_layout_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
    dpi: int = 300,
    conf: float = 0.37,
    iou: float = 0.45,
    imgsz: int = 1024,
    box_margin: int = 5,
    cell_padding: int = 16,
    anomaly_sigma: float = 2.0,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """layout テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/02_layout/<doc_stem>/ に imaging 完了状態の
    プロジェクトが事前に生成されている前提。
    settings の layout パラメータはテスト側で上書き可能。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "02_layout" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/02_layout/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み、layout パラメータを上書き
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )
    settings["steps"]["layout"] = {
        "conf": conf,
        "iou": iou,
        "imgsz": imgsz,
        "box_margin": box_margin,
        "cell_padding": cell_padding,
        "anomaly_sigma": anomaly_sigma,
    }
    (project_dir / "settings.json").write_text(
        json.dumps(settings, indent=4, ensure_ascii=False), encoding="utf-8"
    )

    return project_dir, manifest, settings


# ============================================================
# OCR テスト用フィクスチャ
# ============================================================


def setup_ocr_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
    dpi: int = 300,
    ocr_anomaly_sigma: float = 2.0,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """OCR テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/03_ocr/<doc_stem>/ に layout 完了状態の
    プロジェクトが事前に生成されている前提。
    settings の ocr パラメータはテスト側で上書き可能。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "03_ocr" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/03_ocr/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み、ocr パラメータを上書き
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )
    settings["steps"]["ocr"] = {
        "anomaly_sigma": ocr_anomaly_sigma,
    }
    (project_dir / "settings.json").write_text(
        json.dumps(settings, indent=4, ensure_ascii=False), encoding="utf-8"
    )

    return project_dir, manifest, settings


# ============================================================
# figure テスト用フィクスチャ
# ============================================================


def setup_figure_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """figure テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/04_figure/<doc_stem>/ に ocr 完了状態の
    プロジェクトが事前に生成されている前提。
    figure ステップには設定パラメータがないため上書き不要。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "04_figure" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/04_figure/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


# ============================================================
# integrate テスト用フィクスチャ
# ============================================================


def setup_integrate_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """integrate テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/05_integrate/<doc_stem>/ に figure 完了状態の
    プロジェクトが事前に生成されている前提。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "05_integrate" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/05_integrate/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


# ============================================================
# markdown テスト用フィクスチャ
# ============================================================


def setup_markdown_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """markdown テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/06_markdown/<doc_stem>/ に integrate 完了状態の
    プロジェクトが事前に生成されている前提。
    markdown ステップには設定パラメータがないため上書き不要。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "06_markdown" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/06_markdown/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


# ============================================================
# glossary テスト用フィクスチャ
# ============================================================


def setup_glossary_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """glossary テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/07_glossary/<doc_stem>/ に markdown 完了状態の
    プロジェクトが事前に生成されている前提。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "07_glossary" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/07_glossary/generate_all.bat を実行してください。"
        )

    # 事前構築環境を tmp_path にコピー（テスト間の干渉を防ぐ）
    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    # manifest を読み込み
    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )

    # settings を読み込み
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


# ============================================================
# translate テスト用フィクスチャ
# ============================================================


def setup_translate_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """translate テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/08_translate/<doc_stem>/ に glossary 完了状態の
    プロジェクトが事前に生成されている前提。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "08_translate" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/08_translate/generate_all.bat を実行してください。"
        )

    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings


# ============================================================
# evaluate テスト用フィクスチャ
# ============================================================


def setup_evaluate_project(
    base_path: Path,
    pdf_name: str = "layout_test_doc_01.pdf",
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """evaluate テスト用のプロジェクトを事前構築環境からコピーして返す。

    test_spec/tmp_test/09_evaluate/<doc_stem>/ に translate 完了状態の
    プロジェクトが事前に生成されている前提。

    Returns:
        (project_dir, manifest, settings)
    """
    doc_stem = Path(pdf_name).stem
    prebuilt_dir = TEST_SPEC_DIR / "tmp_test" / "09_evaluate" / doc_stem

    if not prebuilt_dir.exists():
        raise FileNotFoundError(
            f"事前構築環境が見つかりません: {prebuilt_dir}\n"
            f"test_spec/tools/09_evaluate/generate_all.bat を実行してください。"
        )

    project_dir = base_path / "project"
    shutil.copytree(prebuilt_dir, project_dir)

    manifest = json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )
    settings = json.loads(
        (project_dir / "settings.json").read_text(encoding="utf-8")
    )

    return project_dir, manifest, settings

