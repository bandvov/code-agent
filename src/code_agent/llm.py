import ollama
from typing import Any, Generator


class LLM:
    def __init__(self, model: str = "qwen2.5-coder:14b"):
        self.model = model
        self.client = ollama.Client()
        self.last_usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }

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

        if not stream:
            response = self.client.chat(**kwargs)
            self._update_usage(response)
            return response["message"]

        # Streaming case
        return self._stream_and_track(kwargs)

    def _update_usage(self, response: dict) -> None:
        prompt = response.get("prompt_eval_count") or 0
        completion = response.get("eval_count") or 0
        self.last_usage = {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": prompt + completion,
        }

    def _stream_and_track(self, kwargs) -> Generator:
        """Wrap the stream and capture final usage stats."""
        stream = self.client.chat(**kwargs)
        final_chunk = None

        for chunk in stream:
            final_chunk = chunk
            yield chunk

        # Last chunk usually contains the counts
        if final_chunk:
            self._update_usage(final_chunk)
