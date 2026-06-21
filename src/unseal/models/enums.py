"""
unsealプロジェクトのデータモデル定義。\n
このファイルでは、ツールの動作モードやステータスを管理する列挙型（Enum）を定義します。
"""

from enum import Enum
from enum import StrEnum


class InputType(StrEnum):
    """
    initで生成されたプロジェクトのモード/input_typeを識別する列挙型
    """

    PDF = "pdf"
    """PDFファイルから直接テキストや画像を解析するモード"""

    IMAGES = "images"
    """連番画像（スキャン済みデータ）を一つのドキュメントとして扱うモード"""


class StepName(StrEnum):
    """
    unsealプロジェクトの各処理工程（ステップ）の名称を定義する列挙型
    """

    IMAGING = "imaging"
    LAYOUT = "layout"
    OCR = "ocr"
    FIGURE = "figure"
    INTEGRATE = "integrate"
    MARKDOWN = "markdown"
    GLOSSARY = "glossary"
    TRANSLATE = "translate"
    EVALUATE = "evaluate"

    @classmethod
    def get_ordered_list(cls) -> list["StepName"]:
        """定義順のリストを返す"""
        return list(cls)


class StepStatus(StrEnum):
    """
    各ステップの状態を識別する列挙型\n
    manifest.json 用
    """

    PENDING = "pending"
    """対象の処理は保留中"""

    COMPLETED = "completed"
    """対象の処理は完了済み"""

    ERROR = "error"
    """対象の処理はエラー"""


class UnsealRunStatus(StrEnum):
    """
    unseal run の実行結果をを識別する列挙型\n
    CLI 出力用
    """

    SUCCESS = "success"
    """run コマンドの実行が正常に終了した"""

    CANCELED = "canceled"
    """run コマンドの実行が中断した"""

    ERROR = "error"
    """run コマンドの実行が不正に終了した"""
