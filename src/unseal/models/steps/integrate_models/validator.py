import json
import sys
from typing import Any

from pydantic import BaseModel, Field, ValidationError, model_validator

# 出力例
# ``` json
# {
#     "results": [
#         {"id": 1, "heading_level": 1},
#         {"id": 2, "heading_level": 2},
#         {"id": 3, "heading_level": 2},
#         {"id": 4, "heading_level": 1}
#     ]
# }
# ```


class HeadlineItem(BaseModel):
    id: int = Field(ge=0, description="見出しの識別子")  # 0より大きい整数

    heading_level: int = Field(
        ge=0, description="見出しの深さ"
    )  # 0以上の整数（0は見出しではない）

    @model_validator(mode="before")
    @classmethod
    def fix_typo(cls, data: Any) -> Any:
        """LLM が heading_level を誤ったキー名で返した場合の救済。"""
        if isinstance(data, dict) and "heading_level" not in data:
            for key in list(data.keys()):
                if key != "id":
                    data["heading_level"] = data.pop(key)
                    break
        return data


class HeadlineList(BaseModel):
    results: list[HeadlineItem] = Field(description="抽出された見出しのリスト")

    @classmethod
    def to_dictionary(cls, json_str: str) -> dict[int, int]:
        """LLMのレスポンス（生JSON）をパースし、重複のない headline_level 辞書を返す"""
        dictionary: dict[int, int] = {}

        try:
            parsed = json.loads(json_str)

            # 万が一、LLMが results で包むのを忘れて生の配列 [...] で返してきた場合の救済策
            if isinstance(parsed, list):
                parsed = {"results": parsed}
            # 単一オブジェクトで返ってきた場合の救済策
            elif isinstance(parsed, dict) and "results" not in parsed:
                parsed = {"results": [parsed]}

            validated = cls.model_validate(parsed)

            for item in validated.results:
                if item.id not in dictionary:
                    dictionary[item.id] = item.heading_level

        except (ValidationError, ValueError, json.JSONDecodeError) as e:
            sys.stderr.write(f"[LLM raw response]\n{json_str}\n")
            sys.stderr.flush()
            raise ValueError(f"LLM レスポンスが不正です: {e}") from e

        return dictionary
