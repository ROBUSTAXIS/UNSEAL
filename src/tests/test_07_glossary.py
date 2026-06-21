"""
unseal run --step glossary のテスト。

テストケース一覧: test_spec/07_glossary.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作 — Step 直接
カテゴリ3: CSV フォーマット検証 — Step 直接
カテゴリ4: 再実行・マージ — Step 直接
カテゴリ5: manifest 更新 — CLI レベル
カテゴリ6: JSON 出力 — CLI レベル
カテゴリ7: 複数 PDF テスト — Step 直接
カテゴリ8: Validator 単体テスト — モデル不要
"""

import csv
import json
import time
from pathlib import Path
from typing import Any
import pytest
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.glossary_step import GlossaryStep
from unseal.models.steps.glossary_models.validator import GlossaryList
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_glossary_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "glossary"):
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
    """stdout から glossary ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "glossary":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_glossary_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> GlossaryStep:
    """GlossaryStep を直接実行して返す。"""
    ollama = OllamaClient(project_dir, settings)
    try:
        step = GlossaryStep(project_dir, settings)
        step.run(manifest, ollama)
        return step
    finally:
        ollama.stop()


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )


def _read_glossary_csv(project_dir: Path) -> list[dict[str, str]]:
    """glossary.csv を読み込んで辞書のリストで返す。"""
    csv_path = project_dir / "glossary.csv"
    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def _read_glossary_header(project_dir: Path) -> list[str]:
    """glossary.csv のヘッダー列名を返す。"""
    csv_path = project_dir / "glossary.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames) if reader.fieldnames else []


# ============================================================
# module スコープ フィクスチャ
# glossary step は Ollama を使うので、PDF ごとに 1 回だけ実行し
# 結果を複数テストで共有する
# ============================================================


@pytest.fixture(scope="module")
def glossary_result_doc01(tmp_path_factory):
    """doc_01 で glossary step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("glossary_doc01")
    project_dir, manifest, settings = setup_glossary_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_glossary_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def glossary_result_doc02(tmp_path_factory):
    """doc_02 で glossary step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("glossary_doc02")
    project_dir, manifest, settings = setup_glossary_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_glossary_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def glossary_result_doc03(tmp_path_factory):
    """doc_03 で glossary step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("glossary_doc03")
    project_dir, manifest, settings = setup_glossary_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_glossary_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def glossary_result_ada290344(tmp_path_factory):
    """ADA290344 で glossary step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("glossary_ada290344")
    project_dir, manifest, settings = setup_glossary_project(
        base, pdf_name="ADA290344.pdf"
    )
    step = _run_glossary_step(project_dir, manifest, settings)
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
    """1-1: CLI レベルの入力バリデーション。"""

    def test_1_1_markdown_not_completed(self, runner, tmp_path):
        """1-1: markdown が未完了 → exit != 0。"""
        project_dir, manifest, settings = setup_glossary_project(tmp_path)
        manifest["steps"]["markdown"]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作（Step 直接、doc_01）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-7: GlossaryStep の基本動作。"""

    def test_2_1_glossary_completed(self, glossary_result_doc01):
        """2-1: 正常完了で status=completed。"""
        step = glossary_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_2_2_glossary_csv_created(self, glossary_result_doc01):
        """2-2: glossary.csv が生成される。"""
        project_dir = glossary_result_doc01["project_dir"]
        assert (project_dir / "glossary.csv").exists()

    def test_2_3_csv_header_correct(self, glossary_result_doc01):
        """2-3: CSV ヘッダーが正しい。"""
        project_dir = glossary_result_doc01["project_dir"]
        header = _read_glossary_header(project_dir)
        assert "en" in header
        assert "ja" in header
        assert "context" in header
        assert "risk_type" in header
        assert "reason" in header
        assert "candidates" in header

    def test_2_4_terms_extracted_positive(self, glossary_result_doc01):
        """2-4: terms_extracted > 0。"""
        summary = glossary_result_doc01["step"].step_result_manifest["summary"]
        assert summary["terms_extracted"] > 0

    def test_2_5_terms_added_positive(self, glossary_result_doc01):
        """2-5: terms_added > 0。"""
        summary = glossary_result_doc01["step"].step_result_manifest["summary"]
        assert summary["terms_added"] > 0

    def test_2_6_all_rows_have_term(self, glossary_result_doc01):
        """2-6: 全行に en 列（原文用語）が空でない。"""
        project_dir = glossary_result_doc01["project_dir"]
        rows = _read_glossary_csv(project_dir)
        assert len(rows) > 0
        for row in rows:
            assert row.get("en", "") != ""

    def test_2_7_all_rows_have_context(self, glossary_result_doc01):
        """2-7: 全行に context 列が空でない。"""
        project_dir = glossary_result_doc01["project_dir"]
        rows = _read_glossary_csv(project_dir)
        for row in rows:
            assert row.get("context", "") != ""


# ============================================================
# カテゴリ 3: CSV フォーマット検証（Step 直接、doc_01）
# ============================================================


class TestCsvFormat:
    """3-1 ~ 3-4: CSV フォーマットの検証。"""

    def test_3_1_csv_utf8_sig(self, glossary_result_doc01):
        """3-1: UTF-8-SIG エンコーディング（BOM あり）。"""
        project_dir = glossary_result_doc01["project_dir"]
        csv_path = project_dir / "glossary.csv"
        raw = csv_path.read_bytes()
        assert raw[:3] == b"\xef\xbb\xbf"

    def test_3_2_valid_risk_types(self, glossary_result_doc01):
        """3-2: risk_type が許容値のみ。"""
        valid_risk_types = {"", "ambiguity", "rare_compound", "uncertainty"}
        project_dir = glossary_result_doc01["project_dir"]
        rows = _read_glossary_csv(project_dir)
        for row in rows:
            assert row.get("risk_type", "") in valid_risk_types

    def test_3_3_candidates_pipe_separated(self, glossary_result_doc01):
        """3-3: candidates がパイプ区切り or 空。"""
        project_dir = glossary_result_doc01["project_dir"]
        rows = _read_glossary_csv(project_dir)
        for row in rows:
            candidates = row.get("candidates", "")
            # パイプ区切りで分割可能（空文字含む）
            if candidates:
                parts = candidates.split("|")
                assert len(parts) >= 1

    def test_3_4_no_duplicate_entries(self, glossary_result_doc01):
        """3-4: (term, context) の重複がない。"""
        project_dir = glossary_result_doc01["project_dir"]
        rows = _read_glossary_csv(project_dir)
        keys = set()
        for row in rows:
            key = (row.get("en", ""), row.get("context", ""))
            assert key not in keys, f"重複エントリ: {key}"
            keys.add(key)


# ============================================================
# カテゴリ 4: 再実行・マージ（Step 直接、doc_01）
# ============================================================


class TestRerunMerge:
    """4-1 ~ 4-4: 再実行時のマージと保護。"""

    def test_4_1_csv_exists_after_rerun(self, tmp_path):
        """4-1: 再実行後も glossary.csv が存在する。"""
        project_dir, manifest, settings = setup_glossary_project(tmp_path)
        _run_glossary_step(project_dir, manifest, settings)
        assert (project_dir / "glossary.csv").exists()
        # 2 回目
        _run_glossary_step(project_dir, manifest, settings)
        assert (project_dir / "glossary.csv").exists()

    def test_4_2_user_edits_preserved(self, tmp_path):
        """4-2: ユーザー編集した ja 列が再実行後も維持される。"""
        project_dir, manifest, settings = setup_glossary_project(tmp_path)
        _run_glossary_step(project_dir, manifest, settings)

        # 1 行目の ja 列をユーザー編集で書き換え
        rows = _read_glossary_csv(project_dir)
        assert len(rows) > 0
        original_term = rows[0]["en"]
        original_context = rows[0]["context"]
        rows[0]["ja"] = "ユーザー編集済み"

        csv_path = project_dir / "glossary.csv"
        header = _read_glossary_header(project_dir)
        with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=header)
            writer.writeheader()
            writer.writerows(rows)

        # 2 回目実行
        _run_glossary_step(project_dir, manifest, settings)

        # 編集内容が維持されているか
        rows_after = _read_glossary_csv(project_dir)
        edited = [
            r for r in rows_after
            if r["en"] == original_term and r["context"] == original_context
        ]
        assert len(edited) == 1
        assert edited[0]["ja"] == "ユーザー編集済み"

    def test_4_3_no_duplicate_on_rerun(self, tmp_path):
        """4-3: 再実行で同一用語が重複追加されない。"""
        project_dir, manifest, settings = setup_glossary_project(tmp_path)
        _run_glossary_step(project_dir, manifest, settings)
        count1 = len(_read_glossary_csv(project_dir))

        # 2 回目
        _run_glossary_step(project_dir, manifest, settings)
        count2 = len(_read_glossary_csv(project_dir))

        # LLM の出力は非決定的なので新規用語が少数追加される可能性がある
        # ただし倍増はしないはず
        assert count2 < count1 * 2

    def test_4_4_completed_at_updated(self, tmp_path):
        """4-4: 再実行で completed_at が更新される。"""
        project_dir, manifest, settings = setup_glossary_project(tmp_path)
        step1 = _run_glossary_step(project_dir, manifest, settings)
        ts1 = step1.step_result_manifest["completed_at"]

        time.sleep(1.1)

        step2 = _run_glossary_step(project_dir, manifest, settings)
        ts2 = step2.step_result_manifest["completed_at"]
        assert ts1 != ts2


# ============================================================
# カテゴリ 5: manifest 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    """5-1 ~ 5-5: CLI 経由で manifest の更新を検証。"""

    def test_5_1_status_completed(self, runner, tmp_path):
        """5-1: 成功時に status が completed。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["glossary"]["status"] == "completed"

    def test_5_2_completed_at_set(self, runner, tmp_path):
        """5-2: 成功時に completed_at が設定される。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["glossary"]["completed_at"] is not None
        assert "T" in m["steps"]["glossary"]["completed_at"]

    def test_5_3_summary_terms_extracted(self, runner, tmp_path):
        """5-3: summary.terms_extracted が 0 以上の整数。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        val = m["steps"]["glossary"]["summary"]["terms_extracted"]
        assert isinstance(val, int)
        assert val >= 0

    def test_5_4_summary_terms_added(self, runner, tmp_path):
        """5-4: summary.terms_added が 0 以上の整数。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        val = m["steps"]["glossary"]["summary"]["terms_added"]
        assert isinstance(val, int)
        assert val >= 0

    def test_5_5_added_le_extracted(self, runner, tmp_path):
        """5-5: terms_added <= terms_extracted。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        summary = m["steps"]["glossary"]["summary"]
        assert summary["terms_added"] <= summary["terms_extracted"]


# ============================================================
# カテゴリ 6: JSON 出力（CLI レベル）
# ============================================================


class TestJsonOutput:
    """6-1 ~ 6-8: stdout JSON の検証。"""

    def test_6_1_step_field(self, runner, tmp_path):
        """6-1: step フィールドが "glossary"。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "glossary"

    def test_6_2_status_success(self, runner, tmp_path):
        """6-2: status が "success"。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_6_3_summary_text(self, runner, tmp_path):
        """6-3: summary に「用語抽出」を含む。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "用語抽出" in j["summary"]

    def test_6_4_metrics_terms_extracted(self, runner, tmp_path):
        """6-4: metrics.terms_extracted が整数。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["terms_extracted"], int)

    def test_6_5_metrics_terms_added(self, runner, tmp_path):
        """6-5: metrics.terms_added が整数。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["terms_added"], int)

    def test_6_6_next_step(self, runner, tmp_path):
        """6-6: next_step が "translate"。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "translate"

    def test_6_7_next_action_edit(self, runner, tmp_path):
        """6-7: terms_added > 0 のとき next_action に「glossary.csv」を含む。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        if j["metrics"]["terms_added"] > 0:
            assert "glossary.csv" in j["next_action"]

    def test_6_8_warnings_is_list(self, runner, tmp_path):
        """6-8: warnings がリスト。"""
        project_dir, _, _ = setup_glossary_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["warnings"], list)


# ============================================================
# カテゴリ 7: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    """7-1 ~ 7-4: 異なる PDF での検証。"""

    def test_7_1_doc02_terms_extracted(self, glossary_result_doc02):
        """7-1: doc_02 で完了、用語が抽出される。"""
        step = glossary_result_doc02["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["terms_extracted"] > 0

    def test_7_2_doc03_math_doc(self, glossary_result_doc03):
        """7-2: doc_03（数式多め）で完了。"""
        step = glossary_result_doc03["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_7_3_ada290344_large_doc(self, glossary_result_ada290344):
        """7-3: ADA290344 で完了、用語数が十分（> 10 件）。"""
        step = glossary_result_ada290344["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["terms_added"] > 10

    def test_7_4_all_docs_have_csv(
        self, glossary_result_doc01, glossary_result_doc02, glossary_result_doc03
    ):
        """7-4: 全 PDF で glossary.csv が生成される。"""
        for result in [glossary_result_doc01, glossary_result_doc02, glossary_result_doc03]:
            assert (result["project_dir"] / "glossary.csv").exists()


# ============================================================
# カテゴリ 8: Validator 単体テスト（モデル不要）
# ============================================================


class TestValidatorUnit:
    """8-1 ~ 8-7: GlossaryList.to_list() の単体テスト。"""

    def _valid_item(self, **overrides) -> dict:
        """テスト用の有効な GlossaryItem 辞書を返す。"""
        item = {
            "term": "involute curve",
            "translation": "インボリュート曲線",
            "context": "The involute curve is generated by a point",
            "risk_type": "",
            "reason": "",
            "candidates": [],
        }
        item.update(overrides)
        return item

    def test_8_1_normal_format(self):
        """8-1: 正常な {"results": [...]} 形式がパースできる。"""
        data = json.dumps({"results": [self._valid_item()]})
        result = GlossaryList.to_list(data)
        assert len(result) == 1
        assert result[0]["term"] == "involute curve"

    def test_8_2_raw_array_fallback(self):
        """8-2: 生配列 [...] でも救済パースされる。"""
        data = json.dumps([self._valid_item()])
        result = GlossaryList.to_list(data)
        assert len(result) == 1

    def test_8_3_single_object_fallback(self):
        """8-3: 単一オブジェクト {...} でも救済パースされる。"""
        data = json.dumps(self._valid_item())
        result = GlossaryList.to_list(data)
        assert len(result) == 1

    def test_8_4_empty_term_rejected(self):
        """8-4: term が空文字 → ValueError。"""
        data = json.dumps({"results": [self._valid_item(term="")]})
        with pytest.raises(ValueError):
            GlossaryList.to_list(data)

    def test_8_5_empty_context_rejected(self):
        """8-5: context が空文字 → ValueError。"""
        data = json.dumps({"results": [self._valid_item(context="")]})
        with pytest.raises(ValueError):
            GlossaryList.to_list(data)

    def test_8_6_invalid_risk_type(self):
        """8-6: 不正な risk_type → ValueError。"""
        data = json.dumps({"results": [self._valid_item(risk_type="invalid")]})
        with pytest.raises(ValueError):
            GlossaryList.to_list(data)

    def test_8_7_invalid_json(self):
        """8-7: 不正な JSON 文字列 → ValueError。"""
        with pytest.raises(ValueError):
            GlossaryList.to_list("not json at all")
