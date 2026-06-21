"""
unseal run --step ocr のテスト。

テストケース一覧: test_spec/03_ocr.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作 — Step 直接
カテゴリ3: region 種別の処理 — Step 直接
カテゴリ4: テキスト品質（元 md との比較） — Step 直接
カテゴリ5: 統計値・anomaly — Step 直接
カテゴリ6: manifest 更新 — CLI レベル
カテゴリ7: JSON 出力 — CLI レベル
カテゴリ8: 再実行・クリーンアップ — CLI + Step 直接
カテゴリ9: 中間ファイル検証 — Step 直接
カテゴリ10: テキスト結合ロジック — 単体テスト
カテゴリ11: 複数 PDF テスト — Step 直接
カテゴリ12: 中間ファイル件数（厳密一致） — Step 直接
"""

import json
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
import pytest
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.ocr_step import OCRStep
from unseal.models.steps.ocr_models.default_region import DefaultRegion
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_ocr_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "ocr"):
    return runner.invoke(app, ["run", str(project_dir), "--step", step])


def _extract_all_json(output: str) -> list[dict]:
    """stdout から全 JSON を抽出する（raw_decode 方式）。"""
    decoder = json.JSONDecoder()
    results = []
    pos = 0
    while pos < len(output):
        idx = output.find("{", pos)
        if idx == -1:
            break
        try:
            obj, end = decoder.raw_decode(output, idx)
            if isinstance(obj, dict):
                results.append(obj)
            pos = idx + end
        except json.JSONDecodeError:
            pos = idx + 1
    return results


def _get_step_json(output: str) -> dict | None:
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "ocr":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_ocr_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> OCRStep:
    dummy = MagicMock(spec=OllamaClient)
    dummy.stop = MagicMock()
    step = OCRStep(project_dir, settings)
    step.run(manifest, dummy)
    return step


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads((project_dir / "manifest.json").read_text(encoding="utf-8"))


def _load_ocr_jsons(project_dir: Path) -> list[dict[str, Any]]:
    ocr_dir = project_dir / "ocr_results"
    jsons = []
    for f in sorted(ocr_dir.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        jsons.append(data)
    return jsons


def _collect_all_texts(project_dir: Path) -> str:
    """全ページの全 OCR テキストを結合して返す。"""
    texts = []
    for data in _load_ocr_jsons(project_dir):
        for result in data.get("results", []):
            if "text" in result and result["text"]:
                texts.append(result["text"])
    return "\n".join(texts)


def _collect_all_results(project_dir: Path) -> list[dict[str, Any]]:
    """全ページの全 results を集約して返す。"""
    results = []
    for data in _load_ocr_jsons(project_dir):
        results.extend(data.get("results", []))
    return results


# ============================================================
# module スコープ フィクスチャ
# ============================================================


@pytest.fixture(scope="module")
def ocr_result_doc01(tmp_path_factory):
    """doc_01 で OCR step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("ocr_doc01")
    project_dir, manifest, settings = setup_ocr_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_ocr_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def ocr_result_doc02(tmp_path_factory):
    """doc_02 で OCR step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("ocr_doc02")
    project_dir, manifest, settings = setup_ocr_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_ocr_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def ocr_result_doc03(tmp_path_factory):
    """doc_03 で OCR step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("ocr_doc03")
    project_dir, manifest, settings = setup_ocr_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_ocr_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def ocr_result_ada290344(tmp_path_factory):
    """ADA290344 で OCR step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("ocr_ada290344")
    project_dir, manifest, settings = setup_ocr_project(base, pdf_name="ADA290344.pdf")
    step = _run_ocr_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


# ============================================================
# カテゴリ 1: 入力バリデーション（CLI レベル）
# ============================================================


class TestInputValidation:
    def test_1_1_layout_not_completed(self, runner, tmp_path):
        """1-1: layout 未完了 → ocr を実行できない。"""
        project_dir, manifest, settings = setup_ocr_project(tmp_path)
        manifest["steps"][StepName.LAYOUT]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0

    def test_1_2_empty_layout_analysis(self, runner, tmp_path):
        """1-2: layout_analysis/ が空 → エラーまたは 0 件。"""
        project_dir, manifest, settings = setup_ocr_project(tmp_path)
        for f in (project_dir / "layout_analysis").glob("*.json"):
            f.unlink()
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        if result.exit_code == 0 and j is not None:
            assert j.get("total_ocr_regions", 0) == 0

    def test_1_3_no_ocr_settings(self, runner, tmp_path):
        """1-3: settings.json に ocr セクションがない → エラー。"""
        project_dir, manifest, settings = setup_ocr_project(tmp_path)
        del settings["steps"][StepName.OCR]
        (project_dir / "settings.json").write_text(
            json.dumps(settings, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作（Step 直接）
# ============================================================


class TestBasicOperation:
    def test_2_1_ocr_completed(self, ocr_result_doc01):
        """2-1: OCR が正常完了。"""
        step = ocr_result_doc01["step"]
        assert step.step_result_manifest["status"] == "completed"

    def test_2_2_ocr_results_dir_created(self, ocr_result_doc01):
        """2-2: ocr_results/ が作成される。"""
        assert (ocr_result_doc01["project_dir"] / "ocr_results").is_dir()

    def test_2_3_all_pages_json_created(self, ocr_result_doc01):
        """2-3: 全ページの JSON が生成される。"""
        jsons = _load_ocr_jsons(ocr_result_doc01["project_dir"])
        assert len(jsons) == 3

    def test_2_4_ocr_regions_positive(self, ocr_result_doc01):
        """2-4: total_ocr_regions > 0。"""
        summary = ocr_result_doc01["step"].step_result_manifest["summary"]
        assert summary["total_ocr_regions"] > 0

    def test_2_5_characters_positive(self, ocr_result_doc01):
        """2-5: total_characters > 0。"""
        summary = ocr_result_doc01["step"].step_result_manifest["summary"]
        assert summary["total_characters"] > 0


# ============================================================
# カテゴリ 3: region 種別の処理（Step 直接）
# ============================================================


class TestRegionTypes:
    def test_3_1_plain_text_has_text(self, ocr_result_doc01):
        """3-1: plain_text region に text がある。"""
        # layout_analysis から plain_text の image を取得し、ocr_results で text を確認
        project_dir = ocr_result_doc01["project_dir"]
        layout_jsons = sorted((project_dir / "layout_analysis").glob("*.json"))
        plain_text_images = set()
        for f in layout_jsons:
            data = json.loads(f.read_text(encoding="utf-8"))
            for r in data["regions"]:
                if r["region_type"] == "plain_text":
                    plain_text_images.add(r["image"])

        results = _collect_all_results(project_dir)
        matched = [
            r for r in results if r.get("image") in plain_text_images and "text" in r
        ]
        assert len(matched) > 0
        assert any(r["text"] for r in matched)

    def test_3_2_title_has_text(self, ocr_result_doc01):
        """3-2: title region に text がある。"""
        project_dir = ocr_result_doc01["project_dir"]
        layout_jsons = sorted((project_dir / "layout_analysis").glob("*.json"))
        title_images = set()
        for f in layout_jsons:
            data = json.loads(f.read_text(encoding="utf-8"))
            for r in data["regions"]:
                if r["region_type"] == "title":
                    title_images.add(r["image"])

        results = _collect_all_results(project_dir)
        matched = [r for r in results if r.get("image") in title_images and "text" in r]
        assert len(matched) > 0
        assert any(r["text"] for r in matched)

    def test_3_3_figure_skipped(self, ocr_result_doc01):
        """3-3: figure region は text を持たない。"""
        project_dir = ocr_result_doc01["project_dir"]
        layout_jsons = sorted((project_dir / "layout_analysis").glob("*.json"))
        figure_images = set()
        for f in layout_jsons:
            data = json.loads(f.read_text(encoding="utf-8"))
            for r in data["regions"]:
                if r["region_type"] == "figure":
                    figure_images.add(r["image"])

        if not figure_images:
            pytest.skip("figure region が検出されていない")

        results = _collect_all_results(project_dir)
        for r in results:
            if r.get("image") in figure_images:
                assert "text" not in r

    def test_3_4_table_cells_expanded(self, ocr_result_doc01):
        """3-4: table region がセル単位に展開される。"""
        project_dir = ocr_result_doc01["project_dir"]
        layout_jsons = sorted((project_dir / "layout_analysis").glob("*.json"))
        total_cells = 0
        for f in layout_jsons:
            data = json.loads(f.read_text(encoding="utf-8"))
            for r in data["regions"]:
                if r["region_type"] == "table" and "table_structure" in r:
                    total_cells += len(r["table_structure"]["cells"])

        if total_cells == 0:
            pytest.skip("table cells が検出されていない")

        # OCR 結果にセル画像パスが含まれること
        results = _collect_all_results(project_dir)
        cell_results = [r for r in results if "/cell_" in r.get("image", "")]
        assert len(cell_results) == total_cells

    def test_3_5_table_cell_has_text(self, ocr_result_doc01):
        """3-5: table セルに text がある。"""
        project_dir = ocr_result_doc01["project_dir"]
        results = _collect_all_results(project_dir)
        cell_results = [
            r for r in results if "/cell_" in r.get("image", "") and "text" in r
        ]
        assert len(cell_results) > 0
        assert any(r["text"] for r in cell_results)

    def test_3_6_all_results_have_image(self, ocr_result_doc01):
        """3-6: 全結果に image フィールドがある。"""
        results = _collect_all_results(ocr_result_doc01["project_dir"])
        for r in results:
            assert "image" in r

    def test_3_7_ocr_results_have_confidence(self, ocr_result_doc01):
        """3-7: text を持つ結果に confidence がある。"""
        results = _collect_all_results(ocr_result_doc01["project_dir"])
        for r in results:
            if "text" in r:
                assert "confidence" in r


# ============================================================
# カテゴリ 4: テキスト品質（Step 直接）
# ============================================================


class TestTextQualityDoc01:
    """doc_01 のテキスト品質検証。"""

    def test_4_1_doc01_title(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "Heat Transfer" in text or "Turbine Blade" in text

    def test_4_2_doc01_paragraph(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "thermal efficiency" in text

    def test_4_3_doc01_bullet(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "Reynolds number" in text

    def test_4_4_doc01_table_header(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "Configuration" in text

    def test_4_5_doc01_table_data(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "85.3" in text or "V-Ribs" in text

    def test_4_6_doc01_formula_context(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "Nusselt number" in text or "Dittus-Boelter" in text

    def test_4_7_doc01_conclusion(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "V-shaped ribs" in text or "thermal performance" in text

    def test_4_8_doc01_reference(self, ocr_result_doc01):
        text = _collect_all_texts(ocr_result_doc01["project_dir"])
        assert "Han" in text or "Taylor" in text


class TestTextQualityDoc02:
    """doc_02 のテキスト品質検証。"""

    def test_4_9_doc02_title(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "Finite Element" in text or "Pressure Vessel" in text

    def test_4_10_doc02_abstract(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "hydrogen storage" in text or "700 bar" in text

    def test_4_11_doc02_dimension(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "350" in text

    def test_4_12_doc02_material(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "HDPE" in text or "T700S" in text

    def test_4_13_doc02_load_cases(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "Autofrettage" in text or "Operating cycle" in text

    def test_4_14_doc02_burst_pressure(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "1,842" in text or "1842" in text

    def test_4_15_doc02_sparse_page(self, ocr_result_doc02):
        text = _collect_all_texts(ocr_result_doc02["project_dir"])
        assert "Appendix" in text


class TestTextQualityDoc03:
    """doc_03 のテキスト品質検証。"""

    def test_4_16_doc03_title(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "Robotic Manipulators" in text or "Control Theory" in text

    def test_4_17_doc03_dynamics(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "inertia matrix" in text or "Coriolis" in text

    def test_4_18_doc03_theorem(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "Lyapunov" in text or "asymptotically stable" in text

    def test_4_19_doc03_dh_table(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "Revolute" in text

    def test_4_20_doc03_dh_values(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "400" in text or "300" in text

    def test_4_21_doc03_trajectory(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "Minimum-Jerk" in text or "fifth-order" in text

    def test_4_22_doc03_footnote(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "KUKA" in text or "KR 6" in text

    def test_4_23_doc03_compute_env(self, ocr_result_doc03):
        text = _collect_all_texts(ocr_result_doc03["project_dir"])
        assert "PREEMPT_RT" in text or "i7-12700H" in text


# ============================================================
# カテゴリ 5: 統計値・anomaly（Step 直接）
# ============================================================


class TestStatistics:
    def test_5_1_confidence_range(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert 0 < summary["avg_confidence"] <= 1.0

    def test_5_2_confidence_stdev_non_negative(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert summary["confidence_stdev"] >= 0

    def test_5_3_pages_processed(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert summary["pages_processed"] == 3

    def test_5_4_skipped_matches_figures(self, ocr_result_doc02):
        """skipped_regions が layout の figure 検出数と一致。"""
        project_dir = ocr_result_doc02["project_dir"]
        # layout_analysis から figure 数を数える
        figure_count = 0
        for f in sorted((project_dir / "layout_analysis").glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            figure_count += sum(
                1 for r in data["regions"] if r["region_type"] == "figure"
            )
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert summary["skipped_regions"] == figure_count

    def test_5_5_anomaly_pages_non_negative(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert isinstance(summary["anomaly_pages"], int)
        assert summary["anomaly_pages"] >= 0

    def test_5_6_warnings_is_list(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert isinstance(summary["warnings"], list)

    def test_5_7_empty_text_non_negative(self, ocr_result_doc02):
        summary = ocr_result_doc02["step"].step_result_manifest["summary"]
        assert isinstance(summary["empty_text_count"], int)
        assert summary["empty_text_count"] >= 0


# ============================================================
# カテゴリ 6: manifest 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    def test_6_1_status_completed(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["ocr"]["status"] == "completed"

    def test_6_2_completed_at_set(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["ocr"]["completed_at"] is not None
        assert "T" in m["steps"]["ocr"]["completed_at"]

    def test_6_3_summary_total_ocr_regions(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["ocr"]["summary"]["total_ocr_regions"], int)
        assert m["steps"]["ocr"]["summary"]["total_ocr_regions"] > 0

    def test_6_4_summary_avg_confidence(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        avg = m["steps"]["ocr"]["summary"]["avg_confidence"]
        assert 0 < avg <= 1.0

    def test_6_5_summary_warnings(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["ocr"]["summary"]["warnings"], list)


# ============================================================
# カテゴリ 7: JSON 出力（CLI レベル）
# ============================================================


class TestJsonOutput:
    def test_7_1_step_field(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "ocr"

    def test_7_2_status_success(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_7_3_total_ocr_regions(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["total_ocr_regions"] > 0

    def test_7_4_next_step(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "figure"

    def test_7_5_next_action(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_action"] == "unseal run --step figure"

    def test_7_6_summary_text(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "OCR 完了" in j["summary"]


# ============================================================
# カテゴリ 8: 再実行・クリーンアップ
# ============================================================


class TestRerunCleanup:
    def test_8_1_cleanup_ocr_results(self, tmp_path):
        project_dir, manifest, settings = setup_ocr_project(tmp_path)
        _run_ocr_step(project_dir, manifest, settings)
        (project_dir / "ocr_results" / "stale.txt").write_text("old")
        _run_ocr_step(project_dir, manifest, settings)
        assert not (project_dir / "ocr_results" / "stale.txt").exists()
        assert len(list((project_dir / "ocr_results").glob("*.json"))) > 0

    def test_8_2_completed_at_updated(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        m1 = _read_manifest(project_dir)
        ts1 = m1["steps"]["ocr"]["completed_at"]
        time.sleep(1.1)
        m1["steps"]["ocr"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m1, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        assert m1["steps"]["ocr"]["completed_at"] != m2["steps"]["ocr"]["completed_at"]

    def test_8_3_downstream_reset(self, runner, tmp_path):
        project_dir, _, _ = setup_ocr_project(tmp_path)
        invoke_run(runner, project_dir)
        time.sleep(1.1)
        m = _read_manifest(project_dir)
        m["steps"]["figure"]["status"] = "completed"
        m["steps"]["ocr"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        assert m2["steps"]["figure"]["status"] == "pending"


# ============================================================
# カテゴリ 9: 中間ファイル検証（Step 直接）
# ============================================================


class TestIntermediateFiles:
    def test_9_1_json_page_number(self, ocr_result_doc01):
        for data in _load_ocr_jsons(ocr_result_doc01["project_dir"]):
            assert "page_number" in data
            assert isinstance(data["page_number"], int)

    def test_9_2_json_results(self, ocr_result_doc01):
        for data in _load_ocr_jsons(ocr_result_doc01["project_dir"]):
            assert "results" in data
            assert isinstance(data["results"], list)

    def test_9_3_most_results_have_text(self, ocr_result_doc01):
        """OCR region のうち空でないものが 80% 以上。"""
        results = _collect_all_results(ocr_result_doc01["project_dir"])
        ocr_results = [r for r in results if "text" in r]
        non_empty = [r for r in ocr_results if r["text"]]
        assert len(non_empty) / len(ocr_results) >= 0.8

    def test_9_4_confidence_range_in_json(self, ocr_result_doc01):
        results = _collect_all_results(ocr_result_doc01["project_dir"])
        for r in results:
            if "confidence" in r:
                assert 0 <= r["confidence"] <= 1.0

    def test_9_5_image_paths_exist(self, ocr_result_doc01):
        project_dir = ocr_result_doc01["project_dir"]
        results = _collect_all_results(project_dir)
        for r in results:
            if r.get("image"):
                assert (project_dir / r["image"]).exists(), f"not found: {r['image']}"

    def test_9_6_manifest_matches_json(self, ocr_result_doc01):
        """manifest の total_ocr_regions == JSON 内の OCR 結果数合計。"""
        summary = ocr_result_doc01["step"].step_result_manifest["summary"]
        results = _collect_all_results(ocr_result_doc01["project_dir"])
        ocr_count = sum(1 for r in results if "text" in r)
        assert summary["total_ocr_regions"] == ocr_count


# ============================================================
# カテゴリ 10: テキスト結合ロジック単体テスト（モデル不要）
# ============================================================


class TestJoinText:
    def _join(self, lines: list[str], region_type: str = "title") -> str:
        region = DefaultRegion.__new__(DefaultRegion)
        region._region = {"region_type": region_type}
        return region._join_text(lines)

    def test_10_1_normal_join(self):
        assert self._join(["Hello", "World"]) == "Hello World"

    def test_10_2_hyphen_join(self):
        assert self._join(["tur-", "bine"]) == "turbine"

    def test_10_3_hyphen_uppercase_no_join(self):
        assert self._join(["Section-", "Title"]) == "Section- Title"

    def test_10_4_empty_list(self):
        assert self._join([]) == ""

    def test_10_5_single_line(self):
        assert self._join(["Single"]) == "Single"

    def test_10_6_consecutive_hyphen(self):
        assert self._join(["ther-", "mo-", "dynamics"]) == "thermodynamics"

    def test_10_7_hyphen_empty_next(self):
        assert self._join(["test-", ""]) == "test- "


# ============================================================
# カテゴリ 11: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    def test_11_1_table_heavy_doc(self, ocr_result_doc02):
        step = ocr_result_doc02["step"]
        assert step.step_result_manifest["status"] == "completed"
        results = _collect_all_results(ocr_result_doc02["project_dir"])
        cell_results = [r for r in results if "/cell_" in r.get("image", "")]
        assert len(cell_results) > 0

    def test_11_2_formula_heavy_doc(self, ocr_result_doc03):
        step = ocr_result_doc03["step"]
        assert step.step_result_manifest["status"] == "completed"
        assert step.step_result_manifest["summary"]["total_characters"] > 0

    def test_11_3_ada290344_completed(self, ocr_result_ada290344):
        """11-3: ADA290344（21ページ実文書）の OCR が正常完了する。"""
        step = ocr_result_ada290344["step"]
        assert step.step_result_manifest["status"] == "completed"
        assert step.step_result_manifest["summary"]["total_ocr_regions"] > 100

    def test_11_4_ada290344_all_pages(self, ocr_result_ada290344):
        """11-4: ADA290344 で全21ページ分の JSON が生成される。"""
        project_dir = ocr_result_ada290344["project_dir"]
        ocr_jsons = _load_ocr_jsons(project_dir)
        assert len(ocr_jsons) == 21

    def test_11_5_ada290344_has_text(self, ocr_result_ada290344):
        """11-5: ADA290344 の OCR テキストが十分なキャラクター数を含む。"""
        step = ocr_result_ada290344["step"]
        assert step.step_result_manifest["summary"]["total_characters"] > 1000


# ============================================================
# カテゴリ 12: 中間ファイル件数（厳密一致）
# テスト実装時に実際の件数を確認して期待値を設定する。
# 初回はダミー値で実行し、失敗メッセージから正しい値を読み取る。
# ============================================================


def _count_results_per_page(project_dir: Path) -> dict[int, int]:
    """ocr_results/*.json からページ別の results 件数を集計。"""
    counts = {}
    for data in _load_ocr_jsons(project_dir):
        counts[data["page_number"]] = len(data["results"])
    return counts


def _count_total_results(project_dir: Path) -> int:
    return sum(len(data["results"]) for data in _load_ocr_jsons(project_dir))


class TestResultCountsDoc01:
    def test_12_1_doc01_page1_count(self, ocr_result_doc01):
        counts = _count_results_per_page(ocr_result_doc01["project_dir"])
        assert counts[1] == 15

    def test_12_2_doc01_page2_count(self, ocr_result_doc01):
        counts = _count_results_per_page(ocr_result_doc01["project_dir"])
        assert counts[2] == 41

    def test_12_3_doc01_page3_count(self, ocr_result_doc01):
        counts = _count_results_per_page(ocr_result_doc01["project_dir"])
        assert counts[3] == 10

    def test_12_4_doc01_total_count(self, ocr_result_doc01):
        total = _count_total_results(ocr_result_doc01["project_dir"])
        assert total == 66


class TestResultCountsDoc02:
    def test_12_5_doc02_total_count(self, ocr_result_doc02):
        total = _count_total_results(ocr_result_doc02["project_dir"])
        assert total == 91


class TestResultCountsDoc03:
    def test_12_6_doc03_total_count(self, ocr_result_doc03):
        total = _count_total_results(ocr_result_doc03["project_dir"])
        assert total == 100
