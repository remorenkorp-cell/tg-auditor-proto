import json
import os
from typing import Any, Dict, Optional, Tuple

from openai import OpenAI

from apps.relay.config import settings


class OpenAIClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        resolved_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.client = OpenAI(api_key=resolved_key, base_url=base_url or settings.openai_base_url)
        self.model = model or settings.openai_model

    def analyze(
        self,
        payload: Dict[str, Any],
        system_prompt: str,
    ) -> Tuple[Dict[str, Any], str, Optional[int], Optional[int]]:
        # Важно: для режима `json_object` во входном тексте должно встречаться слово "json"
        input_text = "json\n" + json.dumps(payload, ensure_ascii=False)

        response = self.client.responses.create(
            model=self.model,
            instructions=system_prompt,
            input=input_text,
            text={"format": {"type": "json_object"}},
        )

        output_text = response.output_text
        if not output_text:
            raise ValueError("Empty response from model")

        result = json.loads(output_text)
        if not isinstance(result, dict):
            raise ValueError("Model returned non-object JSON")

        usage = getattr(response, "usage", None)
        input_tokens = getattr(usage, "input_tokens", None) if usage else None
        output_tokens = getattr(usage, "output_tokens", None) if usage else None
        model_name = getattr(response, "model", None) or self.model

        return result, model_name, input_tokens, output_tokens
