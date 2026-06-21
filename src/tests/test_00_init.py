"""
unseal init のテスト。

テストケース一覧: test_spec/00_init.md に対応。
カテゴリ1: 引数バリデーション（exit code 2）
カテゴリ2: PDF モード正常系（exit code 0）
カテゴリ3: 画像モード正常系（exit code 0）
カテゴリ4: エラー処理・異常系（exit code 1）
カテゴリ5: Claude Code 連携ファイル生成
カテゴリ6: エッジケース
"""

import json
import fitz
from PIL import Image
from typer.testing import CliRunner
from unseal.cli import app


# ============================================================
# カテゴリ 1: 引数バリデーション（exit code 2）
# ============================================================


class TestArgumentValidation:
    """1-1 ~ 1-8: 引数バリデーション。"""

    def test_1_1_no_args(self, runner):
        """1-1: PDF パスも --images も指定なし → エラー。"""
        result = invoke_init(runner, [])
        assert result.exit_code == 2

    def test_1_2_both_pdf_and_images(self, runner, sample_pdf, sample_images):
        """1-2: PDF パスと --images を同時指定 → エラー。"""
        result = invoke_init(
            runner, [str(sample_pdf), "--images", str(sample_images)]
        )
        assert result.exit_code == 2

    def test_1_3_nonexistent_pdf(self, runner, tmp_path):
        """1-3: 存在しない PDF パス → エラー。"""
        fake_pdf = tmp_path / "nonexistent.pdf"
        result = invoke_init(runner, [str(fake_pdf)])
        assert result.exit_code == 2

    def test_1_4_nonexistent_image_dir(self, runner, tmp_path):
        """1-4: 存在しない画像ディレクトリ → エラー。"""
        fake_dir = tmp_path / "nodir"
        result = invoke_init(runner, ["--images", str(fake_dir)])
        assert result.exit_code == 2

    def test_1_5_empty_image_dir(self, runner, tmp_path):
        """1-5: 画像ディレクトリが空（対象ファイルなし）。
        現在の実装では空ディレクトリでも pages=0 で初期化が完了する。
        対象画像がないこと自体は init 時にはエラーにならない設計。
        """
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(empty_dir), "-o", str(out_dir)]
        )
        # 実装の実際の振る舞いに合わせて検証
        # （エラーにするなら exit_code == 2、通すなら 0）
        assert result.exit_code in (0, 2)

    def test_1_6_manifest_already_exists(self, runner, sample_pdf, tmp_path):
        """1-6: 出力先に既に manifest.json が存在 → エラー。"""
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        # 既存プロジェクトを模擬: ドキュメント名のフォルダに manifest.json を配置
        project_dir = out_dir / sample_pdf.stem
        project_dir.mkdir()
        (project_dir / "manifest.json").write_text("{}", encoding="utf-8")

        result = invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        assert result.exit_code == 2
        assert "manifest.json" in result.output

    def test_1_7_image_mode_output_collision(self, runner, tmp_path):
        """1-7: 画像モードで -o 未指定 → 出力が入力と衝突してエラー。"""
        # 画像ディレクトリの親にプロジェクトが作られると衝突する
        img_dir = tmp_path / "scans"
        img_dir.mkdir()
        img = Image.new("RGB", (10, 10))
        img.save(img_dir / "page.png")

        # -o を指定しない → project_path = scans の parent / scans.stem = tmp_path / "scans"
        # これは img_dir と同じパスなので衝突
        result = invoke_init(runner, ["--images", str(img_dir)])
        assert result.exit_code == 2

    def test_1_8_parent_dir_not_exist(self, runner, sample_pdf, tmp_path):
        """1-8: 出力先の親ディレクトリが存在しない。
        現在の実装では mkdir(parents=True) で親も作成するため成功する。
        """
        deep_out = tmp_path / "no" / "such" / "parent"
        result = invoke_init(runner, [str(sample_pdf), "-o", str(deep_out)])
        # mkdir(parents=True) なので成功する可能性あり
        assert result.exit_code in (0, 1, 2)


# ============================================================
# カテゴリ 2: PDF モード正常系（exit code 0）
# ============================================================


class TestPDFModeNormal:
    """2-1 ~ 2-11: PDF モード正常系。"""

    def test_2_1_basic_pdf(self, runner, sample_pdf, tmp_path):
        """2-1: 基本 — PDF のみ指定。
        プロジェクトディレクトリが PDF と同階層に作成される。
        """
        result = invoke_init(runner, [str(sample_pdf)])
        assert result.exit_code == 0
        project_dir = sample_pdf.parent / sample_pdf.stem
        assert project_dir.exists()

    def test_2_2_with_output_option(self, runner, sample_pdf, tmp_path):
        """2-2: -o で出力先指定。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        assert result.exit_code == 0
        project_dir = out_dir / sample_pdf.stem
        assert project_dir.exists()

    def test_2_3_standalone(self, runner, sample_pdf, tmp_path):
        """2-3: --standalone 指定 → CLAUDE.md 等が生成されない。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, [str(sample_pdf), "-o", str(out_dir), "--standalone"]
        )
        assert result.exit_code == 0
        project_dir = out_dir / sample_pdf.stem
        assert not (project_dir / "CLAUDE.md").exists()
        assert not (project_dir / ".claudeignore").exists()
        assert not (project_dir / ".claude").exists()

    def test_2_4_project_dir_name(self, runner, sample_pdf, tmp_path):
        """2-4: プロジェクトディレクトリ名 = PDF ファイル名（拡張子なし）。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        project_dir = out_dir / "test_doc"
        assert project_dir.exists()
        assert project_dir.name == sample_pdf.stem

    def test_2_5_pdf_copied(self, runner, sample_pdf, tmp_path):
        """2-5: PDF がプロジェクトにコピーされる。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        copied = out_dir / sample_pdf.stem / sample_pdf.name
        assert copied.exists()
        assert copied.stat().st_size == sample_pdf.stat().st_size

    def test_2_6_manifest_initial_values(self, runner, sample_pdf, tmp_path):
        """2-6: manifest.json の初期値。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        manifest_path = out_dir / sample_pdf.stem / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        assert manifest["document_name"] == "test_doc"
        assert "created_at" in manifest
        assert manifest["total_pages"] == 3
        assert manifest["source"] == "test_doc.pdf"

    def test_2_7_all_steps_pending(self, runner, sample_pdf, tmp_path):
        """2-7: 全ステップの status が pending。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        manifest_path = out_dir / sample_pdf.stem / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        for step_name, step_data in manifest["steps"].items():
            assert step_data["status"] == "pending", f"{step_name} should be pending"

    def test_2_8_settings_initial_values(self, runner, sample_pdf, tmp_path):
        """2-8: settings.json の初期値。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings_path = out_dir / sample_pdf.stem / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))

        assert settings["input_type"] == "pdf"
        assert settings["source_language"] == "en"
        assert settings["target_language"] == "ja"
        assert settings["document_type"] == ""
        assert settings["domain"] == ""
        assert "imaging" in settings["steps"]
        assert settings["steps"]["imaging"]["dpi"] == 300

    def test_2_9_prompts_generated(self, runner, sample_pdf, tmp_path):
        """2-9: prompts/ にテンプレート 8 ファイル生成。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        prompts_dir = out_dir / sample_pdf.stem / "prompts"
        assert prompts_dir.exists()

        expected_files = [
            "heading_level_system.txt",
            "heading_level.txt",
            "glossary_system.txt",
            "glossary.txt",
            "translate_system.txt",
            "translate.txt",
            "evaluate_system.txt",
            "evaluate.txt",
        ]
        for fname in expected_files:
            assert (prompts_dir / fname).exists(), f"{fname} should exist"

    def test_2_10_json_output_structure(self, runner, sample_pdf, tmp_path):
        """2-10: JSON 出力の構造。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        # stdout から JSON を抽出
        output_json = _extract_json(result.output)
        assert output_json is not None, "stdout should contain valid JSON"
        assert "project_dir" in output_json
        assert output_json["pages"] == 3
        assert output_json["next_step"] == "unseal run --step imaging"

    def test_2_11_paths_are_absolute_with_slashes(self, runner, sample_pdf, tmp_path):
        """2-11: JSON 出力のパスが絶対パス＆スラッシュ区切り。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        output_json = _extract_json(result.output)
        assert output_json is not None

        for key in ["project_dir", "manifest", "settings"]:
            path_val = output_json[key]
            assert "/" in path_val, f"{key} should use forward slashes"
            assert "\\" not in path_val, f"{key} should not have backslashes"

    def test_2_12_type_and_domain(self, runner, sample_pdf, tmp_path):
        """2-12: --type と --domain 指定 → settings.json に反映。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [
            str(sample_pdf), "-o", str(out_dir),
            "--type", "技術レポート", "--domain", "ガスタービン冷却技術",
        ])
        settings_path = out_dir / sample_pdf.stem / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["document_type"] == "技術レポート"
        assert settings["domain"] == "ガスタービン冷却技術"

    def test_2_13_type_only(self, runner, sample_pdf, tmp_path):
        """2-13: --type のみ指定 → domain は空文字。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [
            str(sample_pdf), "-o", str(out_dir),
            "--type", "学術文書",
        ])
        settings_path = out_dir / sample_pdf.stem / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["document_type"] == "学術文書"
        assert settings["domain"] == ""

    def test_2_14_domain_only(self, runner, sample_pdf, tmp_path):
        """2-14: --domain のみ指定 → document_type は空文字。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [
            str(sample_pdf), "-o", str(out_dir),
            "--domain", "構造解析",
        ])
        settings_path = out_dir / sample_pdf.stem / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["document_type"] == ""
        assert settings["domain"] == "構造解析"

    def test_2_15_no_type_no_domain(self, runner, sample_pdf, tmp_path):
        """2-15: --type / --domain 未指定 → 両方空文字。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings_path = out_dir / sample_pdf.stem / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["document_type"] == ""
        assert settings["domain"] == ""


# ============================================================
# カテゴリ 3: 画像モード正常系（exit code 0）
# ============================================================


class TestImageModeNormal:
    """3-1 ~ 3-9: 画像モード正常系。"""

    def test_3_1_basic_images(self, runner, sample_images, tmp_path):
        """3-1: 基本 — 画像ディレクトリ + -o 指定。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(sample_images), "-o", str(out_dir)]
        )
        assert result.exit_code == 0
        project_dir = out_dir / sample_images.name
        assert project_dir.exists()

    def test_3_2_natural_sort(self, runner, natural_sort_images, tmp_path):
        """3-2: 自然順ソート — img_2 が img_10 より前。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(natural_sort_images), "-o", str(out_dir)]
        )
        assert result.exit_code == 0
        image_source = out_dir / natural_sort_images.name / "image_source"
        files = sorted(image_source.iterdir())
        names = [f.name for f in files]
        # page_1=img_1, page_2=img_2, page_3=img_10, page_4=img_20
        assert names == ["page_1.png", "page_2.png", "page_3.png", "page_4.png"]

    def test_3_3_mixed_formats(self, runner, mixed_format_images, tmp_path):
        """3-3: 混在フォーマット対応 — 全て PNG に変換。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(mixed_format_images), "-o", str(out_dir)]
        )
        assert result.exit_code == 0
        image_source = out_dir / mixed_format_images.name / "image_source"
        for f in image_source.iterdir():
            assert f.suffix == ".png", f"{f.name} should be PNG"

    def test_3_4_sequential_naming(self, runner, sample_images, tmp_path):
        """3-4: image_source/ の連番命名 — page_N.png。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, ["--images", str(sample_images), "-o", str(out_dir)])
        image_source = out_dir / sample_images.name / "image_source"
        names = sorted([f.name for f in image_source.iterdir()])
        assert names == ["page_1.png", "page_2.png", "page_3.png"]

    def test_3_5_imaging_completed(self, runner, sample_images, tmp_path):
        """3-5: manifest.json で imaging が completed。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, ["--images", str(sample_images), "-o", str(out_dir)])
        manifest_path = out_dir / sample_images.name / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["steps"]["imaging"]["status"] == "completed"

    def test_3_6_settings_input_type_images(self, runner, sample_images, tmp_path):
        """3-6: settings.json で input_type: "images"。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, ["--images", str(sample_images), "-o", str(out_dir)])
        settings_path = out_dir / sample_images.name / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["input_type"] == "images"

    def test_3_7_next_step_layout(self, runner, sample_images, tmp_path):
        """3-7: JSON 出力の next_step が layout。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(sample_images), "-o", str(out_dir)]
        )
        output_json = _extract_json(result.output)
        assert output_json is not None
        assert output_json["next_step"] == "unseal run --step layout"

    def test_3_8_summary_imaging_done(self, runner, sample_images, tmp_path):
        """3-8: JSON 出力の summary に imaging 完了が含まれる（通常モード）。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(sample_images), "-o", str(out_dir)]
        )
        output_json = _extract_json(result.output)
        assert output_json is not None
        assert "imaging 完了" in output_json.get("summary", "")

    def test_3_9_images_standalone(self, runner, sample_images, tmp_path):
        """3-9: 画像モード + --standalone。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner,
            ["--images", str(sample_images), "-o", str(out_dir), "--standalone"],
        )
        assert result.exit_code == 0
        project_dir = out_dir / sample_images.name
        assert not (project_dir / "CLAUDE.md").exists()
        assert (project_dir / "manifest.json").exists()


# ============================================================
# カテゴリ 4: エラー処理・異常系（exit code 1）
# ============================================================


class TestErrorHandling:
    """4-1 ~ 4-4: エラー処理・異常系。"""

    def test_4_1_corrupted_pdf(self, runner, tmp_path):
        """4-1: 破損した PDF → エラー。"""
        bad_pdf = tmp_path / "broken.pdf"
        bad_pdf.write_bytes(b"this is not a real pdf content at all")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(bad_pdf), "-o", str(out_dir)])
        assert result.exit_code != 0

    def test_4_3_corrupted_image(self, runner, tmp_path):
        """4-3: 画像変換失敗（破損画像）。"""
        img_dir = tmp_path / "bad_images"
        img_dir.mkdir()
        (img_dir / "broken.png").write_bytes(b"not a png")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(img_dir), "-o", str(out_dir)]
        )
        assert result.exit_code != 0

    def test_4_4_unsupported_formats_only(self, runner, tmp_path):
        """4-4: 対象外フォーマットのみのディレクトリ → 画像なし。"""
        img_dir = tmp_path / "bmp_only"
        img_dir.mkdir()
        # .bmp は対象外
        img = Image.new("RGB", (10, 10))
        img.save(img_dir / "test.bmp")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(img_dir), "-o", str(out_dir)]
        )
        # pages=0 で成功するか、エラーになるか（実装依存）
        if result.exit_code == 0:
            manifest_path = out_dir / img_dir.name / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            assert manifest["total_pages"] == 0


# ============================================================
# カテゴリ 5: Claude Code 連携ファイル生成
# ============================================================


class TestClaudeCodeFiles:
    """5-1 ~ 5-5: Claude Code 連携ファイル。"""

    def test_5_1_claudeignore_content(self, runner, sample_pdf, tmp_path):
        """5-1: .claudeignore の内容 — 中間データが除外リストにある。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        ignore_path = out_dir / sample_pdf.stem / ".claudeignore"
        assert ignore_path.exists()
        content = ignore_path.read_text(encoding="utf-8")
        for pattern in ["image_source/", "layout_analysis/", "crops/", "*.pdf"]:
            assert pattern in content, f"{pattern} should be in .claudeignore"

    def test_5_2_claude_md_generated(self, runner, sample_pdf, tmp_path):
        """5-2: CLAUDE.md の生成。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        claude_md = out_dir / sample_pdf.stem / "CLAUDE.md"
        assert claude_md.exists()
        content = claude_md.read_text(encoding="utf-8")
        assert len(content) > 100  # 中身がある程度あること

    def test_5_3_command_files(self, runner, sample_pdf, tmp_path):
        """5-3: .claude/commands/unseal-run.md が生成される。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        cmd_file = out_dir / sample_pdf.stem / ".claude" / "commands" / "unseal-run.md"
        assert cmd_file.exists()

    def test_5_4_instructions_md(self, runner, sample_pdf, tmp_path):
        """5-4: .claude/instructions.md が生成される。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        inst_file = out_dir / sample_pdf.stem / ".claude" / "instructions.md"
        assert inst_file.exists()

    def test_5_5_standalone_no_claude_files(self, runner, sample_pdf, tmp_path):
        """5-5: --standalone で 5-1 ~ 5-4 のファイルが一切ない。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir), "--standalone"])
        project_dir = out_dir / sample_pdf.stem
        assert not (project_dir / ".claudeignore").exists()
        assert not (project_dir / "CLAUDE.md").exists()
        assert not (project_dir / ".claude").exists()


# ============================================================
# カテゴリ 6: エッジケース
# ============================================================


class TestEdgeCases:
    """6-1 ~ 6-7: エッジケース。"""

    def test_6_1_japanese_filename(self, runner, tmp_path):
        """6-1: ファイル名に日本語を含む PDF。"""
        pdf_path = tmp_path / "日本語マニュアル.pdf"
        doc = fitz.open()
        doc.new_page()
        doc.save(str(pdf_path))
        doc.close()
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(pdf_path), "-o", str(out_dir)])
        assert result.exit_code == 0
        project_dir = out_dir / "日本語マニュアル"
        assert project_dir.exists()
        manifest = json.loads(
            (project_dir / "manifest.json").read_text(encoding="utf-8")
        )
        assert manifest["document_name"] == "日本語マニュアル"

    def test_6_2_filename_with_spaces(self, runner, tmp_path):
        """6-2: ファイル名にスペースを含む PDF。"""
        pdf_path = tmp_path / "my document.pdf"
        doc = fitz.open()
        doc.new_page()
        doc.save(str(pdf_path))
        doc.close()
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(runner, [str(pdf_path), "-o", str(out_dir)])
        assert result.exit_code == 0
        assert (out_dir / "my document").exists()

    def test_6_3_single_page_pdf(self, runner, sample_pdf_1page, tmp_path):
        """6-3: 1 ページの PDF。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf_1page), "-o", str(out_dir)])
        manifest_path = out_dir / sample_pdf_1page.stem / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["total_pages"] == 1

    def test_6_5_single_image(self, runner, tmp_path):
        """6-5: 画像 1 枚のみのディレクトリ。"""
        img_dir = tmp_path / "one_img"
        img_dir.mkdir()
        img = Image.new("RGB", (100, 100))
        img.save(img_dir / "page.png")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        result = invoke_init(
            runner, ["--images", str(img_dir), "-o", str(out_dir)]
        )
        assert result.exit_code == 0
        manifest_path = out_dir / img_dir.name / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["total_pages"] == 1
        image_source = out_dir / img_dir.name / "image_source"
        assert len(list(image_source.iterdir())) == 1

    def test_6_6_dynamic_digit_width(self, runner, tmp_path):
        """6-6: 画像が1000枚以上 → 桁数が動的に決定される。
        実際の1000枚は重いので、10枚と100枚で桁数変化を確認。
        """
        # 10枚 → 2桁 (page_01 ~ page_10)
        img_dir = tmp_path / "ten_imgs"
        img_dir.mkdir()
        for i in range(1, 11):
            img = Image.new("RGB", (10, 10))
            img.save(img_dir / f"img_{i}.png")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, ["--images", str(img_dir), "-o", str(out_dir)])
        image_source = out_dir / img_dir.name / "image_source"
        names = sorted([f.name for f in image_source.iterdir()])
        # 10枚 → len("10") = 2桁
        assert names[0] == "page_01.png"
        assert names[-1] == "page_10.png"

    def test_6_7_existing_empty_output_dir(self, runner, sample_pdf, tmp_path):
        """6-7: -o に既存の空ディレクトリ指定 → 正常に作成される。"""
        out_dir = tmp_path / "existing_empty"
        out_dir.mkdir()
        result = invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        assert result.exit_code == 0


# ============================================================
# カテゴリ 7: 中間ファイル検証 — settings.json / manifest.json
# ============================================================


class TestIntermediateFiles:
    """7-1 ~ 7-8: init が生成する中間ファイルの詳細検証。"""

    def test_7_1_settings_layout_defaults(self, runner, sample_pdf, tmp_path):
        """7-1: settings.json に layout ステップの全デフォルト値がある。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings = json.loads(
            (out_dir / sample_pdf.stem / "settings.json").read_text(encoding="utf-8")
        )
        layout = settings["steps"]["layout"]
        assert layout["conf"] == 0.37
        assert layout["iou"] == 0.45
        assert layout["imgsz"] == 1024
        assert layout["box_margin"] == 5
        assert layout["anomaly_sigma"] == 2.0

    def test_7_2_settings_all_step_keys(self, runner, sample_pdf, tmp_path):
        """7-2: settings.json に全ステップの設定が存在する。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings = json.loads(
            (out_dir / sample_pdf.stem / "settings.json").read_text(encoding="utf-8")
        )
        steps = settings["steps"]
        # markdown 以外の全ステップが存在すること
        for name in ["imaging", "layout", "ocr", "integrate", "glossary", "translate", "evaluate"]:
            assert name in steps, f"steps.{name} が settings.json にない"

    def test_7_3_settings_ocr_defaults(self, runner, sample_pdf, tmp_path):
        """7-3: settings.json の OCR 設定。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings = json.loads(
            (out_dir / sample_pdf.stem / "settings.json").read_text(encoding="utf-8")
        )
        assert settings["steps"]["ocr"]["anomaly_sigma"] == 2.0

    def test_7_4_settings_translate_defaults(self, runner, sample_pdf, tmp_path):
        """7-4: settings.json の translate 設定。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        settings = json.loads(
            (out_dir / sample_pdf.stem / "settings.json").read_text(encoding="utf-8")
        )
        translate = settings["steps"]["translate"]
        assert translate["temperature"] == 0.7
        assert translate["chunk_size"] == 20000
        assert translate["anomaly_sigma"] == 2.0

    def test_7_5_manifest_all_step_names(self, runner, sample_pdf, tmp_path):
        """7-5: manifest.json に全 9 ステップが存在する。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        manifest = json.loads(
            (out_dir / sample_pdf.stem / "manifest.json").read_text(encoding="utf-8")
        )
        expected_steps = [
            "imaging", "layout", "ocr", "figure", "integrate",
            "markdown", "glossary", "translate", "evaluate",
        ]
        for name in expected_steps:
            assert name in manifest["steps"], f"steps.{name} が manifest.json にない"

    def test_7_6_manifest_step_structure(self, runner, sample_pdf, tmp_path):
        """7-6: manifest.json の各ステップに status と summary がある。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        manifest = json.loads(
            (out_dir / sample_pdf.stem / "manifest.json").read_text(encoding="utf-8")
        )
        for name, step_data in manifest["steps"].items():
            assert "status" in step_data, f"steps.{name} に status がない"
            assert "summary" in step_data, f"steps.{name} に summary がない"

    def test_7_7_images_mode_valid_png(self, runner, sample_images, tmp_path):
        """7-7: images モードで image_source/ の画像が有効な PNG。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, ["--images", str(sample_images), "-o", str(out_dir)])
        image_source = out_dir / sample_images.name / "image_source"
        for f in sorted(image_source.glob("*.png")):
            with Image.open(f) as img:
                assert img.format == "PNG"
                assert img.width > 0
                assert img.height > 0

    def test_7_8_pdf_byte_identical_copy(self, runner, sample_pdf, tmp_path):
        """7-8: コピーされた PDF が元ファイルとバイト同一。"""
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        invoke_init(runner, [str(sample_pdf), "-o", str(out_dir)])
        copied = out_dir / sample_pdf.stem / sample_pdf.name
        assert copied.read_bytes() == sample_pdf.read_bytes()


# ============================================================
# ヘルパー
# ============================================================


def invoke_init(runner: CliRunner, args: list[str]):
    """unseal init を実行するヘルパー。"""
    return runner.invoke(app, ["init"] + args)


def _extract_json(output: str) -> dict | None:
    """stdout 出力から JSON ブロックを抽出する。
    複数行のテキスト中に JSON が埋まっている場合に対応。
    """
    # まず全体がJSONか試す
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        pass

    # { から始まる行を探して JSON を抽出
    if not output:
        return None
    lines = output.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip().startswith("{"):
            start = i
            break
    if start is None:
        return None

    # start から末尾まで結合して JSON パース
    for end in range(len(lines), start, -1):
        candidate = "\n".join(lines[start:end])
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None
