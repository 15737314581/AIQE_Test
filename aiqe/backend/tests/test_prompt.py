"""提示词中心接口测试：增删改查与校验。"""

import pytest
from sqlalchemy import delete

from app.core.database import SessionLocal
from app.modules.prompt.models import AiPrompt


@pytest.fixture(autouse=True)
def clean_prompts():
    """每个用例前后清空提示词表，避免用例之间互相干扰。"""
    _clear_prompts()
    yield
    _clear_prompts()


def _clear_prompts():
    with SessionLocal() as db:
        db.execute(delete(AiPrompt))
        db.commit()


def _payload(**overrides):
    data = {
        "name": "接口执行",
        "content": "你是一名接口测试执行专家，请根据用例内容执行接口调用并给出结论。",
    }
    data.update(overrides)
    return data


def test_prompts_require_login(client):
    """未登录不可访问提示词中心。"""
    assert client.get("/api/v1/prompts").status_code == 401


def test_create_and_list_prompt(client, auth_headers):
    """新增提示词后列表可见，字段完整。"""
    response = client.post("/api/v1/prompts", json=_payload(), headers=auth_headers)
    assert response.status_code == 200
    prompt = response.json()["data"]
    assert prompt["name"] == "接口执行"
    assert prompt["content"].startswith("你是一名接口测试执行专家")
    assert prompt["updated_at"]

    listed = client.get("/api/v1/prompts", headers=auth_headers).json()["data"]
    assert [item["id"] for item in listed] == [prompt["id"]]


def test_update_prompt(client, auth_headers):
    """编辑提示词的名称与内容。"""
    prompt = client.post("/api/v1/prompts", json=_payload(), headers=auth_headers).json()["data"]

    updated = client.put(
        f"/api/v1/prompts/{prompt['id']}",
        json=_payload(name="接口执行-v2", content="更新后的提示词内容"),
        headers=auth_headers,
    ).json()["data"]
    assert updated["name"] == "接口执行-v2"
    assert updated["content"] == "更新后的提示词内容"


def test_delete_prompt(client, auth_headers):
    """删除后列表不再包含该提示词。"""
    prompt = client.post("/api/v1/prompts", json=_payload(), headers=auth_headers).json()["data"]
    response = client.delete(f"/api/v1/prompts/{prompt['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert client.get("/api/v1/prompts", headers=auth_headers).json()["data"] == []


def test_invalid_payload(client, auth_headers):
    """名称与内容均为必填，空内容需被拦截。"""
    empty_name = client.post(
        "/api/v1/prompts", json=_payload(name="  "), headers=auth_headers
    )
    assert empty_name.status_code == 422

    empty_content = client.post(
        "/api/v1/prompts", json=_payload(content="  "), headers=auth_headers
    )
    assert empty_content.status_code == 422
    assert "内容" in empty_content.json()["message"]


def test_prompt_not_found(client, auth_headers):
    """不存在的提示词返回 404。"""
    assert client.delete("/api/v1/prompts/999999", headers=auth_headers).status_code == 404
    assert (
        client.put("/api/v1/prompts/999999", json=_payload(), headers=auth_headers).status_code
        == 404
    )
