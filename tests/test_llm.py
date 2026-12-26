import ollama
import pytest

from code_agent.llm import LLM, LLMError


def test_non_streaming_connection_error_is_normalized():
    llm = LLM(model="test-model")

    def fail(**kwargs):
        raise ollama.RequestError("connection refused")

    llm.client.chat = fail

    with pytest.raises(LLMError, match="Ollama connection error"):
        llm.chat([{"role": "user", "content": "hello"}])


def test_non_streaming_response_error_includes_status():
    llm = LLM(model="missing-model")

    def fail(**kwargs):
        raise ollama.ResponseError("model not found", status_code=404)

    llm.client.chat = fail

    with pytest.raises(LLMError, match="HTTP 404"):
        llm.chat([{"role": "user", "content": "hello"}])


def test_non_streaming_response_requires_message():
    llm = LLM(model="test-model")
    llm.client.chat = lambda **kwargs: {}

    with pytest.raises(LLMError, match="did not contain a message"):
        llm.chat([{"role": "user", "content": "hello"}])


def test_streaming_connection_error_is_normalized():
    llm = LLM(model="test-model")

    def fail(**kwargs):
        raise ollama.RequestError("server unavailable")
        yield

    llm.client.chat = fail
    stream = llm.chat([{"role": "user", "content": "hello"}], stream=True)

    with pytest.raises(LLMError, match="Ollama connection error"):
        list(stream)


def test_streaming_rejects_invalid_chunks():
    llm = LLM(model="test-model")
    llm.client.chat = lambda **kwargs: iter([{"message": "invalid"}])
    stream = llm.chat([{"role": "user", "content": "hello"}], stream=True)

    with pytest.raises(LLMError, match="invalid message"):
        list(stream)
