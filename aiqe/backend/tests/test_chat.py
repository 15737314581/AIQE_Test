"""Agent 对话接口测试：用替身 Agent 验证链路，不消耗真实模型额度。"""

import asyncio
from pathlib import Path

import logging

import pytest
from agentscope.event import (
    EventType,
    TextBlockDeltaEvent,
    ThinkingBlockStartEvent,
    ToolCallStartEvent,
    ToolResultStartEvent,
)
from agentscope.message import Msg, TextBlock
from agentscope.permission import PermissionMode
from agentscope.state import AgentState

from app.core.config import settings
from app.modules.chat import service

# 真实的模型构建函数，供「未配置 Key」用例使用
_real_build_model_client = service.build_model_client


class FakeAgent:
    """替身 Agent：固定返回一句回复，便于验证接口链路。"""

    instances: list["FakeAgent"] = []

    def __init__(
        self,
        name: str,
        system_prompt: str,
        model=None,
        toolkit=None,
        middlewares=None,
        state=None,
    ):
        self.name = name
        self.system_prompt = system_prompt
        self.model = model
        self.toolkit = toolkit
        self.middlewares = middlewares
        self.state = state or AgentState()
        self.initial_summary = self.state.summary
        self.received = []
        FakeAgent.instances.append(self)

    async def reply(self, message: Msg) -> Msg:
        self.received.append(message.get_text_content())
        # 用 summary 模拟记忆，便于断言状态是否真的持久化
        self.state.summary = ",".join(self.received)
        return Msg(
            name=self.name,
            content=[TextBlock(text="你好，我是 AIQE 助手。")],
            role="assistant",
        )

    async def reply_stream(self, message: Msg):
        for piece in ("你好", "，我是", "AIQE 助手。"):
            yield TextBlockDeltaEvent(
                type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta=piece
            )


class BrokenAgent(FakeAgent):
    """替身 Agent：模拟模型服务异常。"""

    async def reply(self, message: Msg) -> Msg:
        raise RuntimeError("模型服务不可用")


class BrokenStreamAgent(FakeAgent):
    """替身 Agent：流式过程中抛错。"""

    async def reply_stream(self, message: Msg):
        yield TextBlockDeltaEvent(
            type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta="部分"
        )
        raise RuntimeError("流式中断")


class EmptyStreamAgent(FakeAgent):
    """替身 Agent：只输出思考、不产出任何文本增量。"""

    async def reply_stream(self, message: Msg):
        for _ in []:
            yield _


class StaleStateAgent(FakeAgent):
    """替身 Agent：模拟会话里残留未完成工具调用，重置后恢复。"""

    async def reply(self, message: Msg) -> Msg:
        if self.state.context:
            raise ValueError(
                "Agent is waiting for 1 tool calls and external execution results "
                "for 0 tool calls, but received no events."
            )
        return Msg(
            name=self.name,
            content=[TextBlock(text="会话已重置，可以继续")],
            role="assistant",
        )

    async def reply_stream(self, message: Msg):
        if self.state.context:
            raise ValueError(
                "Agent is waiting for 1 tool calls and external execution results "
                "for 0 tool calls, but received no events."
            )
        yield TextBlockDeltaEvent(
            type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta="会话已重置"
        )


@pytest.fixture(autouse=True)
def fake_agent(monkeypatch):
    """默认替换 Agent 与模型构建，避免测试触发真实网络请求。"""
    FakeAgent.instances.clear()
    monkeypatch.setattr(service, "Agent", FakeAgent)
    monkeypatch.setattr(service, "build_model_client", lambda config: None)
    service._build_env_model.cache_clear()


def _first_project_id(client, auth_headers) -> int:
    """取种子项目中的第一个项目。"""
    response = client.get("/api/v1/projects", headers=auth_headers)
    data = response.json()["data"]
    items = data["items"] if isinstance(data, dict) else data
    return items[0]["id"]


def test_chat_requires_login(client):
    """对话接口需要登录。"""
    response = client.post("/api/chat", json={"message": "你好"})
    assert response.status_code == 401


def test_chat_success(client, auth_headers):
    """正常提问返回 Agent 回复文本。"""
    response = client.post("/api/chat", json={"message": "你好"}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["reply"] == "你好，我是 AIQE 助手。"


def test_chat_alias_under_v1(client, auth_headers):
    """/api/v1/chat 与 /api/chat 等价。"""
    response = client.post("/api/v1/chat", json={"message": "你好"}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["reply"] == "你好，我是 AIQE 助手。"


def test_chat_empty_message(client, auth_headers):
    """空白内容视为未填写，返回 422。"""
    response = client.post("/api/chat", json={"message": "   "}, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == 422


def test_chat_missing_message(client, auth_headers):
    """缺少必填参数返回 422。"""
    response = client.post("/api/chat", json={}, headers=auth_headers)
    assert response.status_code == 422


def test_chat_invalid_session_id(client, auth_headers):
    """会话标识格式不合法直接拒绝，避免路径穿越。"""
    response = client.post(
        "/api/chat",
        json={"message": "你好", "session_id": "../etc/passwd"},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_chat_without_api_key(client, auth_headers, monkeypatch):
    """模型中心为空且未配置模型 Key 时返回 503 中文提示。"""
    monkeypatch.setattr(service, "build_model_client", _real_build_model_client)
    monkeypatch.setattr(settings, "dashscope_api_key", "")
    service._build_env_model.cache_clear()

    response = client.post("/api/chat", json={"message": "你好"}, headers=auth_headers)
    assert response.status_code == 503
    assert "DASHSCOPE_API_KEY" in response.json()["message"]


def test_chat_model_error(client, auth_headers, monkeypatch):
    """模型调用异常时返回 502，不暴露堆栈。"""
    monkeypatch.setattr(service, "Agent", BrokenAgent)
    response = client.post("/api/chat", json={"message": "你好"}, headers=auth_headers)
    assert response.status_code == 502
    assert response.json()["message"].startswith("模型调用失败")


def test_chat_session_state_persisted(client, auth_headers):
    """相同 session_id 复用上下文，状态文件落盘并可再次读回。"""
    session_id = "session0001"
    payload = {"message": "第一句", "session_id": session_id}

    assert client.post("/api/chat", json=payload, headers=auth_headers).status_code == 200
    state_file = Path(settings.chat_session_path) / f"{session_id}.json"
    assert state_file.exists()

    second = client.post(
        "/api/chat",
        json={"message": "第二句", "session_id": session_id},
        headers=auth_headers,
    )
    assert second.status_code == 200
    # 第二次请求的 Agent 拿到了上一次落盘的状态
    second_agent = FakeAgent.instances[-1]
    assert second_agent.state.session_id == session_id
    assert second_agent.initial_summary == "第一句"
    assert second_agent.state.summary == "第二句"

    state_file.unlink()
    service._build_env_model.cache_clear()


def test_chat_workspace_logged_and_reused(client, auth_headers, caplog):
    """workspace 入参：打印日志、按会话保存，并在后续消息中复用。"""
    caplog.set_level(logging.INFO, logger="app.modules.chat.service")
    session_id = "wssession0001"
    workspace = "/Users/jijianfeng/Downloads/Phase1/WEB项目-读书屋"

    client.post(
        "/api/chat",
        json={"message": "你好", "session_id": session_id, "workspace": workspace},
        headers=auth_headers,
    )
    assert f"当前工作区：{workspace}" in caplog.text
    meta_file = Path(settings.chat_session_path) / f"{session_id}.workspace.json"
    assert meta_file.exists()

    # 同一会话未重复传 workspace 时，复用已保存的工作区
    caplog.clear()
    client.post(
        "/api/chat",
        json={"message": "继续", "session_id": session_id},
        headers=auth_headers,
    )
    assert f"当前工作区：{workspace}" in caplog.text

    meta_file.unlink()
    (Path(settings.chat_session_path) / f"{session_id}.json").unlink()


def test_chat_workspace_overrides_project(client, auth_headers):
    """显式 workspace 优先于按 project_id 解析出的路径。"""
    project_id = _first_project_id(client, auth_headers)
    workspace = "/tmp/workspace-b"

    client.post(
        "/api/chat",
        json={"message": "你好", "project_id": project_id, "workspace": workspace},
        headers=auth_headers,
    )
    assert workspace in FakeAgent.instances[-1].system_prompt


def test_chat_project_binds_toolkit(client, auth_headers):
    """指定项目时挂载工作区工具，未指定时保持纯对话。"""
    project_id = _first_project_id(client, auth_headers)

    client.post(
        "/api/chat",
        json={"message": "你好", "project_id": project_id},
        headers=auth_headers,
    )
    assert FakeAgent.instances[-1].toolkit is not None
    assert "工作空间" in FakeAgent.instances[-1].system_prompt

    client.post("/api/chat", json={"message": "你好"}, headers=auth_headers)
    assert FakeAgent.instances[-1].toolkit is None


def test_chat_project_not_found(client, auth_headers):
    """项目不存在时返回 404。"""
    response = client.post(
        "/api/chat",
        json={"message": "你好", "project_id": 999999},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_chat_stream_deltas(client, auth_headers):
    """流式接口按 SSE 逐段下发，并以 done 结束。"""
    response = client.post(
        "/api/chat/stream", json={"message": "你好"}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    body = response.text
    assert 'data: {"delta": "你好"}' in body
    assert 'data: {"delta": "AIQE 助手。"}' in body
    assert body.rstrip().endswith("data: {}")


def test_chat_stream_persists_state(client, auth_headers):
    """流式对话结束后同样保存会话状态。"""
    session_id = "streamsession01"
    client.post(
        "/api/chat/stream",
        json={"message": "流式第一句", "session_id": session_id},
        headers=auth_headers,
    )
    state_file = Path(settings.chat_session_path) / f"{session_id}.json"
    assert state_file.exists()
    state_file.unlink()


def test_chat_stream_error_event(client, auth_headers, monkeypatch):
    """流式过程中异常通过 error 事件下发，随后仍有 done 收尾。"""
    monkeypatch.setattr(service, "Agent", BrokenStreamAgent)
    response = client.post(
        "/api/chat/stream", json={"message": "你好"}, headers=auth_headers
    )
    assert response.status_code == 200
    body = response.text
    assert "event: error" in body
    assert "流式中断" in body
    assert "event: done" in body


def test_chat_recovers_from_stale_tool_state(client, auth_headers, monkeypatch):
    """会话残留未完成工具调用时，自动重置会话并重试成功。"""
    session_id = "staletools001"
    client.post(
        "/api/chat", json={"message": "你好", "session_id": session_id}, headers=auth_headers
    )
    assert (Path(settings.chat_session_path) / f"{session_id}.json").exists()

    monkeypatch.setattr(service, "Agent", StaleStateAgent)
    stream_body = client.post(
        "/api/chat/stream",
        json={"message": "继续", "session_id": session_id},
        headers=auth_headers,
    ).text
    assert "会话已重置" in stream_body
    assert "event: error" not in stream_body

    reply = client.post(
        "/api/chat", json={"message": "再继续", "session_id": session_id}, headers=auth_headers
    )
    assert reply.status_code == 200
    assert reply.json()["data"]["reply"] == "会话已重置，可以继续"

    (Path(settings.chat_session_path) / f"{session_id}.json").unlink()


def test_chat_stream_empty_reply(client, auth_headers, monkeypatch):
    """模型没有任何文本产出时，下发可定位的 error 事件并正常收尾。"""
    monkeypatch.setattr(service, "Agent", EmptyStreamAgent)
    body = client.post(
        "/api/chat/stream", json={"message": "你好"}, headers=auth_headers
    ).text
    assert "event: error" in body
    assert "未返回文本内容" in body
    assert "event: done" in body


class EventStreamAgent(FakeAgent):
    """替身 Agent：先输出思考与工具事件，再输出正文。"""

    async def reply_stream(self, message: Msg):
        yield ThinkingBlockStartEvent(
            type=EventType.THINKING_BLOCK_START, reply_id="r", block_id="t"
        )
        yield ToolCallStartEvent(
            type=EventType.TOOL_CALL_START,
            reply_id="r",
            tool_call_id="c1",
            tool_call_name="Bash",
        )
        yield ToolResultStartEvent(
            type=EventType.TOOL_RESULT_START,
            reply_id="r",
            tool_call_id="c1",
            tool_call_name="Bash",
        )
        yield TextBlockDeltaEvent(
            type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta="录制完成"
        )

    async def reply(self, message: Msg) -> Msg:
        self.received.append(message.get_text_content())
        return Msg(
            name=self.name, content=[TextBlock(text="录制完成")], role="assistant"
        )


class SlowStreamAgent(FakeAgent):
    """替身 Agent：产出间隔超过心跳间隔，用于验证保活帧。"""

    async def reply_stream(self, message: Msg):
        await asyncio.sleep(0.35)
        yield TextBlockDeltaEvent(
            type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta="慢回复"
        )


class HangingStreamAgent(FakeAgent):
    """替身 Agent：长时间没有任何事件，用于验证空闲超时兜底。"""

    async def reply_stream(self, message: Msg):
        await asyncio.sleep(0.5)
        for _ in []:
            yield _


def test_chat_stream_status_events(client, auth_headers, monkeypatch):
    """思考与工具调用过程以 status 事件下发，前端据此展示当前动作。"""
    monkeypatch.setattr(service, "Agent", EventStreamAgent)
    body = client.post(
        "/api/chat/stream", json={"message": "开始录制"}, headers=auth_headers
    ).text
    assert "event: status" in body
    assert "正在思考…" in body
    assert "正在执行工具 Bash" in body
    assert 'data: {"delta": "录制完成"}' in body
    assert "event: done" in body


def test_chat_stream_heartbeat(client, auth_headers, monkeypatch):
    """长时间没有事件时下发 SSE 注释帧，避免前端把连接当卡死。"""
    monkeypatch.setattr(service, "Agent", SlowStreamAgent)
    monkeypatch.setattr(service, "HEARTBEAT_INTERVAL", 0.1)
    monkeypatch.setattr(service, "IDLE_TIMEOUT", 10.0)

    body = client.post(
        "/api/chat/stream", json={"message": "你好"}, headers=auth_headers
    ).text
    assert ": ping" in body
    assert 'data: {"delta": "慢回复"}' in body


def test_chat_stream_idle_timeout(client, auth_headers, monkeypatch):
    """连续空闲超过上限时按响应超时结束，不再无限等待。"""
    monkeypatch.setattr(service, "Agent", HangingStreamAgent)
    monkeypatch.setattr(service, "HEARTBEAT_INTERVAL", 0.05)
    monkeypatch.setattr(service, "IDLE_TIMEOUT", 0.12)

    body = client.post(
        "/api/chat/stream", json={"message": "你好"}, headers=auth_headers
    ).text
    assert "event: error" in body
    assert "响应超时" in body
    assert "event: done" in body


def _model_payload(name: str, code: str) -> dict:
    return {
        "name": name,
        "provider": "openai",
        "model_code": code,
        "base_url": "https://api.openai.com/v1",
        "api_key": "sk-test-0000000000",
    }


def test_chat_selects_model_from_center(client, auth_headers, monkeypatch, caplog):
    """未传 model_id 用默认模型，传入后切换到指定模型并打印日志。"""
    caplog.set_level(logging.INFO, logger="app.modules.chat.service")
    seen = []
    monkeypatch.setattr(service, "build_model_client", lambda config: seen.append(config))

    # 清掉可能残留的模型，保证 A 是默认模型
    for item in client.get("/api/v1/models", headers=auth_headers).json()["data"]:
        client.delete(f"/api/v1/models/{item['id']}", headers=auth_headers)

    model_a = client.post(
        "/api/v1/models", json=_model_payload("模型A", "model-a"), headers=auth_headers
    ).json()["data"]
    model_b = client.post(
        "/api/v1/models", json=_model_payload("模型B", "model-b"), headers=auth_headers
    ).json()["data"]

    # 不传 model_id → 默认模型 A
    caplog.clear()
    client.post("/api/chat", json={"message": "你好"}, headers=auth_headers)
    assert "当前模型：模型A" in caplog.text
    assert seen[-1].model_code == "model-a"

    # 传 model_id → 使用模型 B
    caplog.clear()
    client.post(
        "/api/chat", json={"message": "你好", "model_id": model_b["id"]}, headers=auth_headers
    )
    assert "当前模型：模型B" in caplog.text
    assert "model-b" in caplog.text
    assert seen[-1].model_code == "model-b"
    assert seen[-1].id == model_b["id"]

    for item in (model_a, model_b):
        client.delete(f"/api/v1/models/{item['id']}", headers=auth_headers)


def test_chat_unknown_model_id(client, auth_headers):
    """模型 ID 不存在时返回 404。"""
    response = client.post(
        "/api/chat", json={"message": "你好", "model_id": 999999}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["message"] == "模型不存在"


def _first_project(client, auth_headers) -> dict:
    """取种子项目中的第一个项目（含工作区路径）。"""
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return items["items"][0] if isinstance(items, dict) else items[0]


def _create_model(client, auth_headers, name: str, code: str) -> dict:
    return client.post(
        "/api/v1/models",
        json={
            "name": name,
            "provider": "openai",
            "model_code": code,
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-test-0000000000",
        },
        headers=auth_headers,
    ).json()["data"]


def _create_agent(client, auth_headers, project_id: int, name: str, **overrides) -> dict:
    payload = {
        "project_id": project_id,
        "name": name,
        "system_prompt": "",
        "description": "",
        **overrides,
    }
    return client.post("/api/v1/agents", json=payload, headers=auth_headers).json()["data"]


def test_chat_unknown_agent_id(client, auth_headers):
    """智能体 ID 不存在时返回 404。"""
    response = client.post(
        "/api/chat", json={"message": "你好", "agent_id": 999999}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["message"] == "智能体配置不存在"


def test_chat_agent_applies_model_prompt_skills(client, auth_headers, monkeypatch, caplog):
    """选中智能体后使用其绑定模型、系统提示词与 Skill，模型选择优先级高于请求 model_id。"""
    caplog.set_level(logging.INFO, logger="app.modules.chat.service")
    project = _first_project(client, auth_headers)
    skill_dir = Path(project["workspace_path"]) / ".aiqe" / "skills" / "skill-a"
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: skill-a\ndescription: 接口用例生成\n---\n\n按接口文档生成用例。",
        encoding="utf-8",
    )

    seen = []
    monkeypatch.setattr(service, "build_model_client", lambda config: seen.append(config))

    model_a = _create_model(client, auth_headers, "模型A", "model-a")
    model_b = _create_model(client, auth_headers, "模型B", "model-b")
    agent = _create_agent(
        client,
        auth_headers,
        project["id"],
        "接口智能体",
        system_prompt="你是接口测试专家。",
        model_id=model_b["id"],
        skills=["skill-a"],
        mcp=[],
    )

    response = client.post(
        "/api/chat",
        json={
            "message": "你好",
            "agent_id": agent["id"],
            "model_id": model_a["id"],
        },
        headers=auth_headers,
    )
    assert response.status_code == 200

    # 智能体绑定模型优先于请求里的 model_id
    assert seen[-1].model_code == "model-b"
    fake = FakeAgent.instances[-1]
    assert "你是接口测试专家。" in fake.system_prompt
    assert "接口智能体" in fake.system_prompt
    assert fake.toolkit is not None
    # 对话接口无人值守，工具调用需自动放行
    assert fake.state.permission_context.mode == PermissionMode.BYPASS

    # 日志包含智能体、模型与 Skill 名称
    assert "当前智能体：接口智能体" in caplog.text
    assert "模型B" in caplog.text
    assert "skill-a" in caplog.text

    # Skill 已被 Toolkit 加载，可生成技能说明
    import asyncio

    instructions = asyncio.run(fake.toolkit.get_skill_instructions())
    assert "skill-a" in instructions

    import shutil

    shutil.rmtree(skill_dir, ignore_errors=True)


def test_chat_agent_without_model_uses_request_model(client, auth_headers, monkeypatch):
    """智能体未绑定模型时，回退到请求的 model_id。"""
    project = _first_project(client, auth_headers)
    seen = []
    monkeypatch.setattr(service, "build_model_client", lambda config: seen.append(config))
    model = _create_model(client, auth_headers, "模型C", "model-c")
    agent = _create_agent(client, auth_headers, project["id"], "无模型智能体")

    response = client.post(
        "/api/chat",
        json={"message": "你好", "agent_id": agent["id"], "model_id": model["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert seen[-1].model_code == "model-c"


def test_build_mcp_client_configs():
    """MCP 配置转换：命令型长连接、HTTP 型无状态，非法名称做安全化处理。"""
    stdio = service.build_mcp_client(
        "服务一", {"command": "npx -y demo", "env": {"A": "1"}}, 0
    )
    assert stdio is not None
    assert stdio.name == "mcp_0"
    assert stdio.is_stateful is True
    assert stdio.mcp_config.command == "npx"
    assert stdio.mcp_config.args == ["-y", "demo"]
    assert stdio.mcp_config.env == {"A": "1"}

    http = service.build_mcp_client("server", {"url": "http://127.0.0.1:9/mcp"}, 1)
    assert http is not None
    assert http.name == "server"
    assert http.is_stateful is False
    assert http.mcp_config.url == "http://127.0.0.1:9/mcp"

    assert service.build_mcp_client("empty", {}, 2) is None
