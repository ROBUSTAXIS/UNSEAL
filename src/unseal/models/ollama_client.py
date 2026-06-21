import sys
import requests
from pathlib import Path
from typing import Any
from .enums import StepName


class OllamaClient:
    _project_path: Path
    """プロジェクトディレクトリのパス"""

    _setting: dict[str, Any]

    _system_prompt: dict[StepName, str]
    _prompt: dict[StepName, str]

    _current_model: str = ""
    """実行中もモデルはstaticな変数として取り扱う"""

    def __init__(self, project_dir: Path, setting: dict[str, Any]):
        self._project_path = project_dir
        self._setting = setting

        self._system_prompt = {}
        self._prompt = {}

    def _get_setting(self, key_path: str) -> Any:
        """ドット区切りのキーパスからsettingの値を取得する"""

        keys = key_path.split(".")
        current_value = self._setting

        for k in keys:
            if isinstance(current_value, dict):
                current_value = current_value.get(k)
            else:
                return None

        return current_value

    def _get_target_setting(self, step_name: StepName, key_path: str) -> Any:
        """ドット区切りのキーパスからsettingの値を取得する"""

        keys = key_path.split(".")
        current_value = self._setting.get("steps", {}).get(step_name, {})

        for k in keys:
            if isinstance(current_value, dict):
                current_value = current_value.get(k)
            else:
                return None

        return current_value

    def _get_system_prompt_path(self, step_name: StepName) -> Path:
        relative_path: str = self._get_target_setting(step_name, "system")
        return self._project_path / relative_path

    def _get_prompt_path(self, step_name: StepName) -> Path:
        relative_path: str = self._get_target_setting(step_name, "prompt")
        return self._project_path / relative_path

    def _get_system_prompt(self, step_name: StepName) -> str:
        system_prompt_path: Path = self._get_system_prompt_path(step_name)
        if system_prompt_path.exists():
            prompt: str = self._format_setting(
                system_prompt_path.read_text(encoding="utf-8")
            )
            return prompt
        return ""

    def _get_prompt(self, step_name: StepName) -> str:
        prompt_path: Path = self._get_prompt_path(step_name)
        if prompt_path.exists():
            prompt = self._format_setting(prompt_path.read_text(encoding="utf-8"))
            return prompt
        return ""

    def _load_prompts(self, step_name: StepName) -> None:
        if step_name not in self._system_prompt:
            self._system_prompt[step_name] = self._get_system_prompt(step_name)

        if step_name not in self._prompt:
            self._prompt[step_name] = self._get_prompt(step_name)

    def _format_setting(self, text: str) -> str:

        target_language: str = self._get_setting("target_language")
        source_language: str = self._get_setting("source_language")
        text = text.replace("{document_type}", self._get_setting("document_type") or "")
        text = text.replace("{domain}", self._get_setting("domain") or "")
        text = text.replace(
            "{target_language}", self._get_setting(f"language.{target_language}")
        )
        text = text.replace(
            "{source_language}", self._get_setting(f"language.{source_language}")
        )
        return text

    def requests(
        self,
        step_name: StepName,
        content_text: str,
        glossary_list: list[str],
        response_format_json: bool,
        supplements: list[str] | None = None,
    ) -> Any:

        target_model = self._get_target_setting(step_name, "model")
        if not target_model:
            return None

        number_of_context: int = self._get_target_setting(
            step_name, "number_of_context"
        )

        if target_model != OllamaClient._current_model:
            self.stop()

        self._load_prompts(step_name)

        system_template: str = self._system_prompt[step_name]
        template: str = self._prompt[step_name]

        glossary_text: str = ""
        if len(glossary_list) > 0:
            glossary_text = "- 以下の対訳リストを優先的に使用する\n"
            for glossary in glossary_list:
                glossary_text += f"\t- {glossary}\n"

        system_prompt = system_template.replace("{glossary}", glossary_text)
        if supplements is not None:
            for index, item in enumerate(supplements):
                system_prompt = system_prompt.replace(f"{{supplements[{index}]}}", item)
            # sys.stderr.write(f"[system_prompt]\n{system_prompt}\n")
            # sys.stderr.flush()

        prompt = template.replace("{content}", content_text)
        target_temperature = self._get_target_setting(step_name, "temperature")

        request_json = {
            "model": target_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": target_temperature,
                "num_ctx": number_of_context,
                # "num_predict": 4096,
            },
            "stream": False,
        }

        if response_format_json:
            request_json["format"] = "json"

        OllamaClient._current_model = target_model
        response = requests.post(
            "http://localhost:11434/api/chat",
            json=request_json,
        )

        return response.json()["message"]["content"]

    def stop(self) -> None:
        if OllamaClient._current_model:
            requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": OllamaClient._current_model,
                    "keep_alive": 0,
                },
            )
            OllamaClient._current_model = ""
