from typing import Any, Literal
from pydantic import BaseModel, Field, ValidationError, model_validator
import json
import sys

VALID_TYPES = {"mistranslation", "omission", "addition", "structural_error"}

# Gemma が旧 type やプロンプト外の type を返した場合のマッピング
TYPE_ALIASES: dict[str, str] = {
    "translationese": "mistranslation",
    "term_mismatch": "mistranslation",
}


class ReviewItem(BaseModel):
    block_id: int = Field(gt=0, description="ブロックID（整数）")

    type: Literal[
        "mistranslation", "omission", "addition", "structural_error"
    ] = Field(description="検出された問題の種別")

    text: str = Field(min_length=1, description="該当箇所と問題の説明")

    improvement: str = Field(default="", description="改善後の翻訳案（なければ空文字）")

    llm_questions: str = Field(
        default="", description="自分では判断がつかず確認したい事項（なければ空文字）"
    )

    @model_validator(mode="before")
    @classmethod
    def fix_typo(cls, data: Any) -> Any:
        """LLM が type/text を誤った構造で返した場合の救済。"""
        if isinstance(data, dict):
            # パターン: {"block_id": 13, "term_mismatch": "説明文", ...}
            # → {"block_id": 13, "type": "term_mismatch", "text": "説明文", ...}
            if "type" not in data:
                for key in list(data.keys()):
                    if key in VALID_TYPES:
                        data["text"] = data.pop(key)
                        data["type"] = key
                        break
            # Gemma が未定義の type（例: "mistranslation"）を返した場合、有効な type に変換
            if "type" in data and data["type"] in TYPE_ALIASES:
                data["type"] = TYPE_ALIASES[data["type"]]
            # text が欠落している場合、improvement を text に昇格
            if "text" not in data and "improvement" in data and data["improvement"]:
                data["text"] = data["improvement"]
        return data


class ReviewList(BaseModel):
    results: list[ReviewItem] = Field(description="検出した問題リスト")

    @classmethod
    def to_list(cls, json_str: str) -> list[dict[str, Any]]:
        """LLMのレスポンス（生JSON）をパース・検証し、クリーンな校閲結果のリストを返す。

        契約: LLM は必ず {"results": [ReviewItem, ...]} を返す。
        指摘がない場合は {"results": []} を返すのが正しい出力。
        契約に従っていない出力（{} や results:null など）は ValueError を送出し、
        呼び出し側で warning 記録＋スキップする（glossary_step と同じ規約）。
        """

        array: list[dict[str, Any]] = []

        try:
            parsed = json.loads(json_str)

            # 万が一、LLMが results で包むのを忘れて生の配列 [...] で返してきた場合の救済策
            if isinstance(parsed, list):
                parsed = {"results": parsed}
            # 空dict {} → 問題なし（Gemma が指摘なしのとき {} を返すパターンの救済）
            elif isinstance(parsed, dict) and len(parsed) == 0:
                parsed = {"results": []}
            # 単一オブジェクトで返ってきた場合の救済策
            elif isinstance(parsed, dict) and "results" not in parsed:
                parsed = {"results": [parsed]}

            # Gemma が問題なしブロックにも {type: null, text: ""} を返すことがある → 除外
            if "results" in parsed and isinstance(parsed["results"], list):
                parsed["results"] = [
                    r for r in parsed["results"]
                    if not (isinstance(r, dict) and not r.get("type") and not r.get("text"))
                ]

            # Pydantic スキーマで厳格にバリデーション
            validated = cls.model_validate(parsed)

            # results キーの内側のリストだけを取り出し、辞書のリストにして返す
            for item in validated.results:
                array.append(item.model_dump())

            return array

        except (ValidationError, ValueError) as e:
            sys.stderr.write(f"[LLM raw response]\n{json_str}\n")
            sys.stderr.flush()
            raise ValueError(f"校閲結果のパースに失敗しました: {e}") from e
