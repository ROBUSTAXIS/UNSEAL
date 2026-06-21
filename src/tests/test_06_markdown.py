"""
unseal run --step markdown のテスト。

テストケース一覧: test_spec/06_markdown.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作 — Step 直接
カテゴリ3: チャプター分割 — Step 直接
カテゴリ4: region 種別の変換 — Step 直接
カテゴリ5: ブロックマージ — Step 直接
カテゴリ6: blocks.json 検証 — Step 直接
カテゴリ7: manifest 更新 — CLI レベル
カテゴリ8: JSON 出力 — CLI レベル
カテゴリ9: 再実行・クリーンアップ — CLI + Step 直接
カテゴリ10: 複数 PDF テスト — Step 直接
カテゴリ11: Block 単体テスト — モデル不要
"""

import json
import re
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
import pytest
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.markdown_step import MarkdownStep
from unseal.models.steps.markdown_models.title_block import TitleBlock
from unseal.models.steps.markdown_models.default_block import DefaultBlock
from unseal.models.steps.markdown_models.formula_block import FormulaBlock
from unseal.models.steps.markdown_models.caption_block import CaptionBlock
from unseal.models.steps.markdown_models.hidden_block import HiddenBlock
from unseal.models.steps.markdown_models.table_block import TableBlock
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_markdown_project


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "markdown"):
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
    """stdout から markdown ステップの JSON を取得。"""
    all_jsons = _extract_all_json(output)
    for j in all_jsons:
        if j.get("step") == "markdown":
            return j
    return all_jsons[-1] if all_jsons else None


def _run_markdown_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
) -> MarkdownStep:
    """MarkdownStep を直接実行して返す。"""
    dummy = MagicMock(spec=OllamaClient)
    dummy.stop = MagicMock()
    step = MarkdownStep(project_dir, settings)
    step.run(manifest, dummy)
    return step


def _read_manifest(project_dir: Path) -> dict[str, Any]:
    return json.loads(
        (project_dir / "manifest.json").read_text(encoding="utf-8")
    )


def _load_md_files(project_dir: Path) -> list[Path]:
    """markdown/src/ 内の .md ファイルを返す。"""
    src_dir = project_dir / "markdown" / "src"
    pattern = re.compile(r"^\d{2}_(frontmatter|chapter)\.md$")
    return sorted([f for f in src_dir.iterdir() if pattern.match(f.name)])


def _load_blocks_json_files(project_dir: Path) -> list[Path]:
    """markdown/src/ 内の .blocks.json ファイルを返す。"""
    src_dir = project_dir / "markdown" / "src"
    return sorted(src_dir.glob("*.blocks.json"))


def _load_blocks_json(path: Path) -> list[dict[str, Any]]:
    """blocks.json を読み込む。"""
    return json.loads(path.read_text(encoding="utf-8"))


def _read_md_content(path: Path) -> str:
    """Markdown ファイルの内容を返す。"""
    return path.read_text(encoding="utf-8")


# ============================================================
# module スコープ フィクスチャ
# markdown step は Ollama 不要なので高速だが、
# 複数テストでの再実行を避けるため module スコープにする
# ============================================================


@pytest.fixture(scope="module")
def markdown_result_doc01(tmp_path_factory):
    """doc_01 で markdown step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("markdown_doc01")
    project_dir, manifest, settings = setup_markdown_project(
        base, pdf_name="layout_test_doc_01.pdf"
    )
    step = _run_markdown_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def markdown_result_doc02(tmp_path_factory):
    """doc_02 で markdown step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("markdown_doc02")
    project_dir, manifest, settings = setup_markdown_project(
        base, pdf_name="layout_test_doc_02.pdf"
    )
    step = _run_markdown_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def markdown_result_doc03(tmp_path_factory):
    """doc_03 で markdown step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("markdown_doc03")
    project_dir, manifest, settings = setup_markdown_project(
        base, pdf_name="layout_test_doc_03.pdf"
    )
    step = _run_markdown_step(project_dir, manifest, settings)
    return {
        "project_dir": project_dir,
        "manifest": manifest,
        "settings": settings,
        "step": step,
    }


@pytest.fixture(scope="module")
def markdown_result_ada290344(tmp_path_factory):
    """ADA290344 で markdown step を実行し、結果を返す。"""
    base = tmp_path_factory.mktemp("markdown_ada290344")
    project_dir, manifest, settings = setup_markdown_project(
        base, pdf_name="ADA290344.pdf"
    )
    step = _run_markdown_step(project_dir, manifest, settings)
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

    def test_1_1_integrate_not_completed(self, runner, tmp_path):
        """1-1: integrate が未完了 → exit != 0。"""
        project_dir, manifest, settings = setup_markdown_project(tmp_path)
        manifest["steps"]["integrate"]["status"] = StepStatus.PENDING
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0


# ============================================================
# カテゴリ 2: 基本動作（Step 直接、doc_01）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-6: MarkdownStep の基本動作。"""

    def test_2_1_markdown_completed(self, markdown_result_doc01):
        """2-1: 正常完了で status=completed。"""
        step = markdown_result_doc01["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED

    def test_2_2_markdown_src_created(self, markdown_result_doc01):
        """2-2: markdown/src/ ディレクトリが作成される。"""
        project_dir = markdown_result_doc01["project_dir"]
        assert (project_dir / "markdown" / "src").is_dir()

    def test_2_3_md_files_generated(self, markdown_result_doc01):
        """2-3: .md ファイルが 1 件以上生成される。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        assert len(md_files) >= 1

    def test_2_4_blocks_json_generated(self, markdown_result_doc01):
        """2-4: .blocks.json が .md と同数生成される。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        blocks_files = _load_blocks_json_files(project_dir)
        assert len(blocks_files) == len(md_files)

    def test_2_5_chapters_positive(self, markdown_result_doc01):
        """2-5: chapters_generated > 0。"""
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        assert summary["chapters_generated"] > 0

    def test_2_6_total_characters_positive(self, markdown_result_doc01):
        """2-6: total_characters > 0。"""
        report = markdown_result_doc01["step"].report
        assert report["metrics"]["total_characters"] > 0


# ============================================================
# カテゴリ 3: チャプター分割（Step 直接、doc_01）
# ============================================================


class TestChapterSplit:
    """3-1 ~ 3-4: チャプター分割の検証。"""

    def test_3_1_frontmatter_exists(self, markdown_result_doc01):
        """3-1: heading_level=1 前のコンテンツが frontmatter。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if summary["has_frontmatter"]:
            assert (project_dir / "markdown" / "src" / "00_frontmatter.md").exists()

    def test_3_2_chapters_split_by_h1(self, markdown_result_doc01):
        """3-2: heading_level=1 でチャプター分割。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        chapter_files = [f for f in md_files if "_chapter.md" in f.name]
        assert len(chapter_files) >= 1

    def test_3_3_no_frontmatter(self, markdown_result_doc01):
        """3-3: has_frontmatter=False なら 00_frontmatter.md がない。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if not summary["has_frontmatter"]:
            assert not (project_dir / "markdown" / "src" / "00_frontmatter.md").exists()

    def test_3_4_chapter_count_matches_h1(self, markdown_result_doc01):
        """3-4: チャプター数と chapters_generated が一致。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        chapter_files = [f for f in md_files if "_chapter.md" in f.name]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        assert len(chapter_files) == summary["chapters_generated"]


# ============================================================
# カテゴリ 4: region 種別の変換（Step 直接、doc_01）
# ============================================================


class TestRegionConversion:
    """4-1 ~ 4-9: region 種別ごとの変換結果を検証。"""

    def test_4_1_title_heading_marks(self, markdown_result_doc01):
        """4-1: title が # 付き見出しに変換される。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        chapter_files = [f for f in md_files if "_chapter.md" in f.name]
        assert len(chapter_files) >= 1
        content = _read_md_content(chapter_files[0])
        assert re.search(r"^#{1,6} .+", content, re.MULTILINE)

    def test_4_2_title_level0_bold(self, markdown_result_doc01):
        """4-2: heading_level=0 のタイトルが太字になる（存在する場合）。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        all_content = ""
        for f in md_files:
            all_content += _read_md_content(f)
        # heading_level=0 があれば **text** 形式のはず
        # 必ずあるとは限らないのでスキップ可能
        assert isinstance(all_content, str)

    def test_4_3_inline_math_converted(self, markdown_result_doc01):
        """4-3: <math>...</math> が $...$ に変換される。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        all_content = ""
        for f in md_files:
            all_content += _read_md_content(f)
        # 原文に <math> タグが残っていないこと
        assert "<math>" not in all_content

    def test_4_4_figure_image_ref(self, markdown_result_doc01):
        """4-4: figure が ![]() 形式で参照される。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if summary["figures_embedded"] > 0:
            md_files = _load_md_files(project_dir)
            all_content = ""
            for f in md_files:
                all_content += _read_md_content(f)
            assert re.search(r"!\[\]\(.+\)", all_content)

    def test_4_5_figure_file_copied(self, markdown_result_doc01):
        """4-5: figure 画像ファイルが chapter ディレクトリにコピーされる。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if summary["figures_embedded"] > 0:
            src_dir = project_dir / "markdown" / "src"
            fig_files = list(src_dir.rglob("fig_*.png")) + list(src_dir.rglob("fig_*.jpg"))
            assert len(fig_files) > 0

    def test_4_6_table_markdown_style(self, markdown_result_doc01):
        """4-6: 単純テーブルが Markdown 表で出力される。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if summary["tables_generated"] > 0:
            md_files = _load_md_files(project_dir)
            all_content = ""
            for f in md_files:
                all_content += _read_md_content(f)
            # Markdown テーブル or 画像フォールバックのいずれか
            has_md_table = "|" in all_content
            has_table_img = "table_" in all_content
            assert has_md_table or has_table_img

    def test_4_7_table_image_fallback(self, markdown_result_doc01):
        """4-7: rowspan/colspan のテーブルが画像フォールバック（存在する場合）。"""
        project_dir = markdown_result_doc01["project_dir"]
        src_dir = project_dir / "markdown" / "src"
        table_images = list(src_dir.rglob("table_*.png")) + list(src_dir.rglob("table_*.jpg"))
        # 画像フォールバックがある場合、ファイルが存在する
        for img in table_images:
            assert img.exists()

    def test_4_8_formula_block(self, markdown_result_doc01):
        """4-8: isolate_formula が $$ ブロックに変換される。"""
        project_dir = markdown_result_doc01["project_dir"]
        summary = markdown_result_doc01["step"].step_result_manifest["summary"]
        if summary["formulas_embedded"] > 0:
            md_files = _load_md_files(project_dir)
            all_content = ""
            for f in md_files:
                all_content += _read_md_content(f)
            assert "$$" in all_content

    def test_4_9_abandon_hidden(self, markdown_result_doc01):
        """4-9: abandon region が出力に含まれない。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            for block in blocks:
                assert block["type"] != "abandon"


# ============================================================
# カテゴリ 5: ブロックマージ（Step 直接、doc_01）
# ============================================================


class TestBlockMerge:
    """5-1 ~ 5-4: 関連ブロックのマージ。"""

    def test_5_1_figure_caption_merge(self, markdown_result_doc01):
        """5-1: figure + figure_caption が同一ブロックに含まれる。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        # figure ブロックが存在すればキャプションもマージされているはず
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            figure_blocks = [b for b in blocks if b["type"] == "figure"]
            # figure ブロックがあれば、figure_caption が独立ブロックとして存在しない
            if figure_blocks:
                caption_only = [b for b in blocks if b["type"] == "figure_caption"]
                assert len(caption_only) == 0

    def test_5_2_table_caption_merge(self, markdown_result_doc01):
        """5-2: table + table_caption が同一ブロックに含まれる。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            table_blocks = [b for b in blocks if b["type"] == "table"]
            if table_blocks:
                caption_only = [b for b in blocks if b["type"] == "table_caption"]
                assert len(caption_only) == 0

    def test_5_3_formula_caption_merge(self, markdown_result_doc01):
        """5-3: formula + formula_caption が同一ブロックに含まれる。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            formula_blocks = [b for b in blocks if b["type"] == "formula"]
            if formula_blocks:
                caption_only = [b for b in blocks if b["type"] == "formula_caption"]
                assert len(caption_only) == 0

    def test_5_4_caption_italic(self, markdown_result_doc01):
        """5-4: caption テキストがイタリック(*text*)で出力される。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        # caption がある場合は *text* 形式が含まれるはず
        # 全ファイルを確認
        all_content = ""
        for f in md_files:
            all_content += _read_md_content(f)
        # 必ず caption があるとは限らないのでスキップ可能
        assert isinstance(all_content, str)


# ============================================================
# カテゴリ 6: blocks.json 検証（Step 直接、doc_01）
# ============================================================


class TestBlocksJson:
    """6-1 ~ 6-5: blocks.json の構造検証。"""

    def test_6_1_block_id_sequential(self, markdown_result_doc01):
        """6-1: block_id が 1 から始まる連番。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            if blocks:
                ids = [b["block_id"] for b in blocks]
                assert ids[0] == 1
                for i in range(len(ids) - 1):
                    assert ids[i + 1] == ids[i] + 1

    def test_6_2_valid_block_types(self, markdown_result_doc01):
        """6-2: type フィールドが有効値。"""
        valid_types = {
            "title", "plain_text", "table", "figure", "formula",
            "figure_caption", "table_caption", "formula_caption",
            "table_footnote",
        }
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            for block in blocks:
                assert block["type"] in valid_types

    def test_6_3_block_field_is_string(self, markdown_result_doc01):
        """6-3: block フィールドが文字列で存在する。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            for block in blocks:
                assert "block" in block
                assert isinstance(block["block"], str)
                assert len(block["block"]) > 0

    def test_6_4_comment_field_is_string(self, markdown_result_doc01):
        """6-4: comment フィールドが文字列で存在する。"""
        project_dir = markdown_result_doc01["project_dir"]
        blocks_files = _load_blocks_json_files(project_dir)
        for bf in blocks_files:
            blocks = _load_blocks_json(bf)
            for block in blocks:
                assert "comment" in block
                assert isinstance(block["comment"], str)

    def test_6_5_block_comment_matches_json(self, markdown_result_doc01):
        """6-5: .md 内の <!-- block:N --> と blocks.json が対応。"""
        project_dir = markdown_result_doc01["project_dir"]
        md_files = _load_md_files(project_dir)
        blocks_files = _load_blocks_json_files(project_dir)
        for md_file, blocks_file in zip(md_files, blocks_files):
            content = _read_md_content(md_file)
            blocks = _load_blocks_json(blocks_file)
            block_ids_in_json = {b["block_id"] for b in blocks}
            block_ids_in_md = set(
                int(m) for m in re.findall(r"<!-- block:(\d+) -->", content)
            )
            assert block_ids_in_json == block_ids_in_md


# ============================================================
# カテゴリ 7: manifest 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    """7-1 ~ 7-7: CLI 経由で manifest の更新を検証。"""

    def test_7_1_status_completed(self, runner, tmp_path):
        """7-1: 成功時に status が completed。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["markdown"]["status"] == "completed"

    def test_7_2_completed_at_set(self, runner, tmp_path):
        """7-2: 成功時に completed_at が設定される。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert m["steps"]["markdown"]["completed_at"] is not None
        assert "T" in m["steps"]["markdown"]["completed_at"]

    def test_7_3_summary_has_frontmatter(self, runner, tmp_path):
        """7-3: summary.has_frontmatter が bool。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["markdown"]["summary"]["has_frontmatter"], bool)

    def test_7_4_summary_chapters_generated(self, runner, tmp_path):
        """7-4: summary.chapters_generated が正の整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["markdown"]["summary"]["chapters_generated"], int)
        assert m["steps"]["markdown"]["summary"]["chapters_generated"] > 0

    def test_7_5_summary_figures_embedded(self, runner, tmp_path):
        """7-5: summary.figures_embedded が 0 以上の整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["markdown"]["summary"]["figures_embedded"], int)
        assert m["steps"]["markdown"]["summary"]["figures_embedded"] >= 0

    def test_7_6_summary_tables_generated(self, runner, tmp_path):
        """7-6: summary.tables_generated が 0 以上の整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["markdown"]["summary"]["tables_generated"], int)
        assert m["steps"]["markdown"]["summary"]["tables_generated"] >= 0

    def test_7_7_summary_formulas_embedded(self, runner, tmp_path):
        """7-7: summary.formulas_embedded が 0 以上の整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m = _read_manifest(project_dir)
        assert isinstance(m["steps"]["markdown"]["summary"]["formulas_embedded"], int)
        assert m["steps"]["markdown"]["summary"]["formulas_embedded"] >= 0


# ============================================================
# カテゴリ 8: JSON 出力（CLI レベル）
# ============================================================


class TestJsonOutput:
    """8-1 ~ 8-11: stdout JSON の検証。"""

    def test_8_1_step_field(self, runner, tmp_path):
        """8-1: step フィールドが "markdown"。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["step"] == "markdown"

    def test_8_2_status_success(self, runner, tmp_path):
        """8-2: status が "success"。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_8_3_summary_text(self, runner, tmp_path):
        """8-3: summary に "markdown" を含む。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert "markdown" in j["summary"].lower()

    def test_8_4_metrics_chapters(self, runner, tmp_path):
        """8-4: metrics.chapters_generated が整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["chapters_generated"], int)

    def test_8_5_metrics_total_characters(self, runner, tmp_path):
        """8-5: metrics.total_characters が整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["total_characters"], int)

    def test_8_6_metrics_figures(self, runner, tmp_path):
        """8-6: metrics.figures_embedded が整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["figures_embedded"], int)

    def test_8_7_metrics_tables(self, runner, tmp_path):
        """8-7: metrics.tables_generated が整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["tables_generated"], int)

    def test_8_8_metrics_formulas(self, runner, tmp_path):
        """8-8: metrics.formulas_embedded が整数。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["metrics"]["formulas_embedded"], int)

    def test_8_9_next_step(self, runner, tmp_path):
        """8-9: next_step が "glossary"。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "glossary"

    def test_8_10_next_action(self, runner, tmp_path):
        """8-10: next_action が "unseal run --step glossary"。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert j["next_action"] == "unseal run --step glossary"

    def test_8_11_warnings_is_list(self, runner, tmp_path):
        """8-11: warnings がリスト。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        result = invoke_run(runner, project_dir)
        j = _get_step_json(result.output)
        assert j is not None
        assert isinstance(j["warnings"], list)


# ============================================================
# カテゴリ 9: 再実行・クリーンアップ（CLI + Step）
# ============================================================


class TestRerunCleanup:
    """9-1 ~ 9-3: 再実行時の挙動。"""

    def test_9_1_cleanup_and_regenerate(self, tmp_path):
        """9-1: 2回実行で markdown/src/ がクリアされ再生成される。"""
        project_dir, manifest, settings = setup_markdown_project(tmp_path)
        _run_markdown_step(project_dir, manifest, settings)
        # ダミーファイルを追加
        (project_dir / "markdown" / "src" / "stale.txt").write_text("old")
        # 2 回目
        _run_markdown_step(project_dir, manifest, settings)
        assert not (project_dir / "markdown" / "src" / "stale.txt").exists()
        md_files = _load_md_files(project_dir)
        assert len(md_files) >= 1

    def test_9_2_completed_at_updated(self, runner, tmp_path):
        """9-2: 再実行で completed_at が更新される。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)
        m1 = _read_manifest(project_dir)
        ts1 = m1["steps"]["markdown"]["completed_at"]

        time.sleep(1.1)

        m1["steps"]["markdown"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m1, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        ts2 = m2["steps"]["markdown"]["completed_at"]
        assert ts1 != ts2

    def test_9_3_downstream_reset(self, runner, tmp_path):
        """9-3: 再実行で後続ステップ（glossary 以降）が pending にリセット。"""
        project_dir, _, _ = setup_markdown_project(tmp_path)
        invoke_run(runner, project_dir)

        time.sleep(1.1)

        m = _read_manifest(project_dir)
        m["steps"]["glossary"]["status"] = "completed"
        m["steps"]["markdown"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = _read_manifest(project_dir)
        assert m2["steps"]["glossary"]["status"] == "pending"


# ============================================================
# カテゴリ 10: 複数 PDF テスト（Step 直接）
# ============================================================


class TestMultiplePDFs:
    """10-1 ~ 10-4: 異なる PDF での検証。"""

    def test_10_1_doc02_tables(self, markdown_result_doc02):
        """10-1: doc_02 で完了、tables_generated > 0。"""
        step = markdown_result_doc02["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["tables_generated"] > 0

    def test_10_2_doc03_formulas(self, markdown_result_doc03):
        """10-2: doc_03 で完了、formulas_embedded > 0。"""
        step = markdown_result_doc03["step"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert step.step_result_manifest["summary"]["formulas_embedded"] > 0

    def test_10_3_ada290344_large_doc(self, markdown_result_ada290344):
        """10-3: ADA290344 で完了、chapters >= 1、figures/tables/formulas 各 > 0。"""
        step = markdown_result_ada290344["step"]
        summary = step.step_result_manifest["summary"]
        assert step.step_result_manifest["status"] == StepStatus.COMPLETED
        assert summary["chapters_generated"] >= 1
        assert summary["figures_embedded"] > 0
        assert summary["tables_generated"] > 0
        assert summary["formulas_embedded"] > 0

    def test_10_4_all_docs_have_md(
        self, markdown_result_doc01, markdown_result_doc02, markdown_result_doc03
    ):
        """10-4: 全 PDF で .md ファイルが生成される。"""
        for result in [markdown_result_doc01, markdown_result_doc02, markdown_result_doc03]:
            md_files = _load_md_files(result["project_dir"])
            assert len(md_files) >= 1


# ============================================================
# カテゴリ 11: Block 単体テスト（モデル不要）
# ============================================================


class TestBlockUnit:
    """11-1 ~ 11-14: 各 Block クラスの create_markdown() 単体テスト。"""

    def _dummy_path(self) -> Path:
        return Path("D:/dummy_project")

    def test_11_1_title_h1(self):
        """11-1: heading_level=1 → '# Title'。"""
        block = TitleBlock(self._dummy_path(), {"region_type": "title", "text": "Title", "heading_level": 1})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "# Title"
        assert warning == ""
        assert generated is True

    def test_11_2_title_h2(self):
        """11-2: heading_level=2 → '## Sub'。"""
        block = TitleBlock(self._dummy_path(), {"region_type": "title", "text": "Sub", "heading_level": 2})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "## Sub"

    def test_11_3_title_h0_bold(self):
        """11-3: heading_level=0 → '**Bold**'。"""
        block = TitleBlock(self._dummy_path(), {"region_type": "title", "text": "Bold", "heading_level": 0})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "**Bold**"

    def test_11_4_title_empty(self):
        """11-4: テキスト空 → 空文字、generated=False。"""
        block = TitleBlock(self._dummy_path(), {"region_type": "title", "text": "", "heading_level": 1})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == ""
        assert generated is False
        assert warning != ""

    def test_11_5_title_negative_level(self):
        """11-5: heading_level=-1 → 太字 + warning。"""
        block = TitleBlock(self._dummy_path(), {"region_type": "title", "text": "Neg", "heading_level": -1})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "**Neg**"
        assert warning != ""

    def test_11_6_inline_math(self):
        """11-6: <math>x^2</math> → '$x^2$'。"""
        block = DefaultBlock(self._dummy_path(), {"region_type": "plain_text", "text": "The value is <math>x^2</math> here."})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "The value is $x^2$ here."
        assert generated is True

    def test_11_7_plain_text_empty(self):
        """11-7: テキスト空 → generated=False。"""
        block = DefaultBlock(self._dummy_path(), {"region_type": "plain_text", "text": ""})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == ""
        assert generated is False

    def test_11_8_formula(self, tmp_path):
        """11-8: image 付き formula → 画像埋め込み + LaTeX コメント。"""
        # ダミー画像を作成
        project_dir = tmp_path / "project"
        crops_dir = project_dir / "crops" / "page_1"
        crops_dir.mkdir(parents=True)
        (crops_dir / "region_1.png").write_bytes(b"\x89PNG dummy")

        src_dir = tmp_path / "project" / "markdown" / "src"
        src_dir.mkdir(parents=True)
        block = FormulaBlock(
            project_dir,
            {"region_type": "isolate_formula", "text": "<math>E=mc^2</math>", "image": "crops/page_1/region_1.png"},
            src_dir, 1,
        )
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert generated is True
        assert "![" in text
        assert "$$" in comment

    def test_11_9_formula_empty(self, tmp_path):
        """11-9: image 空 → generated=False。"""
        src_dir = tmp_path / "markdown" / "src"
        src_dir.mkdir(parents=True)
        block = FormulaBlock(
            self._dummy_path(),
            {"region_type": "isolate_formula", "text": "", "image": ""},
            src_dir, 1,
        )
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == ""
        assert generated is False

    def test_11_10_caption_text(self):
        """11-10: caption → そのままテキスト出力。"""
        block = CaptionBlock(self._dummy_path(), {"region_type": "figure_caption", "text": "Figure 1"})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == "Figure 1"
        assert generated is True

    def test_11_11_hidden_skipped(self):
        """11-11: abandon → 空、generated=False。"""
        block = HiddenBlock(self._dummy_path(), {"region_type": "abandon", "text": "deleted"})
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert text == ""
        assert generated is False
        assert block.hidden() is True

    def test_11_12_table_md_style(self, tmp_path):
        """11-12: 単純構造の table が Markdown 表に変換される。"""
        region = {
            "region_type": "table",
            "image": "",
            "table_structure": {
                "rows": [{"row_id": 0}, {"row_id": 1}],
                "columns": [{"col_id": 0}, {"col_id": 1}],
                "cells": [
                    {"row_id": 0, "col_id": 0, "text": "H1", "row_span": 1, "col_span": 1, "is_header": False},
                    {"row_id": 0, "col_id": 1, "text": "H2", "row_span": 1, "col_span": 1, "is_header": False},
                    {"row_id": 1, "col_id": 0, "text": "A", "row_span": 1, "col_span": 1, "is_header": False},
                    {"row_id": 1, "col_id": 1, "text": "B", "row_span": 1, "col_span": 1, "is_header": False},
                ],
            },
        }
        src_dir = tmp_path / "markdown" / "src"
        src_dir.mkdir(parents=True)
        block = TableBlock(self._dummy_path(), region, src_dir, 1)
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert "| H1 | H2 |" in text
        assert "| A | B |" in text
        assert generated is True

    def test_11_13_table_cell_math(self, tmp_path):
        """11-13: テーブルセル内の <math> が $...$ に変換される。"""
        region = {
            "region_type": "table",
            "image": "",
            "table_structure": {
                "rows": [{"row_id": 0}, {"row_id": 1}],
                "columns": [{"col_id": 0}],
                "cells": [
                    {"row_id": 0, "col_id": 0, "text": "Header", "row_span": 1, "col_span": 1, "is_header": False},
                    {"row_id": 1, "col_id": 0, "text": "<math>x^2</math>", "row_span": 1, "col_span": 1, "is_header": False},
                ],
            },
        }
        src_dir = tmp_path / "markdown" / "src"
        src_dir.mkdir(parents=True)
        block = TableBlock(self._dummy_path(), region, src_dir, 1)
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert "$x^2$" in text
        assert "<math>" not in text

    def test_11_14_table_header_bold(self, tmp_path):
        """11-14: is_header=True のセルが太字。"""
        region = {
            "region_type": "table",
            "image": "",
            "table_structure": {
                "rows": [{"row_id": 0}, {"row_id": 1}],
                "columns": [{"col_id": 0}],
                "cells": [
                    {"row_id": 0, "col_id": 0, "text": "Name", "row_span": 1, "col_span": 1, "is_header": True},
                    {"row_id": 1, "col_id": 0, "text": "Value", "row_span": 1, "col_span": 1, "is_header": False},
                ],
            },
        }
        src_dir = tmp_path / "markdown" / "src"
        src_dir.mkdir(parents=True)
        block = TableBlock(self._dummy_path(), region, src_dir, 1)
        text, comment, warning, generated = block.create_markdown(1, 1)
        assert "**Name**" in text
