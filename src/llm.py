import ollama
from typing import Any, Generator


class LLM:
    def __init__(self, model: str = "qwen2.5-coder:14b"):
        self.model = model
        self.client = ollama.Client()

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        stream: bool = False,
    ) -> dict[str, Any] | Generator:
        """
        Call the model.
        - stream=False → returns the final message dict (old behaviour)
        - stream=True  → returns a generator that yields chunks
        """
        kwargs = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
        }
        if tools:
            kwargs["tools"] = tools

        return self.client.chat(**kwargs)
