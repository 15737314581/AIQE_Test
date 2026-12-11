"""智能体会话接口测试：会话创建、历史列表、停止，以及对话按会话 cwd / 智能体执行。"""

import logging

import pytest
from agentscope.event import EventType, TextBlockDeltaEvent
from agentscope.message import (
    HintBlock,
    Msg,
    TextBlock,
    ThinkingBlock,
    ToolCallBlock,
    ToolResultBlock,
)
from agentscope.state import AgentState

from app.modules.chat import service as chat_service


class FakeAgent:
    """替身 Agent：记录本次组装信息，返回固定回复。"""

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
        FakeAgent.instances.append(self)

    async def reply(self, message: Msg) -> Msg:
        return Msg(name=self.name, content=[TextBlock(text="会话回复")], role="assistant")

    async def reply_stream(self, message: Msg):
        yield TextBlockDeltaEvent(
            type=EventType.TEXT_BLOCK_DELTA, reply_id="r", block_id="b", delta="会话回复"
        )


@pytest.fixture(autouse=True)
def fake_agent(monkeypatch):
    """替换 Agent 与模型构建，避免测试触发真实网络请求。"""
    FakeAgent.instances.clear()
    monkeypatch.setattr(chat_service, "Agent", FakeAgent)
    monkeypatch.setattr(chat_service, "build_model_client", lambda config: None)


def _project(client, auth_headers) -> dict:
    data = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return data["items"][0] if isinstance(data, dict) else data[0]


def _create_agent(client, auth_headers, project_id: int, name: str, **overrides) -> dict:
    payload = {"project_id": project_id, "name": name, "system_prompt": "", **overrides}
    response = client.post("/api/v1/agents", json=payload, headers=auth_headers)
    assert response.status_code == 200
    return response.json()["data"]


def _create_session(client, auth_headers, **payload) -> dict:
    response = client.post("/api/v1/agent-sessions", json=payload, headers=auth_headers)
    assert response.status_code == 200
    return response.json()["data"]


def test_session_requires_login(client):
    """会话接口需要登录。"""
    assert client.post("/api/v1/agent-sessions", json={}).status_code == 401


def test_create_session_without_agent(client, auth_headers):
    """不选智能体：agent_id 为空，cwd 为项目工作空间，默认标题与状态。"""
    project = _project(client, auth_headers)
    session = _create_session(client, auth_headers, project_id=project["id"])

    assert session["agent_id"] is None
    assert session["agent_name"] == ""
    assert session["session_type"] == "WEB界面分析"
    assert session["title"] == "新会话"
    assert session["status"] == "running"
    assert session["cwd"] == project["workspace_path"]
    assert len(session["acp_session_id"]) >= 8


def test_create_session_with_agent_uses_workspace(client, auth_headers):
    """选了智能体：cwd 指向该智能体的 agent_ 目录，项目取智能体所属项目。"""
    project = _project(client, auth_headers)
    agent = _create_agent(
        client, auth_headers, project["id"], "接口智能体", system_prompt="你是接口测试专家。"
    )

    session = _create_session(client, auth_headers, agent_id=agent["id"])

    assert session["agent_id"] == agent["id"]
    assert session["agent_name"] == "接口智能体"
    assert session["project_id"] == project["id"]
    assert session["cwd"].endswith(agent["workspace_path"].replace("/", "/"))
    assert agent["workspace_path"] in session["cwd"]


def test_create_session_unknown_agent(client, auth_headers):
    """智能体不存在返回 404。"""
    response = client.post(
        "/api/v1/agent-sessions", json={"agent_id": 999999}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["message"] == "智能体配置不存在"


def test_list_sessions_filters(client, auth_headers):
    """会话列表支持按项目 / 智能体过滤，创建时间倒序。"""
    project = _project(client, auth_headers)
    agent = _create_agent(client, auth_headers, project["id"], "Web 智能体")

    first = _create_session(client, auth_headers, project_id=project["id"], title="第一个")
    second = _create_session(client, auth_headers, agent_id=agent["id"], title="第二个")

    data = client.get(
        "/api/v1/agent-sessions", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert data["total"] == 2
    assert [item["id"] for item in data["items"]] == [second["id"], first["id"]]

    data = client.get(
        "/api/v1/agent-sessions", params={"agent_id": agent["id"]}, headers=auth_headers
    ).json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] == second["id"]


def test_list_sessions_shows_first_question(client, auth_headers):
    """历史列表带首条提问预览：取首条用户文本、折叠换行，超长截断，空会话为空串。"""
    project = _project(client, auth_headers)
    answered = _create_session(client, auth_headers, project_id=project["id"], title="有提问")
    empty = _create_session(client, auth_headers, project_id=project["id"], title="空会话")
    long_one = _create_session(client, auth_headers, project_id=project["id"], title="超长")

    chat_service.save_state(
        answered["acp_session_id"],
        AgentState(
            session_id=answered["acp_session_id"],
            context=[
                Msg(name="用户", role="user", content=[TextBlock(text="第一行\n第二行")]),
                Msg(name="助手", role="assistant", content=[TextBlock(text="回复")]),
                Msg(name="用户", role="user", content=[TextBlock(text="后续追问")]),
            ],
        ),
    )
    long_question = "长" * 130
    chat_service.save_state(
        long_one["acp_session_id"],
        AgentState(
            session_id=long_one["acp_session_id"],
            context=[Msg(name="用户", role="user", content=[TextBlock(text=long_question)])],
        ),
    )

    data = client.get(
        "/api/v1/agent-sessions", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    items = {item["title"]: item for item in data["items"]}
    assert items["有提问"]["first_message"] == "第一行 第二行"
    assert items["空会话"]["first_message"] == ""
    assert items["超长"]["first_message"] == f"{'长' * 120}…"
    assert empty["id"] in [item["id"] for item in data["items"]]


def test_session_detail_and_stop(client, auth_headers):
    """详情可查；停止后状态为 stopped，记录原因与取消时间。"""
    project = _project(client, auth_headers)
    session = _create_session(client, auth_headers, project_id=project["id"])

    detail = client.get(
        f"/api/v1/agent-sessions/{session['id']}", headers=auth_headers
    ).json()["data"]
    assert detail["acp_session_id"] == session["acp_session_id"]

    stopped = client.post(
        f"/api/v1/agent-sessions/{session['id']}/stop",
        json={"reason": "测试结束"},
        headers=auth_headers,
    ).json()["data"]
    assert stopped["status"] == "stopped"
    assert stopped["stop_reason"] == "测试结束"
    assert stopped["cancelled_at"]


def test_session_messages_returns_text_history(client, auth_headers):
    """恢复会话的历史消息：只回显用户与助手文本，跳过思考、工具与系统提示块。"""
    project = _project(client, auth_headers)
    session = _create_session(client, auth_headers, project_id=project["id"])

    empty = client.get(
        f"/api/v1/agent-sessions/{session['id']}/messages", headers=auth_headers
    ).json()["data"]
    assert empty == {"total": 0, "items": []}

    state = AgentState(
        session_id=session["acp_session_id"],
        context=[
            Msg(name="用户", role="user", content=[TextBlock(text="登录接口怎么写用例？")]),
            Msg(
                name="助手",
                role="assistant",
                content=[
                    ThinkingBlock(thinking="先分析需求"),
                    TextBlock(text="先覆盖正常登录"),
                    ToolCallBlock(id="call-1", name="search", input='{"q": "登录"}'),
                ],
            ),
            Msg(
                name="工具",
                role="assistant",
                content=[ToolResultBlock(id="call-1", name="search", output="检索结果")],
            ),
            Msg(
                name="助手",
                role="assistant",
                content=[TextBlock(text="再覆盖异常分支"), HintBlock(hint="系统提示")],
            ),
            Msg(name="用户", role="user", content=[TextBlock(text="继续")]),
        ],
    )
    chat_service.save_state(session["acp_session_id"], state)

    data = client.get(
        f"/api/v1/agent-sessions/{session['id']}/messages", headers=auth_headers
    ).json()["data"]
    assert data["total"] == 3
    assert [item["role"] for item in data["items"]] == ["user", "assistant", "user"]
    assert data["items"][1]["content"] == "先覆盖正常登录\n再覆盖异常分支"
    assert data["items"][2]["content"] == "继续"

    last = client.get(
        f"/api/v1/agent-sessions/{session['id']}/messages",
        params={"limit": 1},
        headers=auth_headers,
    ).json()["data"]
    assert last["total"] == 1
    assert last["items"][0]["content"] == "继续"


def test_session_not_found(client, auth_headers):
    """会话不存在返回 404。"""
    assert (
        client.get("/api/v1/agent-sessions/999999", headers=auth_headers).status_code == 404
    )


def test_chat_uses_session_cwd_and_agent(client, auth_headers, caplog):
    """对话按会话记录复用 cwd 与智能体，日志与系统提示词均可验证。"""
    caplog.set_level(logging.INFO, logger="app.modules.chat.service")
    project = _project(client, auth_headers)
    agent = _create_agent(
        client, auth_headers, project["id"], "接口智能体", system_prompt="你是接口测试专家。"
    )
    session = _create_session(client, auth_headers, agent_id=agent["id"])

    response = client.post(
        "/api/v1/chat",
        json={"message": "你好", "session_id": session["acp_session_id"]},
        headers=auth_headers,
    )
    assert response.status_code == 200

    fake = FakeAgent.instances[-1]
    # 智能体由会话记录带入，cwd 覆盖项目工作空间
    assert "你是接口测试专家。" in fake.system_prompt
    assert session["cwd"] in fake.system_prompt
    assert "当前智能体：接口智能体" in caplog.text
    assert session["acp_session_id"] in caplog.text


def test_chat_rejects_stopped_session(client, auth_headers):
    """已停止的会话不允许继续对话。"""
    project = _project(client, auth_headers)
    session = _create_session(client, auth_headers, project_id=project["id"])
    client.post(f"/api/v1/agent-sessions/{session['id']}/stop", headers=auth_headers)

    response = client.post(
        "/api/v1/chat",
        json={"message": "继续", "session_id": session["acp_session_id"]},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert "会话已停止" in response.json()["message"]
