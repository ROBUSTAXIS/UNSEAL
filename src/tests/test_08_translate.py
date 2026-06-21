"""unseal run --step translate テスト。

テスト実行前に test_spec/tools/08_translate/generate_all.bat を実行し、
テスト用中間ファイルを生成しておくこと。
"""

import json
import re
import pytest
from pathlib import Path
from typing import Any

from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.translate_step import TranslateStep
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_translate_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "translate"):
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
    """stdout から translate ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "translate":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_translate_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> TranslateStep:
    """TranslateStep を直接実行して返す。"""
    ollama = OllamaClient(project_dir, settings)
    try:
        step = TranslateStep(project_dir, settings)
        step.run(manifest, ollama)
        return step
    finally:
        ollama.stop()


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )


def _get_translated_md_path(project_dir: Path, settings: dict[str, Any]) -> Path:
    """翻訳済み Markdown ディレクトリのパスを返す。"""
    lang = settings["target_language"]
    return project_dir / "markdown" / lang


def _read_translated_md(project_dir: Path, settings: dict[str, Any]) -> str:
    """翻訳済み 01_chapter.md の内容を返す。"""
    md_dir = _get_translated_md_path(project_dir, settings)
    md_file = md_dir / "01_chapter.md"
    return md_file.read_text(encoding="utf-8")


def _contains_japanese(text: str) -> bool:
    """ひらがな・カタカナ・漢字を含むかチェック。"""
    return bool(re.search(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]", text))


# ============================================================
# module スコープフィクスチャ
# translate は Ollama を使うので PDF ごとに 1 回だけ実行し結果を共有
# ============================================================


@pytest.fixture(scope="module")
def translate_result_doc01(tmp_path_factory):
    """doc_01 で translate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("translate_doc01")
    project_dir, manifest, settings = setup_translate_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_translate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def translate_result_doc02(tmp_path_factory):
    """doc_02 で translate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("translate_doc02")
    project_dir, manifest, settings = setup_translate_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_translate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def translate_result_doc03(tmp_path_factory):
    """doc_03 で translate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("translate_doc03")
    project_dir, manifest, settings = setup_translate_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_translate_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def translate_result_ada290344(tmp_path_factory):
    """ADA290344 で translate step を実行し結果を返す。"""
    base = tmp_path_factory.mktemp("translate_ada290344")
    project_dir, manifest, settings = setup_translate_project(
        base, pdf_name="ADA290344.pdf"
    )
    step = _run_translate_step(project_dir, manifest, settings)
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

    def test_1_1_glossary_not_completed(self, runner, tmp_path):
        """1-1: glossary 未完了で translate を実行するとエラー。"""
        project_dir, _, settings = setup_translate_project(tmp_path)
        # glossary を pending に戻す
        manifest = _read_manifest(project_dir)
        manifest["steps"]["glossary"]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作（Step 直接、doc_01）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-5: 基本動作の検証。"""

    def test_2_1_translate_completed(self, translate_result_doc01):
        """2-1: status が completed。"""
        step = translate_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_2_2_translated_md_created(self, translate_result_doc01):
        """2-2: 翻訳済み Markdown ファイルが生成される。"""
        md_dir = _get_translated_md_path(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        md_files = list(md_dir.glob("*.md"))
        assert len(md_files) > 0

    def test_2_3_chapters_translated_positive(self, translate_result_doc01):
        """2-3: chapters_translated > 0。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        assert summary["chapters_translated"] > 0

    def test_2_4_total_characters_positive(self, translate_result_doc01):
        """2-4: total_characters > 0。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        assert summary["total_characters"] > 0

    def test_2_5_contains_japanese(self, translate_result_doc01):
        """2-5: 翻訳テキストが日本語を含む。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert _contains_japanese(text)


# ============================================================
# カテゴリ 3: 出力ファイル検証（Step 直接、doc_01）
# ============================================================


class TestOutputFiles:
    """3-1 ~ 3-5: 出力ファイルの検証。"""

    def test_3_1_utf8_encoding(self, translate_result_doc01):
        """3-1: UTF-8 で正常に読み込み可能。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert len(text) > 0

    def test_3_2_markdown_header(self, translate_result_doc01):
        """3-2: frontmatter（---）が先頭にある。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert text.startswith("---")

    def test_3_3_blocks_json_created(self, translate_result_doc01):
        """3-3: .blocks.json ファイルが存在。"""
        md_dir = _get_translated_md_path(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        blocks_files = list(md_dir.glob("*.blocks.json"))
        assert len(blocks_files) > 0

    def test_3_4_blocks_json_structure(self, translate_result_doc01):
        """3-4: blocks.json が block_id, type, block, comment を持つ。"""
        md_dir = _get_translated_md_path(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        blocks_file = list(md_dir.glob("*.blocks.json"))[0]
        blocks = json.loads(blocks_file.read_text(encoding="utf-8"))
        assert len(blocks) > 0
        for block in blocks:
            assert "block_id" in block
            assert "type" in block
            assert "block" in block
            assert "comment" in block

    def test_3_5_image_directory_copied(self, translate_result_doc01):
        """3-5: 画像ディレクトリがコピーされている。"""
        md_dir = _get_translated_md_path(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        img_dirs = [d for d in md_dir.iterdir() if d.is_dir()]
        assert len(img_dirs) > 0


# ============================================================
# カテゴリ 4: Markdown 構造維持（Step 直接、doc_01）
# ============================================================


class TestMarkdownStructure:
    """4-1 ~ 4-5: 翻訳後の Markdown 構造が維持されていること。"""

    def test_4_1_headings_preserved(self, translate_result_doc01):
        """4-1: 見出し記号（#）が保持されている。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert re.search(r"^#{1,6}\s", text, re.MULTILINE)

    def test_4_2_block_markers_preserved(self, translate_result_doc01):
        """4-2: ブロックマーカーが存在する。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert "<!-- block:" in text

    def test_4_3_image_refs_untranslated(self, translate_result_doc01):
        """4-3: 画像参照が翻訳されずそのまま。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert re.search(r"!\[.*?\]\(.*?\)", text)

    def test_4_4_math_untranslated(self, translate_result_doc01):
        """4-4: 数式が翻訳されずそのまま。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        # 画像埋め込み形式の数式（eq_NNN.png）または $$ を含む
        has_eq_image = "eq_" in text
        has_math_block = "$$" in text
        assert has_eq_image or has_math_block

    def test_4_5_table_structure_preserved(self, translate_result_doc01):
        """4-5: 表構造（|...|）が保持されている。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        assert re.search(r"\|.*\|", text)


# ============================================================
# カテゴリ 5: 用語集連携（Step 直接、doc_01）
# ============================================================


class TestGlossaryIntegration:
    """5-1 ~ 5-5: glossary.csv との連携。"""

    def test_5_1_glossary_loaded(self, translate_result_doc01):
        """5-1: glossary.csv が読み込まれてエラーなく完了。"""
        step = translate_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_5_2_empty_translation_warned(self, translate_result_doc01):
        """5-2: 対訳空の用語があれば warnings に記録される。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        # warnings はリストであること（空でも可 — 全用語に対訳がある場合）
        assert isinstance(summary.get("warnings", []), list)

    def test_5_3_glossary_terms_reflected(self, translate_result_doc01):
        """5-3: glossary.csv の訳語が翻訳結果に反映されている。"""
        text = _read_translated_md(
            translate_result_doc01["project_dir"],
            translate_result_doc01["settings"],
        )
        # glossary に確実な訳語がある用語が翻訳結果に含まれるか
        # LLM の出力は非決定的なので、複数候補のうち1つでも含まれれば OK
        expected_any = [
            ["熱効率"],                  # thermal efficiency
            ["レイノルズ数"],            # Reynolds number
            ["ヌッセルト数"],            # Nusselt number
            ["プラントル数"],            # Prandtl number
            ["フィルム冷却"],            # film cooling
        ]
        found = 0
        for candidates in expected_any:
            if any(c in text for c in candidates):
                found += 1
        # 5つ中3つ以上あれば glossary が反映されていると判断
        assert found >= 3, f"glossary terms found: {found}/5"

    def test_5_4_glossary_csv_exists(self, translate_result_doc01):
        """5-4: glossary.csv がプロジェクトに存在する。"""
        csv_path = translate_result_doc01["project_dir"] / "glossary.csv"
        assert csv_path.exists()

    def test_5_5_glossary_terms_in_ada290344(self, translate_result_ada290344):
        """5-5: ADA290344 の glossary 訳語が翻訳結果に反映されている。"""
        md_dir = _get_translated_md_path(
            translate_result_ada290344["project_dir"],
            translate_result_ada290344["settings"],
        )
        md_files = list(md_dir.glob("*.md"))
        all_text = "\n".join(f.read_text(encoding="utf-8") for f in md_files)
        expected_any = [
            ["歯面接触解析", "TCA"],     # Tooth Contact Analysis
            ["伝達誤差"],                # transmission errors
            ["ハイポイド歯車"],          # hypoid gears
            ["ピッティング"],            # pitting
        ]
        found = 0
        for candidates in expected_any:
            if any(c in all_text for c in candidates):
                found += 1
        assert found >= 2, f"glossary terms found: {found}/4"


# ============================================================
# カテゴリ 6: 異常検知・警告（Step 直接）
# ============================================================


class TestAnomalyDetection:
    """6-1 ~ 6-3: 翻訳文字比率の統計・異常検知。"""

    def test_6_1_char_rate_positive(self, translate_result_doc01):
        """6-1: translate_character_rate が全チャプターで正の値。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        rates = summary["translate_character_rate"]
        for name, rate in rates.items():
            assert rate > 0, f"{name}: rate={rate}"

    def test_6_2_avg_rate_reasonable(self, translate_result_doc01):
        """6-2: avg_translate_character_rate が妥当な範囲内。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        avg_rate = summary["avg_translate_character_rate"]
        # 英→日の翻訳では文字数が変わるが極端にはならない
        assert 0.3 <= avg_rate <= 5.0, f"avg_rate={avg_rate}"

    def test_6_3_marker_missing_warned(self, translate_result_doc01):
        """6-3: block_marker_missing が記録されている。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        # dict[str, list[int]] であること（空でも可）
        assert isinstance(summary.get("block_marker_missing", {}), dict)


# ============================================================
# カテゴリ 7: manifest 更新（CLI、doc_01）
# ============================================================


class TestManifestUpdate:
    """7-1 ~ 7-5: manifest の translate セクション。"""

    def test_7_1_status_completed(self, translate_result_doc01):
        """7-1: status が completed。"""
        step = translate_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_7_2_completed_at_set(self, translate_result_doc01):
        """7-2: completed_at が ISO 8601 形式。"""
        step = translate_result_doc01["step"]
        completed_at = step.step_result_manifest.get("completed_at", "")
        assert re.match(r"\d{4}-\d{2}-\d{2}T", completed_at)

    def test_7_3_summary_chapters_translated(self, translate_result_doc01):
        """7-3: chapters_translated が正の整数。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["chapters_translated"], int)
        assert summary["chapters_translated"] > 0

    def test_7_4_summary_total_characters(self, translate_result_doc01):
        """7-4: total_characters が正の整数。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        assert isinstance(summary["total_characters"], int)
        assert summary["total_characters"] > 0

    def test_7_5_summary_char_rate(self, translate_result_doc01):
        """7-5: translate_character_rate が dict[str, float]。"""
        summary = translate_result_doc01["step"].step_result_manifest["summary"]
        rates = summary["translate_character_rate"]
        assert isinstance(rates, dict)
        for name, rate in rates.items():
            assert isinstance(rate, (int, float))


# ============================================================
# カテゴリ 8: JSON 出力（CLI、doc_01）
# ============================================================


class TestJsonOutput:
    """8-1 ~ 8-7: stdout JSON の検証。"""

    def test_8_1_step_field(self, runner, tmp_path):
        """8-1: step フィールドが "translate"。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "translate"

    def test_8_2_status_success(self, runner, tmp_path):
        """8-2: status が "success"。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_8_3_summary_text(self, runner, tmp_path):
        """8-3: summary に「翻訳」を含む。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "翻訳" in j["summary"]

    def test_8_4_chapters_translated(self, runner, tmp_path):
        """8-4: chapters_translated が整数。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["chapters_translated"], int)

    def test_8_5_total_characters(self, runner, tmp_path):
        """8-5: total_characters が整数。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["total_characters"], int)

    def test_8_6_next_step(self, runner, tmp_path):
        """8-6: next_step が "evaluate"。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "evaluate"

    def test_8_7_warnings_is_list(self, runner, tmp_path):
        """8-7: warnings がリスト。"""
        project_dir, _, _ = setup_translate_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["warnings"], list)


# ============================================================
# カテゴリ 9: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    """9-1 ~ 9-4: 複数文書での翻訳。"""

    def test_9_1_doc02_translated(self, translate_result_doc02):
        """9-1: doc_02 が正常に翻訳される。"""
        step = translate_result_doc02["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        md_dir = _get_translated_md_path(
            translate_result_doc02["project_dir"],
            translate_result_doc02["settings"],
        )
        assert len(list(md_dir.glob("*.md"))) > 0

    def test_9_2_doc03_math_doc(self, translate_result_doc03):
        """9-2: doc_03（数式多め）が正常に翻訳される。"""
        step = translate_result_doc03["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_9_3_ada290344_large_doc(self, translate_result_ada290344):
        """9-3: ADA290344（実文書）が正常に翻訳される。"""
        step = translate_result_ada290344["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        summary = step.step_result_manifest["summary"]
        assert summary["chapters_translated"] > 1

    def test_9_4_all_docs_translated(
        self,
        translate_result_doc01,
        translate_result_doc02,
        translate_result_doc03,
        translate_result_ada290344,
    ):
        """9-4: 全 PDF で翻訳ファイルが生成される。"""
        for result in [
            translate_result_doc01,
            translate_result_doc02,
            translate_result_doc03,
            translate_result_ada290344,
        ]:
            md_dir = _get_translated_md_path(
                result["project_dir"], result["settings"]
            )
            assert len(list(md_dir.glob("*.md"))) > 0
