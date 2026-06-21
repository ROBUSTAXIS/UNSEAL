"""unseal run --step evaluate テスト。

テスト実行前に test_spec/tools/09_evaluate/generate_all.bat を実行し、
テスト用中間ファイル（translate 完了状態）を生成しておくこと。
evaluate は Ollama（gemma3:12b）を使うので、各 PDF につき 1 回だけ
ステップを実行し結果を module スコープで共有する。
"""

import json
import re
import pytest
from pathlib import Path
from typing import Any

from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.evaluate_step import EvaluateStep
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_evaluate_project


# 校閲結果の type として許容される値（validator.ReviewItem と一致）
VALID_ISSUE_TYPES = {
    "mistranslation",
    "omission",
    "addition",
    "structural_error",
}


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "evaluate"):
    """unseal run --step <step> を実行するヘルパー。"""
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
    """stdout から evaluate ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "evaluate":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_evaluate_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> EvaluateStep:
    """EvaluateStep を直接実行して返す。"""
    ollama = OllamaClient(project_dir, settings)
    try:
        step = EvaluateStep(project_dir, settings)
        step.run(manifest, ollama)
        return step
    finally:
        ollama.stop()


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )


def _evaluate_dir(project_dir: Path) -> Path:
    """evaluate 中間データの出力先ディレクトリ。"""
    return project_dir / "evaluate"


def _read_evaluate_jsons(project_dir: Path) -> list[dict[str, Any]]:
    """evaluate/*.json を全て読み込んで返す。"""
    eval_dir = _evaluate_dir(project_dir)
    return [
        json.loads(p.read_text(encoding="utf-8"))
        for p in eval_dir.glob("*.json")
    ]


# ============================================================
# module スコープフィクスチャ
# evaluate は Ollama を使うので PDF ごとに 1 回だけ実行し結果を共有
# ============================================================


@pytest.fixture(scope="module")
def evaluate_result_doc01(tmp_path_factory):
    """doc_01 で evaluate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("evaluate_doc01")
    project_dir, manifest, settings = setup_evaluate_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_evaluate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def evaluate_result_doc02(tmp_path_factory):
    """doc_02 で evaluate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("evaluate_doc02")
    project_dir, manifest, settings = setup_evaluate_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_evaluate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def evaluate_result_doc03(tmp_path_factory):
    """doc_03 で evaluate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("evaluate_doc03")
    project_dir, manifest, settings = setup_evaluate_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_evaluate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def evaluate_result_ada290344(tmp_path_factory):
    """ADA290344 で evaluate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("evaluate_ada290344")
    project_dir, manifest, settings = setup_evaluate_project(
        base, pdf_name="ADA290344.pdf"
    )
    step = _run_evaluate_step(project_dir, manifest, settings)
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
    """1-1: 前提ステップ未完了。"""

    def test_1_1_translate_not_completed(self, runner, tmp_path):
        """1-1: translate 未完了で evaluate を実行するとエラー。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        # translate を pending に戻す
        manifest = _read_manifest(project_dir)
        manifest["steps"]["translate"]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作（Step 直接、doc_01）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-4: 基本動作の検証。"""

    def test_2_1_evaluate_completed(self, evaluate_result_doc01):
        """2-1: status が completed。"""
        step = evaluate_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_2_2_evaluate_dir_created(self, evaluate_result_doc01):
        """2-2: evaluate ディレクトリが生成される。"""
        eval_dir = _evaluate_dir(evaluate_result_doc01["project_dir"])
        assert eval_dir.exists() and eval_dir.is_dir()

    def test_2_3_chapters_evaluated_positive(self, evaluate_result_doc01):
        """2-3: chapters_evaluated > 0。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert summary["chapters_evaluated"] > 0

    def test_2_4_summary_keys_present(self, evaluate_result_doc01):
        """2-4: summary に必須キーが揃っている。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        for key in (
            "chapters_evaluated",
            "issues_by_type",
            "issues_by_severity",
            "total_issues",
            "llm_questions",
            "warnings",
        ):
            assert key in summary, f"missing key: {key}"


# ============================================================
# カテゴリ 3: 出力ファイル検証（Step 直接、doc_01）
# ============================================================


class TestOutputFiles:
    """3-1 ~ 3-4: evaluate/*.json の検証。"""

    def test_3_1_json_files_created(self, evaluate_result_doc01):
        """3-1: 章ごとの JSON ファイルが生成される。"""
        json_files = list(_evaluate_dir(evaluate_result_doc01["project_dir"]).glob("*.json"))
        assert len(json_files) > 0

    def test_3_2_json_count_matches_chapters(self, evaluate_result_doc01):
        """3-2: JSON ファイル数が chapters_evaluated と一致。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        json_files = list(_evaluate_dir(evaluate_result_doc01["project_dir"]).glob("*.json"))
        assert len(json_files) == summary["chapters_evaluated"]

    def test_3_3_json_utf8_loadable(self, evaluate_result_doc01):
        """3-3: 各 JSON が UTF-8 で正常に読み込める。"""
        chapters = _read_evaluate_jsons(evaluate_result_doc01["project_dir"])
        assert len(chapters) > 0

    def test_3_4_chapter_json_structure(self, evaluate_result_doc01):
        """3-4: 各 JSON が chapter, llm_findings を持つ。"""
        chapters = _read_evaluate_jsons(evaluate_result_doc01["project_dir"])
        for chapter in chapters:
            assert "chapter" in chapter
            assert "llm_findings" in chapter
            assert isinstance(chapter["llm_findings"], list)


# ============================================================
# カテゴリ 4: 校閲結果（findings）の内容検証（Step 直接、doc_01）
# ============================================================


class TestFindings:
    """4-1 ~ 4-4: llm_findings の各要素が妥当な構造であること。"""

    def _all_findings(self, project_dir: Path) -> list[dict[str, Any]]:
        findings = []
        for chapter in _read_evaluate_jsons(project_dir):
            findings.extend(chapter["llm_findings"])
        return findings

    def test_4_1_finding_required_fields(self, evaluate_result_doc01):
        """4-1: 各 finding が block_id, type, text を持つ。"""
        findings = self._all_findings(evaluate_result_doc01["project_dir"])
        for f in findings:
            assert "block_id" in f
            assert "type" in f
            assert "text" in f

    def test_4_2_block_id_is_int(self, evaluate_result_doc01):
        """4-2: block_id が整数。"""
        findings = self._all_findings(evaluate_result_doc01["project_dir"])
        for f in findings:
            assert isinstance(f["block_id"], int)

    def test_4_3_type_is_valid(self, evaluate_result_doc01):
        """4-3: type が許容される種別のいずれか。"""
        findings = self._all_findings(evaluate_result_doc01["project_dir"])
        for f in findings:
            assert f["type"] in VALID_ISSUE_TYPES, f"unexpected type: {f['type']}"

    def test_4_4_severity_attached(self, evaluate_result_doc01):
        """4-4: 各 finding に severity（整数）が付与されている。"""
        findings = self._all_findings(evaluate_result_doc01["project_dir"])
        for f in findings:
            assert "severity" in f
            assert isinstance(f["severity"], int)


# ============================================================
# カテゴリ 5: 集計・レポート（Step 直接、doc_01）
# ============================================================


class TestReportAggregation:
    """5-1 ~ 5-5: summary の集計値とフィルタリング。"""

    def test_5_1_total_issues_is_int(self, evaluate_result_doc01):
        """5-1: total_issues が 0 以上の整数。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["total_issues"], int)
        assert summary["total_issues"] >= 0

    def test_5_2_issues_by_type_is_dict(self, evaluate_result_doc01):
        """5-2: issues_by_type が dict[str, int]。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        by_type = summary["issues_by_type"]
        assert isinstance(by_type, dict)
        for k, v in by_type.items():
            assert isinstance(v, int)

    def test_5_3_issues_by_severity_is_dict(self, evaluate_result_doc01):
        """5-3: issues_by_severity が dict[str, int]。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        by_sev = summary["issues_by_severity"]
        assert isinstance(by_sev, dict)
        for k, v in by_sev.items():
            assert isinstance(v, int)

    def test_5_4_filtered_by_severity_threshold(self, evaluate_result_doc01):
        """5-4: 集計対象 type は全て severity_threshold 以上。"""
        step = evaluate_result_doc01["step"]
        settings = evaluate_result_doc01["settings"]
        eval_setting = settings["steps"]["evaluate"]
        threshold = eval_setting.get("severity_threshold", 2)
        severity_map = eval_setting.get("severity_map", {})

        summary = step.step_result_manifest["summary"]
        for issue_type in summary["issues_by_type"].keys():
            assert severity_map.get(issue_type, 0) >= threshold, (
                f"{issue_type} が閾値 {threshold} 未満なのに集計されている"
            )

    def test_5_5_total_issues_matches_sum(self, evaluate_result_doc01):
        """5-5: total_issues が issues_by_type の合計と一致。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert summary["total_issues"] == sum(summary["issues_by_type"].values())


# ============================================================
# カテゴリ 6: llm_questions / warnings（Step 直接、doc_01）
# ============================================================


class TestQuestionsAndWarnings:
    """6-1 ~ 6-3: llm_questions と warnings の構造。"""

    def test_6_1_llm_questions_is_list(self, evaluate_result_doc01):
        """6-1: llm_questions がリスト。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["llm_questions"], list)

    def test_6_2_llm_questions_structure(self, evaluate_result_doc01):
        """6-2: llm_questions の各要素が chapter, block_id, question を持つ。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        for q in summary["llm_questions"]:
            assert "chapter" in q
            assert "block_id" in q
            assert "question" in q

    def test_6_3_warnings_is_list(self, evaluate_result_doc01):
        """6-3: warnings がリスト（空でも可）。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["warnings"], list)


# ============================================================
# カテゴリ 7: manifest 更新（Step 直接、doc_01）
# ============================================================


class TestManifestUpdate:
    """7-1 ~ 7-3: manifest の evaluate セクション。"""

    def test_7_1_status_completed(self, evaluate_result_doc01):
        """7-1: status が completed。"""
        step = evaluate_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_7_2_completed_at_set(self, evaluate_result_doc01):
        """7-2: completed_at が ISO 8601 形式。"""
        step = evaluate_result_doc01["step"]
        completed_at = step.step_result_manifest.get("completed_at", "")
        assert re.match(r"\d{4}-\d{2}-\d{2}T", completed_at)

    def test_7_3_chapters_evaluated_is_int(self, evaluate_result_doc01):
        """7-3: chapters_evaluated が正の整数。"""
        summary = evaluate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["chapters_evaluated"], int)
        assert summary["chapters_evaluated"] > 0


# ============================================================
# カテゴリ 8: JSON 出力（CLI、doc_01）
# ============================================================


class TestJsonOutput:
    """8-1 ~ 8-6: stdout JSON の検証。"""

    def test_8_1_step_field(self, runner, tmp_path):
        """8-1: step フィールドが "evaluate"。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "evaluate"

    def test_8_2_status_success(self, runner, tmp_path):
        """8-2: status が "success"。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_8_3_summary_text(self, runner, tmp_path):
        """8-3: summary に「評価」を含む。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "評価" in j["summary"]

    def test_8_4_chapters_evaluated(self, runner, tmp_path):
        """8-4: chapters_evaluated が整数。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["chapters_evaluated"], int)

    def test_8_5_next_step_none(self, runner, tmp_path):
        """8-5: evaluate は最終ステップなので next_step が null。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j.get("next_step") is None

    def test_8_6_warnings_is_list(self, runner, tmp_path):
        """8-6: warnings がリスト。"""
        project_dir, _, _ = setup_evaluate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["warnings"], list)


# ============================================================
# カテゴリ 9: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    """9-1 ~ 9-4: 複数文書での評価。"""

    def test_9_1_doc02_evaluated(self, evaluate_result_doc02):
        """9-1: doc_02 が正常に評価される。"""
        step = evaluate_result_doc02["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert len(list(_evaluate_dir(evaluate_result_doc02["project_dir"]).glob("*.json"))) > 0

    def test_9_2_doc03_math_doc(self, evaluate_result_doc03):
        """9-2: doc_03（数式多め）が正常に評価される。"""
        step = evaluate_result_doc03["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_9_3_ada290344_large_doc(self, evaluate_result_ada290344):
        """9-3: ADA290344（実文書・複数章）が正常に評価される。"""
        step = evaluate_result_ada290344["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        summary = step.step_result_manifest["summary"]
        assert summary["chapters_evaluated"] > 1

    def test_9_4_all_docs_evaluated(
        self,
        evaluate_result_doc01,
        evaluate_result_doc02,
        evaluate_result_doc03,
        evaluate_result_ada290344,
    ):
        """9-4: 全 PDF で evaluate JSON が生成される。"""
        for result in [
            evaluate_result_doc01,
            evaluate_result_doc02,
            evaluate_result_doc03,
            evaluate_result_ada290344,
        ]:
            json_files = list(_evaluate_dir(result["project_dir"]).glob("*.json"))
            assert len(json_files) > 0
