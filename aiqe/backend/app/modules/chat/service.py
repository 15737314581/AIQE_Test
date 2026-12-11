"""对话服务：基于 AgentScope 提供流式对话能力。

- 会话状态：按 ``session_id`` 把 AgentScope ``AgentState`` 落盘到
  ``CHAT_SESSION_DIR``（默认 aiqe/backend/data/chat_sessions），每次请求先恢复
  再执行，实现真正的多轮记忆；同一会话并发请求串行执行
- 工作区绑定：传入项目工作区目录时，挂载 LocalBackend 下的
  Read / Bash / Glob / Grep 工具，让 Agent 能读文件、跑脚本
- 模型选择：按请求传入的模型中心模型 ID 构建 AgentScope 模型客户端，
  未指定时使用默认模型，模型中心为空时回退到 .env 里的 DashScope 配置
- 智能体：传入智能体 ID 时，用该智能体绑定的模型、系统提示词、Skill 与 MCP
  组装 Agent；未传入时仍走默认对话
"""

import asyncio
import json
import logging
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from agentscope.agent import Agent
from agentscope.credential import (
    AnthropicCredential,
    DashScopeCredential,
    DeepSeekCredential,
    OpenAICredential,
)
from agentscope.event import EventType
from agentscope.mcp import HttpMCPConfig, MCPClient, StdioMCPConfig
from agentscope.message import UserMsg
from agentscope.middleware import AgenticMemoryMiddleware
from agentscope.permission import (
    AdditionalWorkingDirectory,
    PermissionContext,
    PermissionMode,
)
from agentscope.model import (
    AnthropicChatModel,
    DashScopeChatModel,
    DeepSeekChatModel,
    OpenAIChatModel,
)
from agentscope.state import AgentState
from agentscope.tool import Bash, Edit, Glob, Grep, LocalBackend, Read, Toolkit, Write

from app.core.config import settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

# 智能体身份与行为约束，后续接入模型配置页时再做细化
SYSTEM_PROMPT = (
    "你是 AIQE 测试管理平台的智能助手，请用简洁的中文回答用户问题。"
    "当用户询问你正在使用什么模型时，如实说明下方告知你的模型信息，不要以「无法透露」回避。"
)

# 长期记忆使用约定：Append 到智能体 system_prompt 末尾，
# 与 AgenticMemoryMiddleware 自带的说明共同约束记忆文件的写法
MEMORY_PROMPT = (
    "\n【长期记忆使用约定】"
    "\n1. 你的工作目录下有一个 Memory 文件夹，里面有一个 MEMORY.md 索引文件，"
    "系统会自动把该索引加载到上下文中。"
    "\n2. 遇到值得长期保留的信息（用户偏好、项目决策、踩坑反馈、重要参考资料），"
    "使用 Write 工具在 Memory/ 下新建一个 .md 文件，文件路径必须使用绝对路径。"
    "\n3. 每个 .md 文件顶部必须写 YAML frontmatter，包含三个字段："
    "name（简短名字）、description（一句话描述，要写具体，未来靠它判断要不要召回）、"
    "type（只能是 user / feedback / project / reference 四种之一）。"
    "\n4. 对于 feedback 和 project 类型的记忆，正文固定三段式：先写规则或事实，"
    "然后另起一行写 \"Why:\" 解释原因，再另起一行写 \"How to apply:\" 说明下次怎么用。"
    "\n5. 每新建一个记忆文件，必须同步在 Memory/MEMORY.md 里加一行索引，"
    "格式是 \"- [名字](文件名.md) — 一句话说明\"；修改 MEMORY.md 前先用 Read 读取。"
    "\n6. 只有「以后真的还会用到」的信息才写，临时话题、一次性指令别写进去，"
    "避免记忆目录膨胀。"
)

# session_id 允许字母、数字、下划线、中划线，长度 8-64
SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

# 同一会话的并发请求串行处理，避免状态互相覆盖
_session_locks: dict[str, asyncio.Lock] = {}


# 各接口类型的默认 base_url，模型中心未填写时使用
DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "dashscope": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "anthropic": "https://api.anthropic.com",
    "moonshot": "https://api.moonshot.cn/v1",
    "volcengine": "https://ark.cn-beijing.volces.com/api/v3",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "xai": "https://api.x.ai/v1",
    "minimax": "https://api.minimax.chat/v1",
    "ollama": "http://localhost:11434/v1",
}


@dataclass(frozen=True)
class ModelConfig:
    """一次对话使用的模型配置（来自模型中心）。"""

    id: int | None
    name: str
    provider: str
    model_code: str
    base_url: str
    api_key: str


@dataclass(frozen=True)
class AgentProfile:
    """一次对话使用的智能体配置（来自智能体中心）。

    Skill 已解析为本地目录绝对路径，MCP 已解析为配置文件内容，
    由调用方直接交给 Toolkit 使用。
    """

    id: int
    name: str
    project_id: int
    system_prompt: str
    skill_dirs: tuple[str, ...]
    mcp_configs: tuple[tuple[str, dict], ...]
    # 智能体自己的工作目录（创建时生成并落库），长期记忆 Memory/ 放在这里
    agent_workspace: str | None = None


# MCP 名称会拼进模型可见的工具名，只允许字母、数字、下划线、短横线
MCP_NAME_PATTERN = re.compile(r"[^A-Za-z0-9_-]")

# MCP 启动可能卡在下载依赖或握手阶段，超时按失败跳过，避免拖死整轮对话
MCP_CONNECT_TIMEOUT = 15

# 流式对话心跳间隔（秒）：没有事件时也按该间隔下发注释帧，让前端确认连接存活
HEARTBEAT_INTERVAL = 15.0

# 流式对话空闲上限（秒）：连续这么久没有任何事件即判定卡死并结束本轮；
# 需大于 Bash 工具 10 分钟的上限，避免长时间命令行执行被误判
IDLE_TIMEOUT = 900.0


@lru_cache
def _build_env_model() -> DashScopeChatModel:
    """模型中心为空时的兜底模型：读 .env 里的 DashScope 配置。

    客户端在进程内复用，避免每次请求重复建连接；未配置 Key 时直接报错，
    避免把鉴权异常包装成模型调用失败。
    """
    api_key = settings.dashscope_api_key.strip()
    if not api_key:
        raise AppError(
            503,
            "尚未配置模型 API Key，请在「模型中心」新增模型，"
            "或在 aiqe/backend/.env 中设置 DASHSCOPE_API_KEY",
        )
    return DashScopeChatModel(
        credential=DashScopeCredential(api_key=api_key),
        model=settings.ai_chat_model,
    )


def build_model_client(config: ModelConfig | None):
    """按模型中心配置构建 AgentScope 模型客户端；未配置时用环境兜底模型。"""
    if config is None:
        return _build_env_model()

    base_url = (config.base_url or "").strip() or DEFAULT_BASE_URLS.get(config.provider, "")
    provider = config.provider

    if provider == "dashscope":
        kwargs = {"api_key": config.api_key}
        if base_url:
            kwargs["base_url"] = base_url
        return DashScopeChatModel(
            credential=DashScopeCredential(**kwargs), model=config.model_code
        )
    if provider == "deepseek":
        return DeepSeekChatModel(
            credential=DeepSeekCredential(api_key=config.api_key, base_url=base_url),
            model=config.model_code,
        )
    if provider == "anthropic":
        return AnthropicChatModel(
            credential=AnthropicCredential(
                api_key=config.api_key, base_url=base_url or None
            ),
            model=config.model_code,
        )
    # openai 与 custom 都按 OpenAI 兼容协议调用
    return OpenAIChatModel(
        credential=OpenAICredential(
            api_key=config.api_key,
            base_url=base_url or DEFAULT_BASE_URLS["openai"],
        ),
        model=config.model_code,
    )


def _log_model(config: ModelConfig | None) -> None:
    """打印本次对话使用的模型（不包含 Key）。"""
    if config is None:
        logger.info("当前模型：环境默认 %s（provider=dashscope）", settings.ai_chat_model)
        return
    logger.info(
        "当前模型：%s（id=%s，%s/%s，base_url=%s）",
        config.name,
        config.id,
        config.provider,
        config.model_code,
        config.base_url,
    )


def _log_agent(profile: AgentProfile | None, model_config: ModelConfig | None) -> None:
    """打印本次对话使用的智能体及其加载的能力，便于排查。"""
    if profile is None:
        return
    logger.info(
        "当前智能体：%s（id=%s，模型=%s，Skill %d 个%s，MCP %d 个%s）",
        profile.name,
        profile.id,
        model_config.name if model_config else "默认模型",
        len(profile.skill_dirs),
        f"[{', '.join(Path(item).name for item in profile.skill_dirs)}]"
        if profile.skill_dirs
        else "",
        len(profile.mcp_configs),
        f"[{', '.join(name for name, _ in profile.mcp_configs)}]"
        if profile.mcp_configs
        else "",
    )


def _session_path(session_id: str) -> Path:
    """校验会话标识并返回状态文件路径，防止路径穿越。"""
    if not SESSION_ID_PATTERN.match(session_id or ""):
        raise AppError(422, "会话标识不合法")
    return Path(settings.chat_session_path) / f"{session_id}.json"


def load_state(session_id: str | None) -> AgentState | None:
    """读取会话状态；文件不存在或损坏时按新会话处理。"""
    if not session_id:
        return None
    path = _session_path(session_id)
    if not path.exists():
        return None
    try:
        state = AgentState.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("会话状态解析失败，按新会话处理：%s", session_id)
        return None
    state.session_id = session_id
    return state


def save_state(session_id: str | None, state: AgentState) -> None:
    """把会话状态原子写回磁盘（先写临时文件再替换）。"""
    if not session_id:
        return
    path = _session_path(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    state.session_id = session_id
    tmp = path.with_suffix(".tmp")
    tmp.write_text(state.model_dump_json(), encoding="utf-8")
    os.replace(tmp, path)


def _block_text(block) -> str:
    """取内容块的文本；思考块、工具块与系统提示块不参与回显。"""
    block_type = getattr(block, "type", None)
    if isinstance(block, dict):
        block_type = block.get("type")
    if block_type != "text":
        return ""
    text = block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
    return (text or "").strip()


def _message_time(msg) -> str:
    """消息时间统一成 ``YYYY-MM-DD HH:MM:SS``，兼容 datetime 与 ISO 字符串。"""
    text = str(getattr(msg, "created_at", "") or "").replace("T", " ")
    return text[:19]


def session_history(session_id: str | None, limit: int = 200) -> list[dict]:
    """从会话状态文件提取可回显的历史消息。

    仅保留用户与助手的文本内容，跳过思考、工具调用/结果与系统提示块；
    同一轮里被工具调用打断的连续助手文本合并为一个回复气泡。
    """
    state = load_state(session_id)
    if state is None:
        return []

    items: list[dict] = []
    for msg in state.context or []:
        role = getattr(msg, "role", "")
        if role not in ("user", "assistant"):
            continue
        content = getattr(msg, "content", None)
        if isinstance(content, str):
            text = content.strip()
        else:
            text = "\n".join(
                part for part in (_block_text(block) for block in content or []) if part
            )
        if not text:
            continue
        if role == "assistant" and items and items[-1]["role"] == "assistant":
            items[-1]["content"] = f'{items[-1]["content"]}\n{text}'
            continue
        items.append({"role": role, "content": text, "created_at": _message_time(msg)})
    return items[-limit:]


def session_first_message(session_id: str | None, limit: int = 120) -> str:
    """取会话的首条用户提问，供历史列表预览；无提问时返回空串。

    换行折叠为空格并截断到 ``limit`` 个字符，超出部分以省略号结尾。
    """
    state = load_state(session_id)
    if state is None:
        return ""
    for msg in state.context or []:
        if getattr(msg, "role", "") != "user":
            continue
        content = getattr(msg, "content", None)
        if isinstance(content, str):
            text = content.strip()
        else:
            text = "\n".join(
                part for part in (_block_text(block) for block in content or []) if part
            )
        if not text:
            continue
        text = re.sub(r"\s+", " ", text)
        return text[:limit] + ("…" if len(text) > limit else "")
    return ""

def _workspace_meta_path(session_id: str) -> Path:
    """工作区上下文文件路径（与会话状态同目录，同一层级做标识校验）。"""
    return _session_path(session_id).with_suffix(".workspace.json")


def load_workspace(session_id: str | None) -> str | None:
    """读取会话已保存的工作区路径。"""
    if not session_id:
        return None
    path = _workspace_meta_path(session_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("workspace") or None
    except Exception:
        logger.warning("工作区上下文读取失败：%s", session_id)
        return None


def save_workspace(session_id: str | None, workspace: str | None) -> None:
    """保存会话的工作区上下文，后续消息未重复传入时可直接复用。"""
    if not session_id or not workspace:
        return
    path = _workspace_meta_path(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"workspace": workspace}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _safe_save_workspace(session_id: str | None, workspace: str | None) -> None:
    """工作区上下文保存失败不影响对话本身。"""
    try:
        save_workspace(session_id, workspace)
    except Exception:
        logger.exception("工作区上下文保存失败：%s", session_id)


def resolve_workspace(session_id: str | None, workspace_path: str | None) -> str | None:
    """解析本次对话的工作区：优先用本次传入，否则复用会话已保存的路径。"""
    provided = (workspace_path or "").strip()
    if provided:
        _safe_save_workspace(session_id, provided)
        logger.info("当前工作区：%s（session_id=%s）", provided, session_id or "-")
        return provided

    saved = load_workspace(session_id)
    logger.info("当前工作区：%s（session_id=%s，复用会话上下文）", saved or "未绑定", session_id or "-")
    return saved


@asynccontextmanager
async def _session_guard(session_id: str | None):
    """同一会话加锁；无 session_id 时不加锁。"""
    if not session_id:
        yield
        return
    lock = _session_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        yield


def build_toolkit(
    workspace_path: str | None,
    skill_dirs: tuple[str, ...] | None = None,
    mcp_clients: list[MCPClient] | None = None,
) -> Toolkit | None:
    """按工作区、Skill 目录与 MCP 客户端构建工具集，均为空时返回 None。

    智能体需要自行维护 Memory/ 下的 Markdown 记忆，因此显式提供
    Read / Write / Edit 三个文件工具。
    """
    tools = []
    if workspace_path:
        backend = LocalBackend(workdir=workspace_path)
        tools = [
            Read(backend=backend),
            Write(backend=backend),
            Edit(backend=backend),
            # Bash 的工作目录需单独指定，否则会落在后端进程目录
            Bash(backend=backend, cwd=workspace_path),
            Glob(backend=backend),
            Grep(backend=backend),
        ]
    skill_paths = [str(path) for path in skill_dirs or ()]
    mcps = list(mcp_clients or [])
    if not tools and not skill_paths and not mcps:
        return None
    return Toolkit(tools=tools, skills_or_loaders=skill_paths, mcps=mcps)


def build_mcp_client(name: str, config: dict, index: int = 0) -> MCPClient | None:
    """按 MCP 中心的配置构建客户端；配置缺少命令与地址时返回 None。

    命令型（stdio）必须是长连接，HTTP 型按无状态调用，避免每次对话都维持连接。
    """
    safe_name = name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else f"mcp_{index}"
    command = str(config.get("command") or "").strip()
    url = str(config.get("url") or "").strip()

    if command:
        parts = command.split()
        args = [str(item) for item in (config.get("args") or []) if str(item).strip()]
        # 旧配置可能把参数写进 command 字符串，此时按空白拆分
        if not args:
            args = parts[1:]
        env = {
            str(key): str(value)
            for key, value in (config.get("env") or {}).items()
            if str(key).strip()
        }
        return MCPClient(
            name=safe_name,
            is_stateful=True,
            mcp_config=StdioMCPConfig(
                command=parts[0],
                args=args or None,
                env=env or None,
            ),
        )
    if url:
        headers = {
            str(key): str(value)
            for key, value in (config.get("headers") or {}).items()
            if str(key).strip()
        }
        return MCPClient(
            name=safe_name,
            is_stateful=False,
            mcp_config=HttpMCPConfig(url=url, headers=headers or None),
        )
    return None


@asynccontextmanager
async def _open_mcp_clients(
    configs: tuple[tuple[str, dict], ...],
) -> AsyncIterator[list[MCPClient]]:
    """连接智能体绑定的 MCP；单个失败只跳过，不影响对话本身。"""
    clients: list[MCPClient] = []
    try:
        for index, (name, config) in enumerate(configs):
            client = build_mcp_client(name, config, index)
            if client is None:
                logger.warning("MCP「%s」缺少命令或地址，已跳过", name)
                continue
            try:
                await asyncio.wait_for(client.connect(), timeout=MCP_CONNECT_TIMEOUT)
            except Exception as exc:
                logger.warning("MCP「%s」连接失败，已跳过：%s", name, exc)
                continue
            clients.append(client)
        yield clients
    finally:
        for client in clients:
            try:
                await client.close()
            except Exception:
                logger.warning("MCP「%s」关闭失败", client.name)


def _ensure_memory_layout(agent_workspace: str) -> Path:
    """确保智能体工作目录下存在 Memory/MEMORY.md，返回 Memory 目录。

    AgenticMemoryMiddleware 也会在首次生成系统提示词时补建，
    这里提前创建，保证智能体一跑起来就能看到索引文件。
    """
    memory_dir = Path(agent_workspace) / "Memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    memory_md = memory_dir / "MEMORY.md"
    if not memory_md.exists():
        memory_md.write_text("", encoding="utf-8")
    return memory_dir


def _with_autonomous_permission(
    state: AgentState | None,
    memory_dir: str | None = None,
) -> AgentState:
    """对话型 Agent 需要自主调用工具，统一使用 BYPASS 权限模式。

    AgentScope 默认 DEFAULT 模式会把工具调用挂起等待人工确认，
    对话接口无人值守，若不放开会长期停在“等待授权”状态。
    BYPASS 比 ACCEPT_EDITS 更宽松，同时把 Memory 目录加入可写工作目录
    白名单，保证 Write / Edit 写记忆文件不会被拒绝。
    """
    if state is None:
        state = AgentState(
            permission_context=PermissionContext(mode=PermissionMode.BYPASS)
        )
    else:
        state.permission_context.mode = PermissionMode.BYPASS
    if memory_dir:
        state.permission_context.working_directories[memory_dir] = (
            AdditionalWorkingDirectory(path=memory_dir, source="agent-memory")
        )
    return state


def _build_agent(
    state: AgentState | None,
    workspace_path: str | None,
    model_config: ModelConfig | None = None,
    agent_profile: AgentProfile | None = None,
    toolkit: Toolkit | None = None,
) -> Agent:
    """组装 Agent：会话状态 + 所选模型 + 工作区 / Skill / MCP 能力。"""
    _log_model(model_config)
    _log_agent(agent_profile, model_config)
    if agent_profile and agent_profile.system_prompt.strip():
        prompt = agent_profile.system_prompt.strip()
    else:
        prompt = SYSTEM_PROMPT
    if agent_profile:
        prompt += (
            f"\n【当前智能体（以此为准）】你正在以「{agent_profile.name}」的身份工作，"
            f"已加载 {len(agent_profile.skill_dirs)} 个 Skill、"
            f"{len(agent_profile.mcp_configs)} 个 MCP。"
            "需要读取 Skill 时使用 Skill 查看工具；MCP 提供的工具可直接调用。"
        )
    if workspace_path:
        prompt += (
            f"\n当前已绑定项目工作空间：{workspace_path}"
            "\n需要查看文件或执行命令时，请使用 Read / Write / Edit / Bash / Glob / Grep 工具，"
            "普通文件路径使用工作空间内的相对路径；写 Memory 记忆文件时使用绝对路径。"
        )
    # 模型信息放在最后，避免对话历史里旧的“当前模型”说法覆盖本次配置
    if model_config:
        prompt += (
            f"\n【当前模型信息（以此为准）】你当前由 {model_config.name} 驱动"
            f"（模型代码 {model_config.model_code}，接口类型 {model_config.provider}）。"
            "\n用户询问你使用什么模型时，直接按本节信息回答；"
            "历史对话中关于模型的描述可能是旧配置，若与本条冲突，一律以本条为准并主动说明已切换。"
        )
    else:
        prompt += (
            f"\n【当前模型信息（以此为准）】你当前由 {settings.ai_chat_model} 驱动"
            "（接口类型 dashscope）。用户询问时按此回答，历史中的旧说法以本条为准。"
        )
    if toolkit is None:
        toolkit = build_toolkit(
            workspace_path, agent_profile.skill_dirs if agent_profile else None
        )
    # 长期记忆：workdir 用智能体自己的工作目录（创建时生成并落库），
    # 同一智能体跨会话得到同一路径，Memory/ 与 MEMORY.md 由此稳定复用
    memory_dir: str | None = None
    middlewares = []
    if agent_profile and agent_profile.agent_workspace:
        memory_dir = str(_ensure_memory_layout(agent_profile.agent_workspace))
        middlewares.append(
            AgenticMemoryMiddleware(workdir=agent_profile.agent_workspace)
        )
        prompt += MEMORY_PROMPT
    return Agent(
        name="AIQE助手",
        system_prompt=prompt,
        model=build_model_client(model_config),
        toolkit=toolkit,
        middlewares=middlewares or None,
        state=_with_autonomous_permission(state, memory_dir),
    )


def _is_stale_tool_state(exc: Exception) -> bool:
    """识别 AgentScope 的「会话里残留未完成工具调用」异常。"""
    text = str(exc)
    return "is waiting for" in text and "tool call" in text


def _failure_message(exc: Exception) -> str:
    """把流式异常转成前端可读的中文提示。"""
    if isinstance(exc, StreamIdleTimeout):
        return f"响应超时：{exc}，已结束本轮对话"
    return f"模型调用失败：{exc}"


def _clear_state(session_id: str | None) -> None:
    """删除损坏的会话状态文件，下次从空上下文开始。"""
    if not session_id:
        return
    try:
        _session_path(session_id).unlink(missing_ok=True)
    except Exception:
        logger.warning("会话状态清理失败：%s", session_id)


class StreamIdleTimeout(Exception):
    """流式对话长时间没有收到任何事件时抛出，用于兜底卡死场景。"""


def _iter_event_sse(event) -> tuple[str, str] | None:
    """把单个 AgentScope 事件翻译成 SSE 文本，返回 (类型, SSE 文本)。

    只下发两类业务事件：``delta`` 正文增量与 ``status`` 阶段提示；
    思考正文、工具参数与工具输出不下发，避免把大段中间过程塞给前端。
    """
    if event.type == EventType.TEXT_BLOCK_DELTA and event.delta:
        return "delta", _sse("delta", {"delta": event.delta})
    if event.type == EventType.THINKING_BLOCK_START:
        return "status", _sse("status", {"phase": "thinking", "text": "正在思考…"})
    if event.type == EventType.TOOL_CALL_START:
        name = event.tool_call_name
        return "status", _sse(
            "status", {"phase": "tool", "tool": name, "text": f"准备调用工具 {name}"}
        )
    if event.type == EventType.TOOL_RESULT_START:
        name = event.tool_call_name
        return "status", _sse(
            "status", {"phase": "tool", "tool": name, "text": f"正在执行工具 {name}"}
        )
    return None


async def _iter_sse(agent: Agent, message: str) -> AsyncIterator[tuple[str, str]]:
    """把 Agent 的事件流翻译成 SSE 文本，并附带心跳与空闲超时。

    事件由后台任务推进，消费端按 ``HEARTBEAT_INTERVAL`` 等待队列：
    没有事件时补一条 SSE 注释帧保活，连续空闲超过 ``IDLE_TIMEOUT``
    视为卡死并抛出 ``StreamIdleTimeout``，避免前端永远停在「思考中」。
    空闲上限大于 Bash 工具的 10 分钟上限，长命令执行期间不会被误杀。
    """
    queue: asyncio.Queue[tuple[str, object]] = asyncio.Queue()

    async def pump() -> None:
        try:
            async for event in agent.reply_stream(
                UserMsg(name="user", content=message)
            ):
                queue.put_nowait(("event", event))
        except Exception as exc:  # 原样交给消费端，保持既有异常处理逻辑
            queue.put_nowait(("error", exc))
        finally:
            queue.put_nowait(("end", None))

    task = asyncio.create_task(pump())
    idle = 0.0
    try:
        while True:
            try:
                kind, payload = await asyncio.wait_for(
                    queue.get(), timeout=HEARTBEAT_INTERVAL
                )
            except asyncio.TimeoutError:
                idle += HEARTBEAT_INTERVAL
                if idle >= IDLE_TIMEOUT:
                    raise StreamIdleTimeout(
                        f"连续 {int(IDLE_TIMEOUT)} 秒没有任何输出"
                    ) from None
                # SSE 注释帧只用于保活，前端按 \n\n 切块时会自动忽略
                yield "ping", ": ping\n\n"
                continue
            idle = 0.0
            if kind == "end":
                return
            if kind == "error":
                raise payload  # type: ignore[misc]
            translated = _iter_event_sse(payload)
            if translated:
                yield translated
    finally:
        task.cancel()


async def chat_once(
    message: str,
    session_id: str | None = None,
    workspace_path: str | None = None,
    model_config: ModelConfig | None = None,
    agent_profile: AgentProfile | None = None,
) -> str:
    """把用户一句话交给 Agent 跑一轮，返回纯文本回复并保存会话状态。"""
    async with _session_guard(session_id):
        workspace = resolve_workspace(session_id, workspace_path)
        async with _open_mcp_clients(
            agent_profile.mcp_configs if agent_profile else ()
        ) as mcp_clients:
            toolkit = build_toolkit(
                workspace,
                agent_profile.skill_dirs if agent_profile else None,
                mcp_clients,
            )
            agent = _build_agent(
                load_state(session_id), workspace, model_config, agent_profile, toolkit
            )
            try:
                reply = await agent.reply(UserMsg(name="user", content=message))
            except AppError:
                raise
            except Exception as exc:
                if not session_id or not _is_stale_tool_state(exc):
                    logger.exception("Agent 调用失败")
                    raise AppError(502, f"模型调用失败：{exc}") from exc
                # 上一轮留下了未完成的工具调用，清空该会话状态后重试一次
                logger.warning("会话 %s 残留未完成的工具调用，已重置会话", session_id)
                _clear_state(session_id)
                agent = _build_agent(
                    None, workspace, model_config, agent_profile, toolkit
                )
                try:
                    reply = await agent.reply(UserMsg(name="user", content=message))
                except Exception as retry_exc:
                    logger.exception("Agent 调用失败（重置会话后重试）")
                    raise AppError(502, f"模型调用失败：{retry_exc}") from retry_exc
            _safe_save(session_id, agent)

    text = (reply.get_text_content() or "").strip()
    if not text:
        raise AppError(502, "模型没有返回有效内容，请稍后重试")
    return text


def _sse(event: str, data: dict) -> str:
    """拼装一条 SSE 事件（event + JSON data）。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _safe_save(session_id: str | None, agent: Agent) -> None:
    """保存状态失败不应影响回复本身，仅记录日志。"""
    try:
        save_state(session_id, agent.state)
    except Exception:
        logger.exception("会话状态保存失败：%s", session_id)


async def chat_stream(
    message: str,
    session_id: str | None = None,
    workspace_path: str | None = None,
    model_config: ModelConfig | None = None,
    agent_profile: AgentProfile | None = None,
) -> AsyncIterator[str]:
    """流式对话：把 Agent 的事件逐条翻译成 SSE 下发。

    响应一旦开始就无法再改回 JSON 错误结构，因此模型异常以 ``event: error``
    事件下发，由前端提示；正常或异常结束都会保存会话状态并追加 ``event: done``。
    过程中同步下发 ``event: status``（思考、工具调用）阶段提示，并周期性发送
    SSE 注释帧保活；连续空闲超过 ``IDLE_TIMEOUT`` 视为卡死，直接以 ``error`` 结束。
    """
    async with _session_guard(session_id):
        workspace = resolve_workspace(session_id, workspace_path)
        async with _open_mcp_clients(
            agent_profile.mcp_configs if agent_profile else ()
        ) as mcp_clients:
            toolkit = build_toolkit(
                workspace,
                agent_profile.skill_dirs if agent_profile else None,
                mcp_clients,
            )
            agent = _build_agent(
                load_state(session_id), workspace, model_config, agent_profile, toolkit
            )
            has_text = False
            failed = False
            try:
                async for kind, piece in _iter_sse(agent, message):
                    if kind == "delta":
                        has_text = True
                    yield piece
            except Exception as exc:
                if has_text or not session_id or not _is_stale_tool_state(exc):
                    logger.exception("Agent 流式调用失败")
                    failed = True
                    yield _sse("error", {"message": _failure_message(exc)})
                else:
                    # 上一轮留下未完成的工具调用：重置会话后重试一次
                    logger.warning("会话 %s 残留未完成的工具调用，已重置会话", session_id)
                    _clear_state(session_id)
                    agent = _build_agent(
                        None, workspace, model_config, agent_profile, toolkit
                    )
                    try:
                        async for kind, piece in _iter_sse(agent, message):
                            if kind == "delta":
                                has_text = True
                            yield piece
                        _safe_save(session_id, agent)
                    except Exception as retry_exc:
                        logger.exception("Agent 流式调用失败（重置会话后重试）")
                        failed = True
                        yield _sse("error", {"message": _failure_message(retry_exc)})
            else:
                _safe_save(session_id, agent)
            if not has_text and not failed:
                # 模型只输出思考过程或接口返回空内容时，给出可定位的提示
                yield _sse(
                    "error",
                    {"message": "模型未返回文本内容（可能只输出了思考过程或接口异常），请重试或更换模型"},
                )
            yield _sse("done", {})
