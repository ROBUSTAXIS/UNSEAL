"""
unseal run --step figure のテスト。

テストケース一覧: test_spec/04_figure.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作 — Step 直接
カテゴリ3: manifest 更新 — CLI レベル
カテゴリ4: JSON 出力 — CLI レベル
カテゴリ5: 再実行・冪等性 — CLI + Step 直接
カテゴリ6: 複数 PDF テスト — Step 直接
"""

import json
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.figure_step import FigureStep
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_figure_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "figure"):
    """unseal run --step <step> を実行するヘルパー。"""
    return runner.invoke(app, ["run", str(project_dir), "--step", step])


def _extract_all_json(output: str) -> list[dict]:
    """stdout 出力から全ての JSON オブジェクトを抽出する。"""
    results = []
    if not output:
        return results
    lines = output.strip().splitlines()
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("{"):
            for end in range(len(lines), i, -1):
                candidate = "\n".join(lines[i:end])
                try:
                    results.append(json.loads(candidate))
                    i = end
                    break
                except json.JSONDecodeError:
                    continue
            else:
                i += 1
        else:
            i += 1
    return results


def _get_step_json(output: str) -> dict | None:
    """stdout から figure ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "figure":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_figure_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> FigureStep:
    """FigureStep を直接実行して返す。"""
    dummy = MagicMock(spec=OllamaClient)
    dummy.stop = MagicMock()
    step = FigureStep(project_dir, settings)
    step.run(manifest, dummy)
    return step


# ============================================================
# カテゴリ 1: 入力バリデーション（CLI レベル）
# ============================================================


class TestInputValidation:
    """1-1 ~ 1-3: CLI レベルの入力バリデーション。"""

    def test_1_1_ocr_not_completed(self, runner, tmp_path):
        """1-1: ocr が未完了 → exit != 0。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        # ocr を pending に戻す
        manifest["steps"]["ocr"]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0

    def test_1_2_no_crops_dir(self, runner, tmp_path):
        """1-2: crops/ ディレクトリが存在しない → total_size_mb=0 で完了。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        # crops/ を削除
        import shutil
        crops_dir = project_dir / "crops"
        if crops_dir.exists():
            shutil.rmtree(crops_dir)
        result = invoke_run(runner, project_dir)
        # エラーにはならず完了する（size=0）
        assert result.exit_code == 0
        m = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        assert m["steps"]["figure"]["summary"]["total_size_mb"] == 0.0



# ============================================================
# カテゴリ 2: 基本動作（Step 直接）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-7: FigureStep の基本動作。"""

    def test_2_1_figure_completed(self, tmp_path):
        """2-1: 正常完了で status=completed。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_2_2_figures_count(self, tmp_path):
        """2-2: figures_count が layout の by_type.figure と一致。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        layout_figures = (
            manifest.get("steps", {})
            .get("layout", {})
            .get("summary", {})
            .get("by_type", {})
            .get("figure", 0)
        )
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["summary"]["figures_count"] == layout_figures

    def test_2_3_tables_count(self, tmp_path):
        """2-3: tables_count が layout の by_type.table と一致。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        layout_tables = (
            manifest.get("steps", {})
            .get("layout", {})
            .get("summary", {})
            .get("by_type", {})
            .get("table", 0)
        )
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["summary"]["tables_count"] == layout_tables

    def test_2_4_total_size_positive(self, tmp_path):
        """2-4: crops/ が空でなければ total_size_mb > 0。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        crops_dir = project_dir / "crops"
        has_crops = crops_dir.exists() and any(crops_dir.rglob("*.png"))
        step = _run_figure_step(project_dir, manifest, settings)
        if has_crops:
            assert step.step_result_manifest["summary"]["total_size_mb"] > 0

    def test_2_5_total_size_precision(self, tmp_path):
        """2-5: total_size_mb が小数第1位に丸められている。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        step = _run_figure_step(project_dir, manifest, settings)
        size = step.step_result_manifest["summary"]["total_size_mb"]
        assert size == round(size, 1)

    def test_2_6_note_message(self, tmp_path):
        """2-6: note に Phase 1 メッセージが含まれる。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        step = _run_figure_step(project_dir, manifest, settings)
        note = step.step_result_manifest["summary"]["note"]
        assert "Phase 1" in note

    def test_2_7_crops_unchanged(self, tmp_path):
        """2-7: figure ステップ実行前後で crops/ のファイル数が同一。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        crops_dir = project_dir / "crops"
        before = set(f.name for f in crops_dir.rglob("*.png")) if crops_dir.exists() else set()
        _run_figure_step(project_dir, manifest, settings)
        after = set(f.name for f in crops_dir.rglob("*.png")) if crops_dir.exists() else set()
        assert before == after


# ============================================================
# カテゴリ 3: manifest 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    """3-1 ~ 3-6: CLI 経由で manifest の更新を検証。"""

    def _read_manifest(self, project_dir: Path) -> dict[str, Any]:
        return json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )

    def test_3_1_status_completed(self, runner, tmp_path):
        """3-1: 成功時に status が completed。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["figure"]["status"] == "completed"

    def test_3_2_completed_at_set(self, runner, tmp_path):
        """3-2: 成功時に completed_at が設定される。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["figure"]["completed_at"] is not None
        assert "T" in m["steps"]["figure"]["completed_at"]

    def test_3_3_summary_figures_count(self, runner, tmp_path):
        """3-3: summary.figures_count が整数。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert isinstance(m["steps"]["figure"]["summary"]["figures_count"], int)

    def test_3_4_summary_tables_count(self, runner, tmp_path):
        """3-4: summary.tables_count が整数。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert isinstance(m["steps"]["figure"]["summary"]["tables_count"], int)

    def test_3_5_summary_total_size_mb(self, runner, tmp_path):
        """3-5: summary.total_size_mb が float。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert isinstance(m["steps"]["figure"]["summary"]["total_size_mb"], float)

    def test_3_6_summary_note(self, runner, tmp_path):
        """3-6: summary.note が文字列。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert isinstance(m["steps"]["figure"]["summary"]["note"], str)
        assert len(m["steps"]["figure"]["summary"]["note"]) > 0


# ============================================================
# カテゴリ 4: JSON 出力（CLI レベル）
# ============================================================


class TestJsonOutput:
    """4-1 ~ 4-6: stdout JSON の検証。"""

    def test_4_1_step_field(self, runner, tmp_path):
        """4-1: step フィールドが "figure"。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "figure"

    def test_4_2_status_success(self, runner, tmp_path):
        """4-2: status が "success"。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_4_3_summary_text(self, runner, tmp_path):
        """4-3: summary に "図形処理完了" を含む。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "図形処理完了" in j["summary"]

    def test_4_4_summary_counts_in_text(self, runner, tmp_path):
        """4-4: summary に図・表の件数情報を含む。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "図" in j["summary"]
        assert "表" in j["summary"]
        assert "件" in j["summary"]

    def test_4_5_next_step(self, runner, tmp_path):
        """4-5: next_step が "integrate"。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "integrate"

    def test_4_6_next_action(self, runner, tmp_path):
        """4-6: next_action が "unseal run --step integrate"。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_action"] == "unseal run --step integrate"


# ============================================================
# カテゴリ 5: 再実行・冪等性
# ============================================================


class TestRerunIdempotency:
    """5-1 ~ 5-4: 再実行時の挙動。"""

    def test_5_1_idempotent_result(self, tmp_path):
        """5-1: 2回実行で summary 値が同一。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        step1 = _run_figure_step(project_dir, manifest, settings)
        summary1 = step1.step_result_manifest["summary"].copy()
        step2 = _run_figure_step(project_dir, manifest, settings)
        summary2 = step2.step_result_manifest["summary"].copy()
        assert summary1 == summary2

    def test_5_2_completed_at_updated(self, runner, tmp_path):
        """5-2: 再実行で completed_at が更新される。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)
        m1 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        ts1 = m1["steps"]["figure"]["completed_at"]

        time.sleep(1.1)

        # figure を pending に戻して再実行
        m1["steps"]["figure"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m1, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        ts2 = m2["steps"]["figure"]["completed_at"]
        assert ts1 != ts2

    def test_5_3_downstream_reset(self, runner, tmp_path):
        """5-3: 再実行で後続ステップが pending にリセット。"""
        project_dir, _, _ = setup_figure_project(tmp_path)
        invoke_run(runner, project_dir)

        time.sleep(1.1)

        # integrate を手動で completed にする
        m = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        m["steps"]["integrate"]["status"] = "completed"
        m["steps"]["figure"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        assert m2["steps"]["integrate"]["status"] == "pending"

    def test_5_4_crops_not_modified(self, tmp_path):
        """5-4: 再実行で crops/ のファイル数・サイズが不変。"""
        project_dir, manifest, settings = setup_figure_project(tmp_path)
        crops_dir = project_dir / "crops"

        def get_crops_info():
            if not crops_dir.exists():
                return {}
            return {f.name: f.stat().st_size for f in crops_dir.rglob("*.png")}

        before = get_crops_info()
        _run_figure_step(project_dir, manifest, settings)
        after = get_crops_info()
        assert before == after


# ============================================================
# カテゴリ 6: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePdf:
    """6-1 ~ 6-3: 各テスト PDF での動作確認。"""

    def test_6_1_doc02_table_heavy(self, tmp_path):
        """6-1: doc_02 で完了、tables_count >= 2。"""
        project_dir, manifest, settings = setup_figure_project(
            tmp_path, pdf_name="layout_test_doc_02.pdf"
        )
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["tables_count"] >= 2

    def test_6_2_doc03_figure_heavy(self, tmp_path):
        """6-2: doc_03 で完了、figures_count >= 2。"""
        project_dir, manifest, settings = setup_figure_project(
            tmp_path, pdf_name="layout_test_doc_03.pdf"
        )
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["figures_count"] >= 2

    def test_6_3_ada290344_large_doc(self, tmp_path):
        """6-3: ADA290344 で完了、figures_count >= 11、tables_count >= 4。"""
        project_dir, manifest, settings = setup_figure_project(
            tmp_path, pdf_name="ADA290344.pdf"
        )
        step = _run_figure_step(project_dir, manifest, settings)
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["figures_count"] >= 11
        assert step.step_result_manifest["summary"]["tables_count"] >= 4

    def test_6_4_size_matches_actual(self, tmp_path):
        """6-4: 全 PDF で total_size_mb が crops/ 実サイズと一致。"""
        for pdf_name in [
            "layout_test_doc_01.pdf",
            "layout_test_doc_02.pdf",
            "layout_test_doc_03.pdf",
            "ADA290344.pdf",
        ]:
            project_dir, manifest, settings = setup_figure_project(
                tmp_path / Path(pdf_name).stem, pdf_name=pdf_name
            )
            step = _run_figure_step(project_dir, manifest, settings)

            # 実際の crops/ サイズを計算
            crops_dir = project_dir / "crops"
            actual_bytes = 0
            if crops_dir.exists():
                for img in crops_dir.rglob("*.png"):
                    actual_bytes += img.stat().st_size
            actual_mb = round(actual_bytes / (1024 * 1024), 1)

            assert step.step_result_manifest["summary"]["total_size_mb"] == actual_mb
