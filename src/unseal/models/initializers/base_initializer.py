import typer
import shutil
from abc import ABC, abstractmethod
from typing import Optional
from pathlib import Path
from ..enums import InputType, StepName, StepStatus
from typing import Any
from datetime import datetime
from ..json_io import save_project_json
from ..unseal_echo import echo_json


class AbstractInitializer(ABC):
    """初期化基底クラス"""

    _target: Path
    """入力ファイル（PDF）またはディレクトリ（画像群）のパス"""

    project_path: Path
    """生成するプロジェクトディレクトリのパス（output/{ドキュメント名}/）"""

    _standalone: bool = False
    """True: Claude Code 連携なし（.claudeignore 等を生成しない）"""

    _input_type: InputType
    """入力形式（PDF or IMAGES）"""

    _current_file_path: Path
    """このスクリプト自身の絶対パス（__file__）"""

    _unseal_path: Path
    """src/unseal/ の絶対パス（テンプレート参照の起点）"""

    def __init__(
        self,
        target: Path,
        output: Optional[Path],
        standalone: bool,
        input_type: InputType,
    ):

        self._target = target.resolve()
        # base_dir の決定
        base_dir: Path = output if output else self._target.parent

        # フォルダ名の決
        self.project_path = base_dir.resolve() / self._target.stem

        self._standalone = standalone
        self._input_type = input_type

        # src\unseal\models\initializers\base_initializer.py
        self._current_file_path: Path = Path(__file__).resolve()

        # src\unseal\
        self._unseal_path = self._current_file_path.parent.parent.parent

    def create_project_directory(self) -> None:
        """
        プロジェクトディレクトリを作成（`{ドキュメント名}/`）\n
        ディレクトリがない場合は生成する。
        """

        # ディレクトリ作成の実行
        try:
            self.project_path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            typer.secho(f"❌ Failed to create directory: {e}", fg="red", err=True)
            raise typer.Exit(1)

    def get_manifest_file_path(self) -> Path:
        return self.project_path / "manifest.json"

    @abstractmethod
    def _validate_project_path(self) -> bool:
        """プロジェクトフォルダパスの正当性を検証する"""
        pass

    @abstractmethod
    def copy_target_files(self) -> int:
        """入力 ファイル をプロジェクトにコピー"""
        pass

    def create_manifest_file(self, pages: int) -> None:
        """`manifest.json` を生成"""

        completed_time: str = datetime.now().isoformat()

        manifest: dict[str, Any] = {
            "document_name": self._target.stem,
            "created_at": completed_time,
            "total_pages": pages,
            "source": self._target.name,
            "steps": {
                StepName.IMAGING: self._get_imaging_status(pages, completed_time),
                StepName.LAYOUT: {"status": StepStatus.PENDING, "summary": None},
                StepName.OCR: {"status": StepStatus.PENDING, "summary": None},
                StepName.FIGURE: {"status": StepStatus.PENDING, "summary": None},
                StepName.INTEGRATE: {"status": StepStatus.PENDING, "summary": None},
                StepName.MARKDOWN: {"status": StepStatus.PENDING, "summary": None},
                StepName.GLOSSARY: {"status": StepStatus.PENDING, "summary": None},
                StepName.TRANSLATE: {"status": StepStatus.PENDING, "summary": None},
                StepName.EVALUATE: {"status": StepStatus.PENDING, "summary": None},
            },
        }

        save_project_json(self.project_path, "manifest", manifest)

    @abstractmethod
    def _get_imaging_status(self, src_pages: int, completed_at: str) -> dict[str, Any]:
        """`imaging` ステップの状態を取得"""
        pass

    def create_setting_file(
        self,
        document_type: str,
        domain: str,
    ) -> None:
        """`setting.json` を生成"""

        default_llm: str = "gemma3:12b"
        default_llm_translate = "translategemma:12b"  # "translategemma:27b"

        settings: dict[str, Any] = {
            "input_type": self._input_type,
            "source_language": "en",
            "target_language": "ja",
            "language": {"en": "英語", "ja": "日本語"},
            "domain": domain,
            "document_type": document_type,
            "steps": {
                StepName.IMAGING: {"dpi": 300, "page_start": None, "page_end": None},
                StepName.LAYOUT: {
                    "conf": 0.25,
                    "iou": 0.45,
                    "imgsz": 1024,
                    "page_margin": {"left": 50, "right": 150, "top": 50, "bottom": 150},
                    "box_margin": 16,
                    "cell_padding": 16,
                    "anomaly_sigma": 2.0,
                },
                StepName.OCR: {"anomaly_sigma": 2.0},
                StepName.INTEGRATE: {
                    "model": default_llm,
                    "temperature": 0.2,
                    "number_of_context": 8192,
                    "system": "prompts/heading_level_system.txt",
                    "prompt": "prompts/heading_level.txt",
                },
                # StepName.MARKDOWN: {},
                StepName.GLOSSARY: {
                    "model": default_llm,
                    "temperature": 0.4,
                    "number_of_context": 8192,
                    "chunk_size": 600,
                    "system": "prompts/glossary_system.txt",
                    "prompt": "prompts/glossary.txt",
                },
                StepName.TRANSLATE: {
                    "model": default_llm_translate,
                    "temperature": 0.2,
                    "number_of_context": 4096,
                    "chunk_size": 600,
                    "anomaly_sigma": 2.0,
                    "system": "prompts/translate_system.txt",
                    "prompt": "prompts/translate.txt",
                },
                StepName.EVALUATE: {
                    "model": default_llm,
                    "temperature": 0.4,
                    "number_of_context": 4096,
                    "severity_threshold": 2,
                    "severity_map": {
                        "structural_error": 4,
                        "omission": 3,
                        "addition": 2,
                        "mistranslation": 2,
                    },
                    "system": "prompts/evaluate_system.txt",
                    "prompt": "prompts/evaluate.txt",
                },
            },
        }

        save_project_json(self.project_path, "settings", settings)

    def copy_prompts_templates(self) -> None:

        # テンプレートフォルダの場所を特定する
        template_src: Path = self._unseal_path / "templates" / "prompts"

        # コピー先を指定（プロジェクトフォルダの ./prompts）
        dest_path: Path = self.project_path / "prompts"

        # 4. フォルダごとコピー
        if template_src.exists():
            shutil.copytree(template_src, dest_path, dirs_exist_ok=True)
        else:
            typer.secho(
                f"❌ Error: Template not found at {template_src}", fg="red", err=True
            )
            raise typer.Exit(1)

    def _copy_template(self, template_name: str, dest_path: Path) -> None:
        """src\\unseal\\templates内のファイルをdest_pathに保存する"""

        # テンプレートフォルダの場所を特定する
        template_src = self._unseal_path / "templates" / template_name

        # ファイルコピーの実行
        if template_src.exists():
            shutil.copy(template_src, dest_path)
        else:
            typer.secho(f"❌ Template not found at {template_src}", fg="red", err=True)
            raise typer.Exit(1)

    def copy_claudeignore(self) -> None:
        self._copy_template("claudeignore.txt", self.project_path / ".claudeignore")

    def create_CLAUDE_md(self, src_pages: int) -> None:

        # テンプレートフォルダの場所を特定する
        # src\unseal\models\initializers\base_initializer.py
        # src\unseal\templates\CLAUDE.md.txt
        # .parent を繋げて階層を遡る
        template_src: Path = self._unseal_path / "templates" / "CLAUDE.md.txt"

        # 書き出し先（CLAUDE.md）のパス
        dest_path: Path = self.project_path / "CLAUDE.md"

        if template_src.exists():
            # テンプレートを読み込む
            template_text: str = template_src.read_text(encoding="utf-8")

            # 文字列を置換する
            # テンプレート内の {target} などを、インスタンス変数や引数で埋める
            content: str = template_text.format(
                target=self._target.name,
                pages=src_pages,
                input_type=self._input_type.value,
            )

            # ファイルを書き出す（既にある場合は上書き）
            dest_path.write_text(content, encoding="utf-8")
        else:
            typer.secho(
                f"❌ Warning: Template not found at {template_src}", fg="red", err=True
            )
            raise typer.Exit(1)

    def copy_command_files(self) -> None:
        """unseal-run.mdとunseal-status.mdを .claude\\commandsにコピー"""

        commands_dir = self.project_path / ".claude" / "commands"
        commands_dir.mkdir(parents=True, exist_ok=True)
        self._copy_template("unseal-run.md", commands_dir / "unseal-run.md")
        self._copy_template("unseal-status.md", commands_dir / "unseal-status.md")

    def copy_instructions_md(self) -> None:
        """instructions.mdを .claudeにコピー"""

        dest_dir = self.project_path / ".claude"
        dest_dir.mkdir(parents=True, exist_ok=True)
        self._copy_template("instructions.md", dest_dir / "instructions.md")

    @abstractmethod
    def _get_report_target_key(self) -> str:
        """_input_typeに応じて input_pdf 又は input_images を取得する"""
        pass

    @abstractmethod
    def _get_report_next_step(self) -> str:
        """_input_typeに応じて imaging 又は layout を取得する"""
        pass

    def echo_report(self, src_pages: int) -> None:
        # 共通のベースデータを作成
        report = {
            "project_dir": str(self.project_path).replace("\\", "/"),
            "pages": src_pages,
            "manifest": str(self.project_path / "manifest.json").replace("\\", "/"),
            "settings": str(self.project_path / "settings.json").replace("\\", "/"),
        }

        #  input_pdf": "C:/xxx/yyy.pdf
        #  input_images": "C:/xxx/scans/
        input_key: str = self._get_report_target_key()
        report[input_key] = str(self._target).replace("\\", "/")

        # summary: 画像モードなら "imaging 完了" を付与
        imaging_suffix = (
            "、imaging 完了" if self._input_type == InputType.IMAGES else ""
        )
        report["summary"] = (
            f"プロジェクトを作成しました（{src_pages}ページ{imaging_suffix}）。"
        )

        # スタンドアロン・モードに応じた制御
        if not self._standalone:
            # 通常モード（Claude Code 連携あり）
            report["claude_md"] = str(self.project_path / "CLAUDE.md").replace(
                "\\", "/"
            )
            report["next_action"] = (
                f"cd {report['project_dir']} で移動し、claude で Claude Code を起動してください。"
            )
        else:
            report["next_action"] = f"cd {report['project_dir']} で移動してください。"

        next_step: str = self._get_report_next_step()
        report["next_step"] = f"unseal run --step {next_step}"

        # JSONとして標準出力（stdout）に流す
        echo_json(report)
