from typing import Optional
from pathlib import Path
from typing import Any
from collections import deque
from ..unseal_echo import echo_error_report, echo_system_error_report
from ..enums import StepName, StepStatus
from .base_step import AbstractStep
from .evaluate_step import EvaluateStep
from .figure_step import FigureStep
from .glossary_step import GlossaryStep
from .imaging_step import ImagingStep
from .integrate_step import IntegrateStep
from .layout_step import LayoutStep
from .markdown_step import MarkdownStep
from .ocr_step import OCRStep
from .translate_step import TranslateStep


class StepFactory:
    @classmethod
    def create_steps(
        cls,
        project_dir: Path,
        input_type_current_directory: bool,
        step: Optional[str],
        to_step: Optional[str],
        setting: dict[str, Any],
        manifest: dict[str, Any],
    ) -> deque[AbstractStep]:

        # 両方ある、または両方ない場合はエラー
        # | code | 意味 |
        # | 0 | 成功（warnings ありの場合を含む） |
        # | 1 | 実行エラー（モデルエラー、ファイル I/O エラー、中断等） |
        # | 2 | 引数エラー（不正なオプション、存在しないパス等） |

        step_list: list[StepName] = StepName.get_ordered_list()
        if step is not None:
            product: AbstractStep | None = cls._get_step_product(
                project_dir,
                input_type_current_directory,
                step,
                setting,
                manifest,
                step_list,
            )
            if product is not None:
                return deque([product])
            return deque([])  # すべてのステップが完了している
        elif to_step is not None:
            products: deque[AbstractStep] = cls._get_to_step_products(
                project_dir,
                input_type_current_directory,
                to_step,
                setting,
                manifest,
                step_list,
            )
            return products
        return deque([])

    @classmethod
    def _get_to_step_products(
        cls,
        project_dir: Path,
        input_type_current_directory: bool,
        to_step: Optional[str],
        setting: dict[str, Any],
        manifest: dict[str, Any],
        step_list: list[StepName],
    ) -> deque[AbstractStep]:

        if to_step in step_list:
            start_step_name = cls._get_auto_step_name(manifest, step_list)

            if start_step_name is not None:
                end_step_name = StepName(to_step)
                start_step_index: int = step_list.index(start_step_name)
                end_step_index: int = step_list.index(end_step_name)

                if start_step_index <= end_step_index:
                    steps_array: deque[AbstractStep] = deque([])
                    for i in range(start_step_index, end_step_index + 1):
                        product: AbstractStep = cls._create_product(
                            step_list[i], project_dir, setting
                        )
                        steps_array.append(product)
                    return steps_array
                else:
                    cmd_prefix: str = cls._create_cmd_prefix(
                        project_dir, input_type_current_directory
                    )
                    echo_error_report(
                        f"`{cmd_prefix} --to {to_step}` argument error",
                        f"{to_step}は完了しています。",
                        f"{cmd_prefix} --step",
                    )
            else:
                return deque([])
        else:
            cmd_prefix: str = cls._create_cmd_prefix(
                project_dir, input_type_current_directory
            )

            echo_error_report(
                f"`{cmd_prefix} --to {to_step}` argument error",
                f"{to_step} は --to で実行可能なステップ名ではありません",
                f"{cmd_prefix} --step",
            )

    @classmethod
    def _create_cmd_prefix(
        cls,
        project_dir: Path,
        input_type_current_directory: bool,
    ) -> str:
        return (
            "unseal run"
            if input_type_current_directory
            else f"unseal run {project_dir}"
        )

    @classmethod
    def _get_step_product(
        cls,
        project_dir: Path,
        input_type_current_directory: bool,
        step: Optional[str],
        setting: dict[str, Any],
        manifest: dict[str, Any],
        step_list: list[StepName],
    ) -> AbstractStep | None:

        target_step_name: StepName | None = None
        uncompleted_step: StepName | None = cls._get_auto_step_name(manifest, step_list)
        if step == "AUTO":
            target_step_name = uncompleted_step
        elif step in step_list:
            # これが通れば、適切な引数が指定されている
            target_step_name = StepName(step)
            if uncompleted_step is not None:  # 完了していないステップが存在する
                uncompleted_step_index = step_list.index(uncompleted_step)
                target_step_index = step_list.index(target_step_name)
                if uncompleted_step_index < target_step_index:
                    uncompleted_step_list: list[StepName] = step_list[
                        uncompleted_step_index:target_step_index
                    ]
                    cmd_prefix: str = cls._create_cmd_prefix(
                        project_dir, input_type_current_directory
                    )
                    echo_error_report(
                        f"`{cmd_prefix} --step {step}` argument error",
                        f"{uncompleted_step_list} が完了していません",
                        f"{cmd_prefix} --step",
                    )
        else:
            cmd_prefix: str = cls._create_cmd_prefix(
                project_dir, input_type_current_directory
            )
            echo_error_report(
                f"`{cmd_prefix} --step {step}` argument error",
                f"{step} は --step で実行可能なステップ名ではありません",
                f"{cmd_prefix} --step",
            )

        if target_step_name is not None:
            product: AbstractStep = cls._create_product(
                target_step_name, project_dir, setting
            )
            if product.executable(manifest):
                return product
            else:
                cmd_prefix: str = cls._create_cmd_prefix(
                    project_dir, input_type_current_directory
                )
                echo_error_report(
                    f"`{cmd_prefix} --step {step}` argument error",
                    f"{step} は --step で実行可能なステップ名ではありません",
                    f"{cmd_prefix} --step",
                )
        return None

    @classmethod
    def _get_auto_step_name(
        cls, manifest: dict[str, Any], step_list: list[StepName]
    ) -> StepName | None:

        step_info: Any = manifest.get("steps", {})
        for step_name in step_list:
            target_info: Any = step_info.get(step_name, {})
            status: str | None = target_info.get("status", None)
            if (status is not None) and (status != StepStatus.COMPLETED):
                return step_name
        return None

    @classmethod
    def _create_product(
        cls, target_step_name: StepName, project_dir: Path, setting: dict[str, Any]
    ) -> AbstractStep:
        match target_step_name:
            case StepName.IMAGING:
                return ImagingStep(project_dir, setting)
            case StepName.LAYOUT:
                return LayoutStep(project_dir, setting)
            case StepName.OCR:
                return OCRStep(project_dir, setting)
            case StepName.FIGURE:
                return FigureStep(project_dir, setting)
            case StepName.INTEGRATE:
                return IntegrateStep(project_dir, setting)
            case StepName.MARKDOWN:
                return MarkdownStep(project_dir, setting)
            case StepName.GLOSSARY:
                return GlossaryStep(project_dir, setting)
            case StepName.TRANSLATE:
                return TranslateStep(project_dir, setting)
            case StepName.EVALUATE:
                return EvaluateStep(project_dir, setting)
            case _:
                pass

        echo_system_error_report(
            "Unable to generate an undefined step.",
            f"指定されたステップ({target_step_name})の実装が見つかりません。プログラムの更新を確認してください。",
        )
