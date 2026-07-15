from collections.abc import AsyncIterator
from typing import Any

from app.core.contracts import ChatMessage, LLMProvider


class LlamaCppProvider(LLMProvider):
    def __init__(self, model_path: str, context_size: int, gpu_layers: int) -> None:
        self.model_path = model_path
        self.context_size = context_size
        self.gpu_layers = gpu_layers
        self._client: Any | None = None

    def _load_once(self) -> Any:
        if self._client is None:
            from llama_cpp import Llama

            self._client = Llama(
                model_path=self.model_path,
                n_ctx=self.context_size,
                n_gpu_layers=self.gpu_layers,
            )
        return self._client

    async def stream(self, messages: list[ChatMessage], **parameters: Any) -> AsyncIterator[str]:
        client = self._load_once()
        prompt = "\n".join(f"{message.role}: {message.content}" for message in messages)
        response = client(prompt, stream=True, **parameters)
        for chunk in response:
            text = chunk.get("choices", [{}])[0].get("text", "")
            if text:
                yield text
