"""模型中心接口测试：增删改查、脱敏与默认模型切换。"""

import pytest
from sqlalchemy import delete

from app.core.database import SessionLocal
from app.modules.model.models import AiModel


@pytest.fixture(autouse=True)
def clean_models():
    """每个用例前后清空模型表，避免用例之间互相干扰。"""
    _clear_models()
    yield
    _clear_models()


def _clear_models():
    with SessionLocal() as db:
        db.execute(delete(AiModel))
        db.commit()


def _payload(**overrides):
    data = {
        "name": "GPT-4",
        "provider": "openai",
        "model_code": "gpt-4",
        "base_url": "https://api.openai.com/v1",
        "api_key": "sk-abcdefghijklmnop",
    }
    data.update(overrides)
    return data


def test_models_require_login(client):
    """未登录不可访问模型中心。"""
    assert client.get("/api/v1/models").status_code == 401


def test_create_first_model_is_default_and_masked(client, auth_headers):
    """首条模型自动成为默认，且 Key 只返回脱敏结果。"""
    response = client.post("/api/v1/models", json=_payload(), headers=auth_headers)
    assert response.status_code == 200
    model = response.json()["data"]
    assert model["is_default"] is True
    assert model["key_masked"] == "sk-***mnop"
    assert "api_key" not in model
    assert "sk-abcdefghijklmnop" not in response.text

    listed = client.get("/api/v1/models", headers=auth_headers).json()["data"]
    assert listed[0]["name"] == "GPT-4"


def test_second_model_not_default_and_switch(client, auth_headers):
    """第二条模型不自动默认；设为默认后其他自动取消。"""
    first = client.post("/api/v1/models", json=_payload(), headers=auth_headers).json()["data"]
    second = client.post(
        "/api/v1/models",
        json=_payload(name="通义千问", provider="dashscope", model_code="qwen-plus"),
        headers=auth_headers,
    ).json()["data"]
    assert second["is_default"] is False

    switched = client.post(
        f"/api/v1/models/{second['id']}/default", headers=auth_headers
    ).json()["data"]
    assert switched["is_default"] is True

    listed = client.get("/api/v1/models", headers=auth_headers).json()["data"]
    default_ids = [item["id"] for item in listed if item["is_default"]]
    assert default_ids == [second["id"]]
    assert first["id"] in [item["id"] for item in listed if not item["is_default"]]


def test_update_keeps_key_when_empty(client, auth_headers):
    """编辑时 Key 留空不修改；传入新 Key 才更新。"""
    model = client.post("/api/v1/models", json=_payload(), headers=auth_headers).json()["data"]

    updated = client.put(
        f"/api/v1/models/{model['id']}",
        json=_payload(name="GPT-4 Turbo", api_key=""),
        headers=auth_headers,
    ).json()["data"]
    assert updated["name"] == "GPT-4 Turbo"
    assert updated["key_masked"] == "sk-***mnop"

    rekeyed = client.put(
        f"/api/v1/models/{model['id']}",
        json=_payload(api_key="sk-newkey-12345678"),
        headers=auth_headers,
    ).json()["data"]
    assert rekeyed["key_masked"] == "sk-***5678"


def test_delete_model(client, auth_headers):
    """删除后列表不再包含该模型。"""
    model = client.post("/api/v1/models", json=_payload(), headers=auth_headers).json()["data"]
    response = client.delete(f"/api/v1/models/{model['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert client.get("/api/v1/models", headers=auth_headers).json()["data"] == []


def test_invalid_payload(client, auth_headers):
    """接口类型与 URL 做后端校验。"""
    bad_provider = client.post(
        "/api/v1/models", json=_payload(provider="unknown"), headers=auth_headers
    )
    assert bad_provider.status_code == 422

    bad_url = client.post(
        "/api/v1/models", json=_payload(base_url="api.openai.com"), headers=auth_headers
    )
    assert bad_url.status_code == 422
    assert "URL" in bad_url.json()["message"]


def test_model_not_found(client, auth_headers):
    """不存在的模型返回 404。"""
    assert client.delete("/api/v1/models/999999", headers=auth_headers).status_code == 404
    assert client.post("/api/v1/models/999999/default", headers=auth_headers).status_code == 404
