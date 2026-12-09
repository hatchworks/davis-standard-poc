import pytest

from app import llm


def test_vertex_client_is_default():
    c = llm.build_client("vertex")
    assert type(c).__name__ == "AnthropicVertex"


def test_foundry_client_with_api_key(monkeypatch):
    monkeypatch.setenv("FOUNDRY_RESOURCE", "my-resource")
    monkeypatch.setenv("FOUNDRY_API_KEY", "k")
    c = llm.build_client("foundry")
    assert type(c).__name__ == "AnthropicFoundry"
    assert "my-resource" in str(c.base_url)


def test_unknown_provider():
    with pytest.raises(ValueError):
        llm.build_client("nope")
