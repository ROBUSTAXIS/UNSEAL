"""
unseal run --step imaging のテスト。

テストケース一覧: test_spec/01_imaging.md に対応。
カテゴリ1: 入力バリデーション — CLI レベル
カテゴリ2: 基本動作 — Step 直接
カテゴリ3: パラメータ — Step 直接
カテゴリ4: manifest 更新 — CLI レベル
カテゴリ5: JSON 出力 — CLI レベル
カテゴリ6: 再実行・クリーンアップ — CLI + Step 直接
カテゴリ7: エッジケース — Step 直接
"""

import json
import math
import time
import fitz
from PIL import Image
from pathlib import Path
from typing import Any
from typer.testing import CliRunner
from unseal.cli import app
from unseal.models.enums import StepName, StepStatus
from unseal.models.steps.imaging_step import ImagingStep
from unseal.models.ollama_client import OllamaClient
from .conftest import setup_imaging_project, setup_imaging_project_prebuilt, _default_settings, _default_manifest


# ============================================================
# ヘルパー
# ============================================================


def invoke_run(runner: CliRunner, project_dir: Path, step: str = "imaging"):
    """unseal run --step <step> を実行するヘルパー。"""
    return runner.invoke(app, ["run", str(project_dir), "--step", step])


def _extract_json(output: str) -> dict | None:
    """stdout 出力から JSON ブロックを抽出する。"""
    if not output:
        return None
    lines = output.strip().splitlines()
    # 末尾から JSON を探す（config_changes JSON が先に出ることがある）
    for end in range(len(lines), 0, -1):
        for start in range(end - 1, -1, -1):
            if lines[start].strip().startswith("{"):
                candidate = "\n".join(lines[start:end])
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    continue
    return None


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


def _run_imaging_step(
    project_dir: Path,
    manifest: dict[str, Any],
    settings: dict[str, Any],
    dummy_ollama: OllamaClient,
) -> ImagingStep:
    """ImagingStep を直接実行して返す。"""
    step = ImagingStep(project_dir, settings)
    step.run(manifest, dummy_ollama)
    return step


# ============================================================
# カテゴリ 1: 入力バリデーション（CLI レベル）
# ============================================================


class TestInputValidation:
    """1-1 ~ 1-7: CLI レベルの入力バリデーション。"""

    def test_1_1_no_manifest(self, runner, tmp_path):
        """1-1: manifest.json が存在しない → exit code 2。"""
        project_dir = tmp_path / "empty_project"
        project_dir.mkdir()
        (project_dir / "settings.json").write_text("{}", encoding="utf-8")
        result = invoke_run(runner, project_dir)
        assert result.exit_code == 2

    def test_1_2_no_settings(self, runner, tmp_path):
        """1-2: settings.json が存在しない → exit code 2。"""
        project_dir = tmp_path / "no_settings"
        project_dir.mkdir()
        manifest = _default_manifest("test.pdf", 3)
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code == 2

    def test_1_3_pdf_not_found(self, runner, tmp_path):
        """1-3: manifest.source の PDF が存在しない → exit code != 0。"""
        project_dir, manifest, settings = setup_imaging_project(tmp_path)
        # PDF を削除
        (project_dir / "test_doc.pdf").unlink()
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0

    def test_1_4_corrupted_pdf(self, runner, tmp_path):
        """1-4: PDF ファイルが破損 → exit code 1。"""
        project_dir, manifest, settings = setup_imaging_project(tmp_path)
        # PDF を壊す
        (project_dir / "test_doc.pdf").write_bytes(b"not a real pdf")
        result = invoke_run(runner, project_dir)
        assert result.exit_code != 0

    def test_1_5_images_mode_skip(self, runner, tmp_path):
        """1-5: 画像モードで init 済み → imaging は completed なのでスキップ。"""
        project_dir, manifest, settings = setup_imaging_project(tmp_path)
        # imaging を completed に変更（画像モード相当）
        manifest["steps"][StepName.IMAGING]["status"] = StepStatus.COMPLETED
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        result = invoke_run(runner, project_dir)
        # imaging が既に完了 → 次のステップ(layout)を実行しようとする
        # layout は実行できないのでエラーになるか、imaging 完了済みを報告
        assert result.exit_code != 0 or "layout" in result.output

    def test_1_6_page_start_exceeds_total(self, runner, tmp_path):
        """1-6: page_start > total_pages → 0ページ処理でエラー。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_start=1000
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code == 1

    def test_1_7_page_start_gt_page_end(self, runner, tmp_path):
        """1-7: page_start > page_end → 0ページ処理でエラー。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_start=5, page_end=2
        )
        result = invoke_run(runner, project_dir)
        assert result.exit_code == 1


# ============================================================
# カテゴリ 2: 基本動作（Step 直接）
# ============================================================


class TestBasicOperation:
    """2-1 ~ 2-7: ImagingStep の基本動作。"""

    def test_2_1_all_pages_generated(self, tmp_path, dummy_ollama):
        """2-1: デフォルト設定で全ページ画像化（layout_test_doc_01: 3ページ）。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        assert len(list(image_source.glob("*.png"))) == 3

    def test_2_2_image_source_created(self, tmp_path, dummy_ollama):
        """2-2: image_source/ ディレクトリが作成される。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        assert (project_dir / "image_source").is_dir()

    def test_2_3_file_naming(self, tmp_path, dummy_ollama):
        """2-3: ファイル命名が page_N.png 形式（桁数は動的）。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = sorted([f.name for f in image_source.glob("*.png")])
        assert names == ["page_1.png", "page_2.png", "page_3.png"]

    def test_2_4_valid_png(self, tmp_path, dummy_ollama):
        """2-4: 生成ファイルが有効な PNG。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        png_path = project_dir / "image_source" / "page_1.png"
        img = Image.open(png_path)
        assert img.format == "PNG"
        assert img.width > 0 and img.height > 0

    def test_2_5_dpi_image_size(self, tmp_path, dummy_ollama):
        """2-5: DPI に応じた画像サイズ。300dpi → ページサイズ × (300/72)。"""
        width, height, dpi = 595, 842, 300
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=1, width=width, height=height, dpi=dpi
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        png_path = project_dir / "image_source" / "page_1.png"
        img = Image.open(png_path)
        expected_w = math.floor(width * dpi / 72)
        expected_h = math.floor(height * dpi / 72)
        # PyMuPDF の丸め誤差を許容（±1px）
        assert abs(img.width - expected_w) <= 1
        assert abs(img.height - expected_h) <= 1

    def test_2_6_three_pages(self, tmp_path, dummy_ollama):
        """2-6: 3 ページ PDF で 3 ファイル生成。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        assert len(list(image_source.glob("*.png"))) == 3

    def test_2_7_single_page(self, tmp_path, dummy_ollama):
        """2-7: 1 ページ PDF で 1 ファイル生成。"""
        project_dir, manifest, settings = setup_imaging_project(tmp_path, pages=1)
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        files = list(image_source.glob("*.png"))
        assert len(files) == 1
        assert files[0].name == "page_1.png"


# ============================================================
# カテゴリ 3: パラメータ（Step 直接）
# ============================================================


class TestParameters:
    """3-1 ~ 3-6: DPI・ページ範囲パラメータ。"""

    def test_3_1_dpi_150(self, tmp_path, dummy_ollama):
        """3-1: dpi=150 で画像化 → 300dpi の約半分サイズ。"""
        width, height = 595, 842
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=1, width=width, height=height, dpi=150
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        img = Image.open(project_dir / "image_source" / "page_1.png")
        expected_w = math.floor(width * 150 / 72)
        assert abs(img.width - expected_w) <= 1

    def test_3_2_dpi_600(self, tmp_path, dummy_ollama):
        """3-2: dpi=600 で画像化 → 300dpi の約 2 倍サイズ。"""
        width, height = 595, 842
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=1, width=width, height=height, dpi=600
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        img = Image.open(project_dir / "image_source" / "page_1.png")
        expected_w = math.floor(width * 600 / 72)
        assert abs(img.width - expected_w) <= 1

    def test_3_3_page_start(self, tmp_path, dummy_ollama):
        """3-3: page_start=2 → page_2 から生成、page_1 は存在しない。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_start=2
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = sorted([f.name for f in image_source.glob("*.png")])
        assert "page_1.png" not in names
        assert "page_2.png" in names
        assert "page_3.png" in names
        assert len(names) == 2

    def test_3_4_page_end(self, tmp_path, dummy_ollama):
        """3-4: page_end=2 → page_1, page_2 のみ。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_end=2
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = sorted([f.name for f in image_source.glob("*.png")])
        assert names == ["page_1.png", "page_2.png"]

    def test_3_5_single_page_range(self, tmp_path, dummy_ollama):
        """3-5: page_start=2, page_end=2 → page_2 のみ。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_start=2, page_end=2
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = [f.name for f in image_source.glob("*.png")]
        assert len(names) == 1
        assert "page_2.png" in names

    def test_3_6_null_defaults(self, tmp_path, dummy_ollama):
        """3-6: page_start=null, page_end=null → 全ページ処理。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, page_start=None, page_end=None
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        assert len(list(image_source.glob("*.png"))) == 3


# ============================================================
# カテゴリ 4: manifest.json 更新（CLI レベル）
# ============================================================


class TestManifestUpdate:
    """4-1 ~ 4-6: CLI 経由で manifest の更新を検証。"""

    def _read_manifest(self, project_dir: Path) -> dict[str, Any]:
        return json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )

    def test_4_1_status_completed(self, runner, tmp_path):
        """4-1: 成功時に status が completed。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["imaging"]["status"] == "completed"

    def test_4_2_completed_at_set(self, runner, tmp_path):
        """4-2: 成功時に completed_at が設定される。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["imaging"]["completed_at"] is not None
        # ISO 8601 形式チェック（T を含む）
        assert "T" in m["steps"]["imaging"]["completed_at"]

    def test_4_3_summary_total_pages(self, runner, tmp_path):
        """4-3: summary.total_pages が正しい。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["imaging"]["summary"]["total_pages"] == 3

    def test_4_4_summary_image_sizes(self, runner, tmp_path):
        """4-4: summary.image_sizes が正しい。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        sizes = m["steps"]["imaging"]["summary"]["image_sizes"]
        assert isinstance(sizes, list)
        assert len(sizes) >= 1
        # "w:NNN , h:NNN" 形式
        assert "w:" in sizes[0] and "h:" in sizes[0]

    def test_4_5_page_range_total_pages(self, runner, tmp_path):
        """4-5: ページ範囲指定時の total_pages。"""
        project_dir, _, _ = setup_imaging_project(
            tmp_path, pages=5, page_start=2, page_end=3
        )
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        assert m["steps"]["imaging"]["summary"]["total_pages"] == 2

    def test_4_6_error_status(self, runner, tmp_path):
        """4-6: エラー時の manifest 状態。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        pdf_name = next((project_dir).glob("*.pdf")).name
        (project_dir / pdf_name).write_bytes(b"broken")
        invoke_run(runner, project_dir)
        m = self._read_manifest(project_dir)
        # エラー時は pending のままか error になる
        assert m["steps"]["imaging"]["status"] in ("pending", "error")


# ============================================================
# カテゴリ 5: JSON 出力（CLI レベル）
# ============================================================


class TestJsonOutput:
    """5-1 ~ 5-9: stdout JSON の検証。"""

    def _get_step_json(self, output: str) -> dict | None:
        """stdout から imaging ステップの JSON を取得。"""
        all_jsons = _extract_all_json(output)
        for j in all_jsons:
            if j.get("step") == "imaging":
                return j
        # step フィールドがない場合は最後の JSON を返す
        return all_jsons[-1] if all_jsons else None

    def test_5_1_step_field(self, runner, tmp_path):
        """5-1: 成功時の step フィールドが "imaging"。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["step"] == "imaging"

    def test_5_2_status_success(self, runner, tmp_path):
        """5-2: 成功時の status が "success"。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["status"] == "success"

    def test_5_3_total_pages(self, runner, tmp_path):
        """5-3: 成功時の total_pages が処理ページ数と一致。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["total_pages"] == 3

    def test_5_4_image_sizes(self, runner, tmp_path):
        """5-4: 成功時の image_sizes がリスト。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert isinstance(j["image_sizes"], list)
        assert len(j["image_sizes"]) >= 1

    def test_5_5_summary_text(self, runner, tmp_path):
        """5-5: 成功時の summary に開始・終了ページ情報を含む。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert "summary" in j
        assert "完了" in j["summary"] or "ページ" in j["summary"]

    def test_5_6_next_step(self, runner, tmp_path):
        """5-6: 成功時の next_step が "layout"。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["next_step"] == "layout"

    def test_5_7_next_action(self, runner, tmp_path):
        """5-7: 成功時の next_action が "unseal run --step layout"。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["next_action"] == "unseal run --step layout"

    def test_5_8_error_status(self, runner, tmp_path):
        """5-8: エラー時の status が "error"。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        pdf_name = next((project_dir).glob("*.pdf")).name
        (project_dir / pdf_name).write_bytes(b"broken")
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert j["status"] == "error"

    def test_5_9_error_message(self, runner, tmp_path):
        """5-9: エラー時の error フィールドにメッセージが含まれる。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        pdf_name = next((project_dir).glob("*.pdf")).name
        (project_dir / pdf_name).write_bytes(b"broken")
        result = invoke_run(runner, project_dir)
        j = self._get_step_json(result.output)
        assert j is not None
        assert "error" in j
        assert len(j["error"]) > 0


# ============================================================
# カテゴリ 6: 再実行・クリーンアップ
# ============================================================


class TestRerunCleanup:
    """6-1 ~ 6-4: 再実行時の挙動。"""

    def test_6_1_cleanup_on_rerun(self, tmp_path, dummy_ollama):
        """6-1: 2 回目の実行で image_source/ がクリアされる（Step 直接）。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        # ダミーファイルを追加
        (project_dir / "image_source" / "stale_file.txt").write_text("old")
        # 2 回目
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        assert not (image_source / "stale_file.txt").exists()
        assert len(list(image_source.glob("*.png"))) == 3

    def test_6_2_completed_at_updated(self, runner, tmp_path):
        """6-2: 再実行で completed_at が更新される（CLI レベル）。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)
        m1 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        ts1 = m1["steps"]["imaging"]["completed_at"]

        # 十分な時間差を確保
        time.sleep(1.1)

        # manifest を pending に戻して再実行
        m1["steps"]["imaging"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m1, ensure_ascii=False), encoding="utf-8"
        )
        invoke_run(runner, project_dir)
        m2 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        ts2 = m2["steps"]["imaging"]["completed_at"]
        assert ts1 != ts2

    def test_6_3_downstream_reset(self, runner, tmp_path):
        """6-3: 再実行で後続ステップが pending にリセット（CLI レベル）。"""
        project_dir, _, _ = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        invoke_run(runner, project_dir)

        # スナップショットのタイムスタンプ衝突を回避
        time.sleep(1.1)

        # layout を手動で completed にする
        m = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        m["steps"]["layout"]["status"] = "completed"
        m["steps"]["imaging"]["status"] = "pending"
        (project_dir / "manifest.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )
        # imaging を再実行
        invoke_run(runner, project_dir)
        m2 = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        # layout 以降が pending にリセットされている
        assert m2["steps"]["layout"]["status"] == "pending"

    def test_6_4_page_range_change(self, tmp_path, dummy_ollama):
        """6-4: ページ範囲を変更して再実行（Step 直接）。"""
        # 1 回目: 全ページ（3ページ）
        project_dir, manifest, settings = setup_imaging_project(tmp_path, pages=3)
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        assert len(list((project_dir / "image_source").glob("*.png"))) == 3

        # 2 回目: page_end=2 に変更
        settings["steps"]["imaging"]["page_end"] = 2
        step2 = ImagingStep(project_dir, settings)
        step2.run(manifest, dummy_ollama)
        assert len(list((project_dir / "image_source").glob("*.png"))) == 2


# ============================================================
# カテゴリ 7: エッジケース（Step 直接）
# ============================================================


class TestEdgeCases:
    """7-1 ~ 7-5: エッジケース。"""

    def test_7_1_mixed_page_sizes(self, tmp_path, dummy_ollama):
        """7-1: ページサイズが混在する PDF → image_sizes に複数サイズ。"""
        project_dir = tmp_path / "project"
        project_dir.mkdir()
        pdf_path = project_dir / "mixed.pdf"
        doc = fitz.open()
        doc.new_page(width=595, height=842)  # A4
        doc.new_page(width=842, height=595)  # A4 横
        doc.new_page(width=300, height=400)  # 小さいページ
        doc.save(str(pdf_path))
        doc.close()

        manifest = _default_manifest("mixed.pdf", 3)
        settings = _default_settings()
        (project_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        (project_dir / "settings.json").write_text(
            json.dumps(settings, ensure_ascii=False), encoding="utf-8"
        )

        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        sizes = step.step_result_manifest["summary"]["image_sizes"]
        # 3 種類のページサイズ → image_sizes に複数エントリ
        assert len(sizes) >= 2

    def test_7_2_landscape_page(self, tmp_path, dummy_ollama):
        """7-2: 横長ページ → 画像の w > h。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=1, width=842, height=595  # landscape
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        img = Image.open(project_dir / "image_source" / "page_1.png")
        assert img.width > img.height

    def test_7_3_japanese_filename(self, tmp_path, dummy_ollama):
        """7-3: 日本語ファイル名の PDF。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pdf_name="技術文書.pdf", pages=1
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        assert len(list((project_dir / "image_source").glob("*.png"))) == 1

    def test_7_4_filename_with_spaces(self, tmp_path, dummy_ollama):
        """7-4: ファイル名にスペースを含む PDF。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pdf_name="my document.pdf", pages=1
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        assert len(list((project_dir / "image_source").glob("*.png"))) == 1

    def test_7_5_many_pages_digit_width(self, tmp_path, dummy_ollama):
        """7-5: 100ページ以上 → 桁数が動的に決定。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=105
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = sorted([f.name for f in image_source.glob("*.png")])
        assert len(names) == 105
        # 3桁ゼロ埋め
        assert names[0] == "page_001.png"
        assert names[-1] == "page_105.png"


# ============================================================
# カテゴリ 8: 中間ファイル検証（Step 直接）
# ============================================================


class TestIntermediateFiles:
    """8-1 ~ 8-6: image_source/ の中間ファイルと manifest の整合性検証。"""

    def test_8_1_file_count_matches_manifest(self, tmp_path, dummy_ollama):
        """8-1: image_source/ のファイル数が manifest の total_pages と一致。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        file_count = len(list((project_dir / "image_source").glob("*.png")))
        assert file_count == step.step_result_manifest["summary"]["total_pages"]

    def test_8_2_all_pages_valid_png(self, tmp_path, dummy_ollama):
        """8-2: 全ページの画像が有効な PNG。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        for f in (project_dir / "image_source").glob("*.png"):
            with Image.open(f) as img:
                assert img.format == "PNG"
                assert img.width > 0
                assert img.height > 0

    def test_8_3_all_pages_dpi_consistent(self, tmp_path, dummy_ollama):
        """8-3: 全ページの画像サイズが DPI 計算と一致（同一ページサイズ PDF）。"""
        width, height, dpi = 595, 842, 300
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=3, width=width, height=height, dpi=dpi
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        expected_w = math.floor(width * dpi / 72)
        expected_h = math.floor(height * dpi / 72)
        for f in (project_dir / "image_source").glob("*.png"):
            with Image.open(f) as img:
                assert abs(img.width - expected_w) <= 1
                assert abs(img.height - expected_h) <= 1

    def test_8_4_image_sizes_matches_files(self, tmp_path, dummy_ollama):
        """8-4: manifest の image_sizes が実ファイルのサイズと一致。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        manifest_sizes = set(step.step_result_manifest["summary"]["image_sizes"])
        # 実ファイルからサイズ文字列を収集
        file_sizes = set()
        for f in (project_dir / "image_source").glob("*.png"):
            with Image.open(f) as img:
                file_sizes.add(f"w:{img.width} , h:{img.height}")
        assert manifest_sizes == file_sizes

    def test_8_5_no_extra_files(self, tmp_path, dummy_ollama):
        """8-5: image_source/ に PNG 以外のファイルがない。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(
            tmp_path, pdf_name="layout_test_doc_01.pdf"
        )
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        all_files = list((project_dir / "image_source").iterdir())
        non_png = [f for f in all_files if f.suffix != ".png"]
        assert non_png == []

    def test_8_6_page_range_file_count(self, tmp_path, dummy_ollama):
        """8-6: ページ範囲指定時の実ファイル数が manifest と一致。"""
        project_dir, manifest, settings = setup_imaging_project(
            tmp_path, pages=5, page_start=2, page_end=4
        )
        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        file_count = len(list((project_dir / "image_source").glob("*.png")))
        assert file_count == 3  # page 2, 3, 4
        assert file_count == step.step_result_manifest["summary"]["total_pages"]


# ============================================================
# カテゴリ 9: 実文書テスト（ADA290344）
# ============================================================


class TestRealDocument:
    """9-1 ~ 9-5: ADA290344（21ページ実文書）での imaging テスト。"""

    def test_9_1_ada_all_pages_generated(self, tmp_path, dummy_ollama):
        """9-1: ADA290344 全21ページの画像が生成される。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(tmp_path)
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        assert len(list(image_source.glob("*.png"))) == 21

    def test_9_2_ada_file_naming(self, tmp_path, dummy_ollama):
        """9-2: 21ページ → 2桁ゼロ埋め（page_01.png 〜 page_21.png）。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(tmp_path)
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        image_source = project_dir / "image_source"
        names = sorted([f.name for f in image_source.glob("*.png")])
        assert names[0] == "page_01.png"
        assert names[-1] == "page_21.png"

    def test_9_3_ada_all_valid_png(self, tmp_path, dummy_ollama):
        """9-3: 全ページが有効な PNG。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(tmp_path)
        _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        for f in (project_dir / "image_source").glob("*.png"):
            with Image.open(f) as img:
                assert img.format == "PNG"
                assert img.width > 0 and img.height > 0

    def test_9_4_ada_manifest_total_pages(self, tmp_path, dummy_ollama):
        """9-4: manifest の total_pages が 21。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(tmp_path)
        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        assert step.step_result_manifest["summary"]["total_pages"] == 21

    def test_9_5_ada_image_sizes(self, tmp_path, dummy_ollama):
        """9-5: image_sizes に少なくとも1種類のサイズが記録される。"""
        project_dir, manifest, settings = setup_imaging_project_prebuilt(tmp_path)
        step = _run_imaging_step(project_dir, manifest, settings, dummy_ollama)
        sizes = step.step_result_manifest["summary"]["image_sizes"]
        assert len(sizes) >= 1
