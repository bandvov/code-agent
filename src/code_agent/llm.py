import ollama
from typing import Any, Generator


class LLMError(RuntimeError):
    """A user-facing error from an Ollama request."""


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

        try:
            if not stream:
                response = self.client.chat(**kwargs)
                if not isinstance(response, dict):
                    raise LLMError("Ollama returned an invalid response")
                self._update_usage(response)
                message = response.get("message")
                if not isinstance(message, dict):
                    raise LLMError("Ollama response did not contain a message")
                return message

            # Streaming case
            return self._stream_and_track(kwargs)
        except LLMError:
            raise
        except (ollama.RequestError, ollama.ResponseError) as exc:
            raise LLMError(self._format_error(exc)) from exc
        except Exception as exc:
            raise LLMError(f"Unable to contact Ollama: {exc}") from exc

    def _format_error(self, exc: Exception) -> str:
        message = str(exc).strip()
        if isinstance(exc, ollama.ResponseError):
            status = getattr(exc, "status_code", None)
            if status:
                message = f"Ollama returned HTTP {status}: {message}"
            else:
                message = f"Ollama response error: {message}"
        elif isinstance(exc, ollama.RequestError):
            message = f"Ollama connection error: {message}"
        return message or "Unable to contact Ollama"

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
        try:
            stream = self.client.chat(**kwargs)
            final_chunk = None

            for chunk in stream:
                if not isinstance(chunk, dict):
                    raise LLMError("Ollama returned an invalid streaming chunk")
                message = chunk.get("message")
                if message is not None and not isinstance(message, dict):
                    raise LLMError("Ollama streaming chunk contained an invalid message")
                final_chunk = chunk
                yield chunk

            # Last chunk usually contains the counts
            if final_chunk:
                self._update_usage(final_chunk)
        except LLMError:
            raise
        except (ollama.RequestError, ollama.ResponseError) as exc:
            raise LLMError(self._format_error(exc)) from exc
        except Exception as exc:
            raise LLMError(f"Unable to stream Ollama response: {exc}") from exc
