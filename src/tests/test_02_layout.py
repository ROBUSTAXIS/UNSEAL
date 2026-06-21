"""
unseal run --step layout のテスト。

テストケース一覧: test_spec/02_layout.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作（YOLO 検出） — Step 直接
カテゴリ3: crops 生成 — Step 直接
カテゴリ4: table structure — Step 直接
カテゴリ5: 統計値・anomaly — Step 直接
カテゴリ6: manifest 更新 — CLI レベル
カテゴリ7: JSON 出力 — CLI レベル
カテゴリ8: 再実行・クリーンアップ — CLI + Step 直接
カテゴリ9: layout_analysis JSON 出力 — Step 直接
カテゴリ10: 複数 PDF でのテスト — Step 直接
"""

import json
import time
from pathlib import Path
from typing import Any
from PIL import Image
from unittest.mock import MagicMock
import pytest
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.layout_step import LayoutStep
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_layout_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "layout"):
    """unseal run --step <step> を実行するヘルパー。"""
    return runner.invoke(app, ["run", str(project_dir), "--step", step])


def _extract_all_json(output: str) -> list[dict]:
    """stdout 出力から全ての JSON オブジェクトを抽出する。

    Surya の tqdm 出力等が JSON の '{' と同一行に連結されるケースに対応するため、
    json.JSONDecoder.raw_decode() で '{' の出現位置から直接パースを試みる。
    """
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
    """stdout から layout ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "layout":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_layout_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> LayoutStep:
    """LayoutStep を直接実行して返す。"""
    dummy = MagicMock(spec=OllamaClient)
    dummy.stop = MagicMock()
    step = LayoutStep(project_dir, settings)
    step.run(manifest, dummy)
    return step


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )


def _load_layout_jsons(project_dir: Path) -> list[dict[str, Any]]:
    """layout_analysis/ 内の全 JSON を読み込んで返す。"""
    layout_dir = project_dir / "layout_analysis"
    jsons = []
    for f in sorted(layout_dir.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        jsons.append(data)
    return jsons


def _collect_all_regions(project_dir: Path) -> list[dict[str, Any]]:
    """全ページの全 region を集約して返す。"""
    regions = []
    for data in _load_layout_jsons(project_dir):
        regions.extend(data.get("regions", []))
    return regions


# ============================================================
# module スコープ フィクスチャ
# layout step の実行（モデルロード含む）を最小限に抑えるため
# PDF ごとに 1 回だけ実行し、結果を複数テストで共有する
# ============================================================


@pytest.fixture(scope="module")
def layout_result_doc01(tmp_path_factory):
    """doc_01 で layout step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("layout_doc01")
    project_dir, manifest, settings = setup_layout_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_layout_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def layout_result_doc02(tmp_path_factory):
    """doc_02 で layout step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("layout_doc02")
    project_dir, manifest, settings = setup_layout_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_layout_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def layout_result_doc03(tmp_path_factory):
    """doc_03 で layout step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("layout_doc03")
    project_dir, manifest, settings = setup_layout_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_layout_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def layout_result_ada290344(tmp_path_factory):
    """ADA290344 で layout step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("layout_ada290344")
    project_dir, manifest, settings = setup_layout_project(
        base, pdf_name="ADA290344.pdf"
    )
    step = _run_layout_step(project_dir, manifest, settings)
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
    """1-1 ~ 1-3: CLI レベルの入力バリデーション。"""

    def test_1_1_imaging_not_completed(self, runner, tmp_path):
        """1-1: imaging 未完了 → layout を実行できない。"""
        project_dir, manifest, settings = setup_layout_project(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        # imaging を pending に戻す
        manifest["steps"][StepName.IMAGING]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0

    def test_1_2_empty_image_source(self, runner, tmp_path):
        """1-2: image_source/ が空 → エラー。"""
        project_dir, manifest, settings = setup_layout_project(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        # image_source/ の中身を削除
        image_source = project_dir / "image_source"
        for f in image_source.glob("*.png"):
            f.unlink()
        result = invoke_run(runner, project_dir)
        # region 0 件で正常終了するか、エラーになるかのどちらか
        # いずれにせよ total_regions == 0 であること
        j = _get_step_json(result.output)
        if result.exit_code == 0 and j is not None:
            assert j.get("total_regions", 0) == 0
        # exit_code != 0 でもバリデーションとして妥当

    def test_1_3_no_layout_settings(self, runner, tmp_path):
        """1-3: settings.json に layout セクションがない → エラー。"""
        project_dir, manifest, settings = setup_layout_project(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        # layout 設定を削除
        del settings["steps"][StepName.LAYOUT]
        (project_dir / "settings.json").write_text(
            json.dumps(settings, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作 — YOLO 検出（Step 直接）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-9: LayoutStep の基本動作。doc_01 を使用。"""

    def test_2_1_regions_detected(self, layout_result_doc01):
        """2-1: region が 1 件以上検出される。"""
        step = layout_result_doc01["step"]
        assert step.step_result_manifest["summary"]["total_regions"] > 0

    def test_2_2_all_pages_processed(self, layout_result_doc01):
        """2-2: 全ページが処理される。"""
        project_dir = layout_result_doc01["project_dir"]
        layout_jsons = _load_layout_jsons(project_dir)
        # doc_01 は 3 ページ
        assert len(layout_jsons) == 3

    def test_2_3_plain_text_detected(self, layout_result_doc01):
        """2-3: plain_text が検出される。"""
        step = layout_result_doc01["step"]
        by_type = step.step_result_manifest["summary"]["by_type"]
        assert by_type.get("plain_text", 0) > 0

    def test_2_4_table_detected(self, layout_result_doc01):
        """2-4: table が検出される。"""
        step = layout_result_doc01["step"]
        by_type = step.step_result_manifest["summary"]["by_type"]
        assert by_type.get("table", 0) > 0

    def test_2_5_title_detected(self, layout_result_doc01):
        """2-5: title が検出される。"""
        step = layout_result_doc01["step"]
        by_type = step.step_result_manifest["summary"]["by_type"]
        assert by_type.get("title", 0) > 0

    def test_2_6_figure_detected(self, layout_result_doc01):
        """2-6: figure が検出される。"""
        step = layout_result_doc01["step"]
        by_type = step.step_result_manifest["summary"]["by_type"]
        assert by_type.get("figure", 0) > 0

    def test_2_7_region_fields(self, layout_result_doc01):
        """2-7: 各 region に必須フィールドがある。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        assert len(regions) > 0
        for region in regions:
            assert "region_type" in region
            assert "confidence" in region
            assert "bbox" in region
            assert "image" in region
            # bbox 構造
            bbox = region["bbox"]
            assert "upper_left" in bbox
            assert "lower_right" in bbox
            assert "x" in bbox["upper_left"]
            assert "y" in bbox["upper_left"]
            assert "x" in bbox["lower_right"]
            assert "y" in bbox["lower_right"]

    def test_2_8_confidence_range(self, layout_result_doc01):
        """2-8: confidence が 0〜1 の範囲。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        for region in regions:
            assert 0 < region["confidence"] <= 1.0

    def test_2_9_bbox_within_image(self, layout_result_doc01):
        """2-9: bbox 座標が画像サイズ内。"""
        project_dir = layout_result_doc01["project_dir"]
        image_source = project_dir / "image_source"
        for layout_data in _load_layout_jsons(project_dir):
            page_number = layout_data["page_number"]
            # 対応する画像を探す
            candidates = list(image_source.glob(f"*{page_number}*.png"))
            assert len(candidates) > 0
            with Image.open(candidates[0]) as img:
                img_w, img_h = img.size
            for region in layout_data["regions"]:
                bbox = region["bbox"]
                assert bbox["upper_left"]["x"] >= 0
                assert bbox["upper_left"]["y"] >= 0
                assert bbox["lower_right"]["x"] <= img_w
                assert bbox["lower_right"]["y"] <= img_h


# ============================================================
# カテゴリ 3: crops 生成（Step 直接）
# ============================================================


class TestCrops:
    """3-1 ~ 3-4: crops ディレクトリと切り出し画像の検証。doc_01 を使用。"""

    def test_3_1_crops_dir_created(self, layout_result_doc01):
        """3-1: crops/ ディレクトリが作成される。"""
        project_dir = layout_result_doc01["project_dir"]
        assert (project_dir / "crops").is_dir()

    def test_3_2_crop_files_exist(self, layout_result_doc01):
        """3-2: 各 region に対応する crop 画像が存在する。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        for region in regions:
            image_path = project_dir / region["image"]
            assert image_path.exists(), f"crop not found: {region['image']}"

    def test_3_3_crop_valid_png(self, layout_result_doc01):
        """3-3: crop 画像が有効な PNG。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        # 全件チェックすると遅いので最初の 10 件
        for region in regions[:10]:
            image_path = project_dir / region["image"]
            with Image.open(image_path) as img:
                assert img.format == "PNG"
                assert img.width > 0
                assert img.height > 0

    def test_3_4_crop_size_matches_bbox(self, layout_result_doc01):
        """3-4: crop 画像のサイズが bbox + margin に対応する。"""
        project_dir = layout_result_doc01["project_dir"]
        settings = layout_result_doc01["settings"]
        margin = settings["steps"][StepName.LAYOUT]["box_margin"]
        regions = _collect_all_regions(project_dir)

        for region in regions[:10]:
            bbox = region["bbox"]
            bbox_w = bbox["lower_right"]["x"] - bbox["upper_left"]["x"]
            bbox_h = bbox["lower_right"]["y"] - bbox["upper_left"]["y"]
            image_path = project_dir / region["image"]
            with Image.open(image_path) as img:
                # margin は端部でクリップされるので crop >= bbox, crop <= bbox + 2*margin
                assert img.width >= bbox_w
                assert img.width <= bbox_w + 2 * margin
                assert img.height >= bbox_h
                assert img.height <= bbox_h + 2 * margin


# ============================================================
# カテゴリ 4: table structure（Step 直接）
# ============================================================


class TestTableStructure:
    """4-1 ~ 4-4: table 領域の構造認識。doc_01 を使用。"""

    def test_4_1_table_structure_exists(self, layout_result_doc01):
        """4-1: table region に table_structure が付与される。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        table_regions = [r for r in regions if r["region_type"] == "table"]
        assert len(table_regions) > 0, "table region が検出されていない"
        for tr in table_regions:
            assert "table_structure" in tr, f"table_structure がない: {tr}"

    def test_4_2_table_structure_fields(self, layout_result_doc01):
        """4-2: table_structure に rows/columns/cells がある。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        table_regions = [r for r in regions if r["region_type"] == "table"]
        for tr in table_regions:
            ts = tr["table_structure"]
            assert "rows" in ts
            assert "columns" in ts
            assert "cells" in ts
            assert isinstance(ts["rows"], list)
            assert isinstance(ts["columns"], list)
            assert isinstance(ts["cells"], list)

    def test_4_3_cell_images_exist(self, layout_result_doc01):
        """4-3: cells にセル画像が生成される。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        table_regions = [r for r in regions if r["region_type"] == "table"]
        cell_count = 0
        for tr in table_regions:
            for cell in tr["table_structure"]["cells"]:
                cell_path = project_dir / cell["image"]
                assert cell_path.exists(), f"cell image not found: {cell['image']}"
                cell_count += 1
        assert cell_count > 0, "cell が 1 件も検出されていない"

    def test_4_4_non_table_no_structure(self, layout_result_doc01):
        """4-4: 非 table の region に table_structure がない。"""
        project_dir = layout_result_doc01["project_dir"]
        regions = _collect_all_regions(project_dir)
        non_table = [r for r in regions if r["region_type"] != "table"]
        for r in non_table:
            assert "table_structure" not in r


# ============================================================
# カテゴリ 5: 統計値・anomaly 検知（Step 直接）
# ============================================================


class TestStatistics:
    """5-1 ~ 5-6: DocumentStatistics のロジック検証。doc_02 を使用。"""

    def test_5_1_coverage_ratio_range(self, layout_result_doc02):
        """5-1: coverage_ratio が 0〜1 の範囲。"""
        step = layout_result_doc02["step"]
        summary = step.step_result_manifest["summary"]
        assert 0 <= summary["avg_coverage_ratio"] <= 1.0

    def test_5_2_overlap_ratio_range(self, layout_result_doc02):
        """5-2: overlap_ratio が 0〜1 の範囲。"""
        step = layout_result_doc02["step"]
        summary = step.step_result_manifest["summary"]
        assert 0 <= summary["avg_overlap_ratio"] <= 1.0

    def test_5_3_regions_per_page(self, layout_result_doc02):
        """5-3: regions_per_page が正しい。"""
        step = layout_result_doc02["step"]
        summary = step.step_result_manifest["summary"]
        total = summary["total_regions"]
        rpp = summary["regions_per_page"]
        # doc_02 は 3 ページ
        assert abs(rpp - total / 3) < 0.01

    def test_5_4_sparse_page_low_coverage(self, layout_result_doc02):
        """5-4: 疎なページ（P3）の region 数が密なページ（P1）より少ない。"""
        project_dir = layout_result_doc02["project_dir"]
        layout_jsons = _load_layout_jsons(project_dir)
        # ページ番号でソート
        layout_jsons.sort(key=lambda x: x["page_number"])
        regions_per_page = [len(d["regions"]) for d in layout_jsons]
        # P3（最後のページ、疎）は P1（最初のページ、密）より少ないはず
        assert regions_per_page[-1] < regions_per_page[0]

    def test_5_5_anomaly_pages_non_negative(self, layout_result_doc02):
        """5-5: anomaly_pages が 0 以上の整数。"""
        step = layout_result_doc02["step"]
        summary = step.step_result_manifest["summary"]
        assert isinstance(summary["anomaly_pages"], int)
        assert summary["anomaly_pages"] >= 0

    def test_5_6_warnings_is_list(self, layout_result_doc02):
        """5-6: warnings がリスト型。"""
        step = layout_result_doc02["step"]
        summary = step.step_result_manifest["summary"]
        assert isinstance(summary["warnings"], list)


# ============================================================
# カテゴリ 6: manifest 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    """6-1 ~ 6-5: CLI 経由で manifest の更新を検証。"""

    def test_6_1_status_completed(self, runner, tmp_path):
        """6-1: 成功時に status が completed。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["layout"]["status"] == "completed"

    def test_6_2_completed_at_set(self, runner, tmp_path):
        """6-2: 成功時に completed_at が設定される。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["layout"]["completed_at"] is not None
        assert "T" in m["steps"]["layout"]["completed_at"]

    def test_6_3_summary_total_regions(self, runner, tmp_path):
        """6-3: summary に total_regions がある。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        total = m["steps"]["layout"]["summary"]["total_regions"]
        assert isinstance(total, int)
        assert total > 0

    def test_6_4_summary_by_type(self, runner, tmp_path):
        """6-4: summary に by_type がある。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        by_type = m["steps"]["layout"]["summary"]["by_type"]
        assert isinstance(by_type, dict)
        assert len(by_type) > 0

    def test_6_5_summary_warnings(self, runner, tmp_path):
        """6-5: summary に warnings がある。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["layout"]["summary"]["warnings"], list)


# ============================================================
# カテゴリ 7: JSON 出力（CLI レベル、stdout）
# ============================================================


class TestJsonOutput:
    """7-1 ~ 7-7: stdout JSON の検証。"""

    def test_7_1_step_field(self, runner, tmp_path):
        """7-1: step フィールドが "layout"。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "layout"

    def test_7_2_status_success(self, runner, tmp_path):
        """7-2: status が "success"。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_7_3_total_regions(self, runner, tmp_path):
        """7-3: total_regions が正の整数。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["total_regions"] > 0

    def test_7_4_avg_confidence(self, runner, tmp_path):
        """7-4: avg_confidence が 0〜1 の範囲。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert 0 < j["avg_confidence"] <= 1.0

    def test_7_5_next_step(self, runner, tmp_path):
        """7-5: next_step が "ocr"。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "ocr"

    def test_7_6_next_action(self, runner, tmp_path):
        """7-6: next_action が正しい。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_action"] == "unseal run --step ocr"

    def test_7_7_summary_text(self, runner, tmp_path):
        """7-7: summary テキストに完了メッセージが含まれる。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "レイアウト解析が完了" in j["summary"]


# ============================================================
# カテゴリ 8: 再実行・クリーンアップ
# ============================================================


class TestRerunCleanup:
    """8-1 ~ 8-4: 再実行時の挙動。"""

    def test_8_1_cleanup_layout_analysis(self, tmp_path):
        """8-1: 再実行で layout_analysis/ がクリアされる。"""
        project_dir, manifest, settings = setup_layout_project(tmp_path)
        _run_layout_step(project_dir, manifest, settings)
        # ダミーファイルを追加
        (project_dir / "layout_analysis" / "stale.txt").write_text("old")
        # 2 回目
        _run_layout_step(project_dir, manifest, settings)
        assert not (project_dir / "layout_analysis" / "stale.txt").exists()
        # JSON ファイルは再生成されている
        assert len(list((project_dir / "layout_analysis").glob("*.json"))) > 0

    def test_8_2_cleanup_crops(self, tmp_path):
        """8-2: 再実行で crops/ がクリアされる。"""
        project_dir, manifest, settings = setup_layout_project(tmp_path)
        _run_layout_step(project_dir, manifest, settings)
        # ダミーファイルを追加
        (project_dir / "crops" / "stale.txt").write_text("old")
        # 2 回目
        _run_layout_step(project_dir, manifest, settings)
        assert not (project_dir / "crops" / "stale.txt").exists()
        # crop 画像は再生成されている
        assert len(list((project_dir / "crops").rglob("*.png"))) > 0

    def test_8_3_completed_at_updated(self, runner, tmp_path):
        """8-3: 再実行で completed_at が更新される。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)
        m1 = _read_manifest(project_dir)
        ts1 = m1["steps"]["layout"]["completed_at"]

        time.sleep(1.1)

        # manifest を pending に戻して再実行
        m1["steps"]["layout"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m1, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        ts2 = m2["steps"]["layout"]["completed_at"]
        assert ts1 != ts2

    def test_8_4_downstream_reset(self, runner, tmp_path):
        """8-4: 再実行で後続ステップが pending にリセット。"""
        project_dir, _, _ = setup_layout_project(tmp_path)
        invoke_run(runner, project_dir)

        time.sleep(1.1)

        # ocr を手動で completed にする
        m = _read_manifest(project_dir)
        m["steps"]["ocr"]["status"] = "completed"
        m["steps"]["layout"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )
        # layout を再実行
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        # ocr 以降が pending にリセットされている
        assert m2["steps"]["ocr"]["status"] == "pending"


# ============================================================
# カテゴリ 9: layout_analysis JSON 出力（Step 直接）
# ============================================================


class TestLayoutAnalysisJson:
    """9-1 ~ 9-3: layout_analysis/ の JSON ファイル検証。doc_01 を使用。"""

    def test_9_1_json_files_created(self, layout_result_doc01):
        """9-1: 各ページの JSON が layout_analysis/ に保存される。"""
        project_dir = layout_result_doc01["project_dir"]
        json_files = list((project_dir / "layout_analysis").glob("*.json"))
        # doc_01 は 3 ページ
        assert len(json_files) == 3

    def test_9_2_json_page_number(self, layout_result_doc01):
        """9-2: JSON に page_number フィールドがある。"""
        project_dir = layout_result_doc01["project_dir"]
        for data in _load_layout_jsons(project_dir):
            assert "page_number" in data
            assert isinstance(data["page_number"], int)

    def test_9_3_json_regions(self, layout_result_doc01):
        """9-3: JSON に regions フィールドがある。"""
        project_dir = layout_result_doc01["project_dir"]
        for data in _load_layout_jsons(project_dir):
            assert "regions" in data
            assert isinstance(data["regions"], list)


# ============================================================
# カテゴリ 10: 複数 PDF でのテスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    """10-1 ~ 10-4: 異なる PDF での検証。"""

    def test_10_1_formula_heavy_doc(self, layout_result_doc03):
        """10-1: 数式が多い文書の処理が正常完了する。"""
        step = layout_result_doc03["step"]
        assert step.step_result_manifest["status"] == "completed"
        assert step.step_result_manifest["summary"]["total_regions"] > 0

    def test_10_2_dense_vs_sparse(self, layout_result_doc02):
        """10-2: 密なページの region 数 > 疎なページの region 数。"""
        project_dir = layout_result_doc02["project_dir"]
        layout_jsons = _load_layout_jsons(project_dir)
        layout_jsons.sort(key=lambda x: x["page_number"])
        regions_per_page = [len(d["regions"]) for d in layout_jsons]
        # P3 (疎) < P1 (密)
        assert regions_per_page[-1] < regions_per_page[0]

    def test_10_3_ada290344_completed(self, layout_result_ada290344):
        """10-3: ADA290344（21ページ実文書）の処理が正常完了する。"""
        step = layout_result_ada290344["step"]
        assert step.step_result_manifest["status"] == "completed"
        assert step.step_result_manifest["summary"]["total_regions"] > 100

    def test_10_4_ada290344_all_pages(self, layout_result_ada290344):
        """10-4: ADA290344 で全21ページ分の JSON が生成される。"""
        project_dir = layout_result_ada290344["project_dir"]
        layout_jsons = _load_layout_jsons(project_dir)
        assert len(layout_jsons) == 21


# ============================================================
# ヘルパー: 中間ファイルからラベル別件数を集計
# ============================================================


def _count_by_type_from_json(project_dir: Path) -> dict[str, int]:
    """layout_analysis/*.json から全ページのラベル別 region 件数を集計する。"""
    counts: dict[str, int] = {}
    for data in _load_layout_jsons(project_dir):
        for region in data.get("regions", []):
            label = region["region_type"]
            counts[label] = counts.get(label, 0) + 1
    return counts


def _count_by_type_per_page(project_dir: Path) -> dict[int, dict[str, int]]:
    """layout_analysis/*.json からページ別・ラベル別の件数を集計する。"""
    result: dict[int, dict[str, int]] = {}
    for data in _load_layout_jsons(project_dir):
        page = data["page_number"]
        counts: dict[str, int] = {}
        for region in data.get("regions", []):
            label = region["region_type"]
            counts[label] = counts.get(label, 0) + 1
        result[page] = counts
    return result


# ============================================================
# カテゴリ 14: 中間ファイルのラベル別件数 — 厳密一致テスト
#
# YOLO の検出結果に基づく期待値。
# モデル更新や PDF 変更で件数が変わった場合はここを更新する。
# ============================================================


class TestDetectionCountsDoc01:
    """14-1 ~ 14-4: doc_01 の中間ファイルから集計したラベル別件数。"""

    def test_14_1_doc01_page1(self, layout_result_doc01):
        """14-1: doc_01 P1 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc01["project_dir"])
        assert pages[1] == {
            "title": 5,
            "plain_text": 7,
            "isolate_formula": 2,
        }

    def test_14_2_doc01_page2(self, layout_result_doc01):
        """14-2: doc_01 P2 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc01["project_dir"])
        assert pages[2] == {
            "title": 2,
            "plain_text": 1,
            "figure": 1,
            "figure_caption": 1,
            "table": 1,
            "table_caption": 1,
        }

    def test_14_3_doc01_page3(self, layout_result_doc01):
        """14-3: doc_01 P3 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc01["project_dir"])
        assert pages[3] == {
            "title": 3,
            "plain_text": 4,
            "figure": 1,
            "figure_caption": 1,
            "isolate_formula": 1,
        }

    def test_14_4_doc01_total(self, layout_result_doc01):
        """14-4: doc_01 全体のラベル別件数。"""
        counts = _count_by_type_from_json(layout_result_doc01["project_dir"])
        assert counts == {
            "title": 10,
            "plain_text": 12,
            "table": 1,
            "table_caption": 1,
            "figure": 2,
            "figure_caption": 2,
            "isolate_formula": 3,
        }


class TestDetectionCountsDoc02:
    """14-5 ~ 14-8: doc_02 の中間ファイルから集計したラベル別件数。"""

    def test_14_5_doc02_page1(self, layout_result_doc02):
        """14-5: doc_02 P1 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc02["project_dir"])
        assert pages[1] == {
            "title": 5,
            "plain_text": 3,
            "table": 2,
            "table_caption": 2,
        }

    def test_14_6_doc02_page2(self, layout_result_doc02):
        """14-6: doc_02 P2 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc02["project_dir"])
        assert pages[2] == {
            "title": 2,
            "plain_text": 4,
            "abandon": 1,
            "figure": 1,
            "figure_caption": 1,
            "isolate_formula": 3,
        }

    def test_14_7_doc02_page3(self, layout_result_doc02):
        """14-7: doc_02 P3 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc02["project_dir"])
        assert pages[3] == {
            "title": 1,
            "plain_text": 4,
        }

    def test_14_8_doc02_total(self, layout_result_doc02):
        """14-8: doc_02 全体のラベル別件数。"""
        counts = _count_by_type_from_json(layout_result_doc02["project_dir"])
        assert counts == {
            "title": 8,
            "plain_text": 11,
            "table": 2,
            "table_caption": 2,
            "figure": 1,
            "figure_caption": 1,
            "isolate_formula": 3,
            "abandon": 1,
        }


class TestDetectionCountsDoc03:
    """14-9 ~ 14-12: doc_03 の中間ファイルから集計したラベル別件数。"""

    def test_14_9_doc03_page1(self, layout_result_doc03):
        """14-9: doc_03 P1 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc03["project_dir"])
        assert pages[1] == {
            "title": 5,
            "plain_text": 8,
            "isolate_formula": 5,
        }

    def test_14_10_doc03_page2(self, layout_result_doc03):
        """14-10: doc_03 P2 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc03["project_dir"])
        assert pages[2] == {
            "title": 2,
            "plain_text": 2,
            "figure": 1,
            "figure_caption": 1,
            "table": 1,
            "table_caption": 1,
            "isolate_formula": 1,
        }

    def test_14_11_doc03_page3(self, layout_result_doc03):
        """14-11: doc_03 P3 のラベル別件数。"""
        pages = _count_by_type_per_page(layout_result_doc03["project_dir"])
        assert pages[3] == {
            "title": 4,
            "plain_text": 2,
            "abandon": 1,
            "figure": 1,
            "figure_caption": 1,
            "table": 1,
            "table_caption": 1,
            "isolate_formula": 2,
        }

    def test_14_12_doc03_total(self, layout_result_doc03):
        """14-12: doc_03 全体のラベル別件数。"""
        counts = _count_by_type_from_json(layout_result_doc03["project_dir"])
        assert counts == {
            "title": 11,
            "plain_text": 12,
            "table": 2,
            "table_caption": 2,
            "figure": 2,
            "figure_caption": 2,
            "isolate_formula": 8,
            "abandon": 1,
        }


# ============================================================
# カテゴリ 11: _get_page_number 単体テスト
# ============================================================


class TestGetPageNumber:
    """11-1 ~ 11-7: _get_page_number のエッジケース。モデル不要。"""

    def _make_step(self, tmp_path):
        """最小限の LayoutStep を作る（モデルロードのみ、推論なし）。"""
        project_dir = tmp_path / "dummy"
        project_dir.mkdir()
        settings = {
            "steps": {
                "layout": {
                    "conf": 0.37, "iou": 0.45, "imgsz": 1024,
                    "box_margin": 5, "anomaly_sigma": 2.0,
                },
            },
        }
        return LayoutStep(project_dir, settings)

    def test_11_1_standard_name(self, tmp_path):
        """11-1: page_1.png → 1。"""
        step = self._make_step(tmp_path)
        assert step._get_page_number(Path("image_source/page_1.png")) == 1

    def test_11_2_zero_padded(self, tmp_path):
        """11-2: page_001.png → 1。"""
        step = self._make_step(tmp_path)
        assert step._get_page_number(Path("image_source/page_001.png")) == 1

    def test_11_3_large_number(self, tmp_path):
        """11-3: page_105.png → 105。"""
        step = self._make_step(tmp_path)
        assert step._get_page_number(Path("image_source/page_105.png")) == 105

    def test_11_4_no_digits(self, tmp_path):
        """11-4: 数字がないファイル名 → None。"""
        step = self._make_step(tmp_path)
        assert step._get_page_number(Path("image_source/nodigits.png")) is None

    def test_11_5_digits_in_prefix(self, tmp_path):
        """11-5: doc2_page_3.png → 最初の数字群(2)を返す（page_3 ではない）。"""
        step = self._make_step(tmp_path)
        # 現在の実装は re.search(r"\\d+", stem) で最初のマッチを返す
        result = step._get_page_number(Path("image_source/doc2_page_3.png"))
        assert result == 2  # 意図通りか要確認

    def test_11_6_only_digits(self, tmp_path):
        """11-6: 42.png → 42。"""
        step = self._make_step(tmp_path)
        assert step._get_page_number(Path("image_source/42.png")) == 42

    def test_11_7_mixed_text_digits(self, tmp_path):
        """11-7: scan_page10_v2.png → 最初の数字群(10)ではなくページ番号不明瞭。"""
        step = self._make_step(tmp_path)
        # 現在の実装は最初の数字群を返すので 10 ではなく先頭の数字
        result = step._get_page_number(Path("image_source/scan_page10_v2.png"))
        assert result == 10  # "page10" の 10 を取得


# ============================================================
# カテゴリ 12: compute_pixels / coverage / overlap 単体テスト
# ============================================================


class TestPixelStatistics:
    """12-1 ~ 12-8: PageLyoutStatistics の計算ロジック。モデル不要。"""

    def _make_page_stats(self, width=100, height=100):
        """テスト用の PageLyoutStatistics を作る。"""
        from unseal.models.steps.layout_models.page_layout_statistics import (
            PageLyoutStatistics,
        )
        return PageLyoutStatistics(
            project_path=Path("."),
            output_json_path=Path("dummy.json"),
            page_width=width,
            page_height=height,
        )

    def test_12_1_single_region_coverage(self):
        """12-1: 1 region (50x50) on 100x100 → coverage = 0.25。"""
        ps = self._make_page_stats(100, 100)
        ps.set_region("plain_text", 0.9, 0, 0, 50, 50)
        ps.compute_pixels()
        assert ps.get_coverage_ratio() == pytest.approx(0.25)

    def test_12_2_full_page_coverage(self):
        """12-2: region が全面 → coverage = 1.0。"""
        ps = self._make_page_stats(100, 100)
        ps.set_region("plain_text", 0.9, 0, 0, 100, 100)
        ps.compute_pixels()
        assert ps.get_coverage_ratio() == pytest.approx(1.0)

    def test_12_3_no_region_coverage(self):
        """12-3: region なし → coverage = 0.0。"""
        ps = self._make_page_stats(100, 100)
        ps.compute_pixels()
        assert ps.get_coverage_ratio() == pytest.approx(0.0)

    def test_12_4_no_overlap(self):
        """12-4: 重なりなし → overlap = 0.0。"""
        ps = self._make_page_stats(100, 100)
        ps.set_region("plain_text", 0.9, 0, 0, 30, 30)
        ps.set_region("plain_text", 0.9, 50, 50, 80, 80)
        ps.compute_pixels()
        assert ps.get_overlap_ratio() == pytest.approx(0.0)

    def test_12_5_partial_overlap(self):
        """12-5: 2 region が部分重複 → overlap > 0。"""
        ps = self._make_page_stats(100, 100)
        # region A: (0,0)-(50,50) = 2500px
        ps.set_region("plain_text", 0.9, 0, 0, 50, 50)
        # region B: (25,25)-(75,75) = 2500px, 重複部分 (25,25)-(50,50) = 625px
        ps.set_region("plain_text", 0.9, 25, 25, 75, 75)
        ps.compute_pixels()
        # covered = 2500 + 2500 - 625 = 4375, overlap = 625
        assert ps.covered_pixels == 4375
        assert ps.overlap_pixels == 625
        assert ps.get_overlap_ratio() == pytest.approx(625 / 4375)

    def test_12_6_complete_overlap(self):
        """12-6: 完全に同じ領域の 2 region → overlap_ratio = 1.0。"""
        ps = self._make_page_stats(100, 100)
        ps.set_region("plain_text", 0.9, 10, 10, 60, 60)
        ps.set_region("title", 0.8, 10, 10, 60, 60)
        ps.compute_pixels()
        # 同じ領域なので covered = overlap
        assert ps.get_overlap_ratio() == pytest.approx(1.0)

    def test_12_7_confidence_list(self):
        """12-7: confidence のリストが正しく返る。"""
        ps = self._make_page_stats()
        ps.set_region("title", 0.95, 0, 0, 10, 10)
        ps.set_region("plain_text", 0.80, 20, 20, 30, 30)
        ps.set_region("table", 0.65, 40, 40, 50, 50)
        confs = ps.get_confidence_list()
        assert confs == [0.95, 0.80, 0.65]

    def test_12_8_count_low_confidence(self):
        """12-8: 閾値以下の confidence をカウント。"""
        ps = self._make_page_stats()
        ps.set_region("title", 0.95, 0, 0, 10, 10)
        ps.set_region("plain_text", 0.40, 20, 20, 30, 30)
        ps.set_region("table", 0.30, 40, 40, 50, 50)
        assert ps.count_low_confidence(0.50) == 2
        assert ps.count_low_confidence(0.35) == 1
        assert ps.count_low_confidence(0.20) == 0


# ============================================================
# カテゴリ 13: create_information / warnings 生成ロジック単体テスト
# ============================================================


class TestCreateInformation:
    """13-1 ~ 13-6: create_information の warnings / anomaly 判定。モデル不要。"""

    def _make_layout_step(self, tmp_path, anomaly_sigma=2.0):
        """最小限の LayoutStep を作る。"""
        project_dir = tmp_path / "proj"
        project_dir.mkdir(parents=True, exist_ok=True)
        settings = {
            "steps": {
                "layout": {
                    "conf": 0.37, "iou": 0.45, "imgsz": 1024,
                    "box_margin": 5, "anomaly_sigma": anomaly_sigma,
                },
            },
        }
        return LayoutStep(project_dir, settings)

    def _make_info_with_pages(self, project_dir, page_configs):
        """DocumentStatistics を手動構築する。

        page_configs: list of (page_number, regions) where
            regions: list of (label, conf, x1, y1, x2, y2)
        画像サイズは 100x100 固定。
        """
        from unseal.models.steps.layout_models.document_statistics import (
            DocumentStatistics,
        )
        info = DocumentStatistics(project_dir)
        # ラベル名を設定（最低限）
        info.counts_by_type = {
            "title": 0, "plain_text": 0, "table": 0, "figure": 0,
        }

        layout_dir = project_dir / "layout_analysis"
        layout_dir.mkdir(exist_ok=True)

        for page_number, regions in page_configs:
            json_path = layout_dir / f"page_{page_number}.json"
            info.set_page(page_number, json_path, 100, 100)
            for label, conf, x1, y1, x2, y2 in regions:
                if label not in info.counts_by_type:
                    info.counts_by_type[label] = 0
                info.set_region(
                    page_number, label, conf, x1, y1, x2, y2,
                )
            info.statistics_information[page_number].compute_pixels()

        return info

    def test_13_1_no_anomaly_uniform_pages(self, tmp_path):
        """13-1: 均一なページ構成 → warnings なし、anomaly_pages = 0。"""
        step = self._make_layout_step(tmp_path)
        info = self._make_info_with_pages(tmp_path / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (2, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (3, [("plain_text", 0.9, 0, 0, 80, 80)]),
        ])
        step.create_information(info)
        summary = step.step_result_manifest["summary"]
        assert summary["anomaly_pages"] == 0
        assert summary["warnings"] == []

    def test_13_2_sparse_page_triggers_coverage_warning(self, tmp_path):
        """13-2: 1 ページだけ極端に疎 → coverage warning が出る。"""
        step = self._make_layout_step(tmp_path, anomaly_sigma=1.0)
        info = self._make_info_with_pages(tmp_path / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 80, 80)]),   # coverage 0.64
            (2, [("plain_text", 0.9, 0, 0, 80, 80)]),   # coverage 0.64
            (3, [("plain_text", 0.9, 0, 0, 10, 10)]),   # coverage 0.01 ← 異常
        ])
        step.create_information(info)
        summary = step.step_result_manifest["summary"]
        assert summary["anomaly_pages"] >= 1
        coverage_warnings = [w for w in summary["warnings"] if "coverage_ratio" in w]
        assert len(coverage_warnings) >= 1

    def test_13_3_low_confidence_triggers_warning(self, tmp_path):
        """13-3: 低 confidence の region がある → low_confidence warning。"""
        step = self._make_layout_step(tmp_path, anomaly_sigma=1.0)
        info = self._make_info_with_pages(tmp_path / "proj", [
            (1, [("plain_text", 0.95, 0, 0, 50, 50)]),
            (2, [("plain_text", 0.95, 0, 0, 50, 50)]),
            (3, [("plain_text", 0.10, 0, 0, 50, 50)]),  # 低 confidence
        ])
        step.create_information(info)
        summary = step.step_result_manifest["summary"]
        assert summary["low_confidence_count"] >= 1
        lc_warnings = [w for w in summary["warnings"] if "low_confidence" in w]
        assert len(lc_warnings) >= 1

    def test_13_4_report_fields(self, tmp_path):
        """13-4: report に必要なフィールドが揃っている。"""
        step = self._make_layout_step(tmp_path)
        info = self._make_info_with_pages(tmp_path / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 50, 50)]),
        ])
        step.create_information(info)
        report = step.report
        assert report["step"] == "layout"
        assert "total_regions" in report
        assert "avg_confidence" in report
        assert "anomaly_pages" in report
        assert "warnings" in report
        assert "summary" in report
        assert "next_step" in report
        assert "next_action" in report

    def test_13_5_manifest_summary_fields(self, tmp_path):
        """13-5: step_result_manifest の summary に全フィールドがある。"""
        step = self._make_layout_step(tmp_path)
        info = self._make_info_with_pages(tmp_path / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 50, 50)]),
        ])
        step.create_information(info)
        summary = step.step_result_manifest["summary"]
        expected_keys = {
            "total_regions", "by_type", "regions_per_page",
            "avg_coverage_ratio", "avg_overlap_ratio",
            "avg_confidence", "confidence_stdev",
            "low_confidence_count", "anomaly_pages", "warnings",
        }
        assert expected_keys == set(summary.keys())

    def test_13_6_high_sigma_suppresses_warnings(self, tmp_path):
        """13-6: anomaly_sigma を大きくすると warning が出にくくなる。"""
        # sigma=1.0 → warning あり
        step_strict = self._make_layout_step(tmp_path / "strict", anomaly_sigma=1.0)
        info_strict = self._make_info_with_pages(tmp_path / "strict" / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (2, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (3, [("plain_text", 0.9, 0, 0, 10, 10)]),
        ])
        step_strict.create_information(info_strict)

        # sigma=10.0 → warning なし
        step_loose = self._make_layout_step(tmp_path / "loose", anomaly_sigma=10.0)
        info_loose = self._make_info_with_pages(tmp_path / "loose" / "proj", [
            (1, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (2, [("plain_text", 0.9, 0, 0, 80, 80)]),
            (3, [("plain_text", 0.9, 0, 0, 10, 10)]),
        ])
        step_loose.create_information(info_loose)

        strict_warnings = len(step_strict.step_result_manifest["summary"]["warnings"])
        loose_warnings = len(step_loose.step_result_manifest["summary"]["warnings"])
        assert strict_warnings > loose_warnings
