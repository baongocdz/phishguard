"""Cổng gác đứng giữa internet và LM Studio."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from scripts import share_ai

PATH = "/v1/chat/completions"
MSG = {"messages": [{"role": "user", "content": "hỏi"}]}


@pytest.fixture
def sent(monkeypatch):
    calls = []

    async def fake(body):
        calls.append(body)
        return 200, {"choices": [{"message": {"content": "đáp"}}]}
    monkeypatch.setattr(settings, "llm_api_key", "k" * 32)
    monkeypatch.setattr(share_ai, "_forward", fake)
    return calls


client = TestClient(share_ai.gate)
AUTH = {"Authorization": "Bearer " + "k" * 32}


def test_rejects_without_right_key(sent, monkeypatch):
    for headers in ({}, {"Authorization": "Bearer sai"}, {"Authorization": "k" * 32}):
        assert client.post(PATH, json=MSG, headers=headers).status_code == 401
    monkeypatch.setattr(settings, "llm_api_key", "")  # quên đặt key thì khóa luôn, không mở toang
    assert client.post(PATH, json=MSG, headers={"Authorization": "Bearer "}).status_code == 401
    assert sent == []


def test_only_chat_is_exposed(sent):
    for path in ("/v1/models", "/api/v1/models/load", "/v1/embeddings", "/docs", "/openapi.json"):
        assert client.get(path, headers=AUTH).status_code == 404
        assert client.post(path, json={}, headers=AUTH).status_code == 404


def test_caller_cannot_change_model_or_limits(sent):
    r = client.post(PATH, headers=AUTH, json={**MSG, "model": "khac", "stream": True, "tools": [], "max_tokens": 99999})
    assert r.status_code == 200 and r.json()["choices"][0]["message"]["content"] == "đáp"
    assert sent[0]["model"] == settings.llm_model and sent[0]["max_tokens"] == 400
    assert "stream" not in sent[0] and "tools" not in sent[0]
    big = {"messages": [{"role": "user", "content": "a" * 20001}]}
    assert client.post(PATH, headers=AUTH, json=big).status_code == 413


def test_model_off(sent, monkeypatch):
    async def down(body):
        raise httpx.ConnectError("tắt")
    monkeypatch.setattr(share_ai, "_forward", down)
    assert client.post(PATH, headers=AUTH, json=MSG).status_code == 502


def test_flow_is_shown_without_private_data(sent, capsys):
    secret = {"messages": [{"role": "user", "content": "chuyện riêng tư"}]}
    assert client.post(PATH, headers=AUTH, json=secret).status_code == 200
    client.post(PATH, headers={"Authorization": "Bearer key-sai"}, json=secret)
    out = capsys.readouterr().out
    assert "Cổng gác ──> LM Studio" in out and "15 ký tự" in out and "TỪ CHỐI 401" in out
    assert "riêng tư" not in out and "k" * 32 not in out and "key-sai" not in out
