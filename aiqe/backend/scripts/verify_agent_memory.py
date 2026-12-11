"""最小验证脚本：Agent 跨实例长期记忆（Memory/ + MEMORY.md）。

流程：
1. 在临时目录创建两个互相独立的 Agent 工作空间 A / B；
2. 让 A 记住「用户住在长沙，喜欢简洁的中文回答」；
3. 丢弃 A 的 Agent 实例，用同一工作空间重建全新实例并提问；
4. 校验新实例能从 Memory 文件召回信息；
5. 用工作空间 B 问同样的问题，校验不同 Agent 记忆隔离。

运行：cd aiqe/backend && .venv/bin/python scripts/verify_agent_memory.py
"""

import asyncio
import shutil
import sys
import tempfile
from pathlib import Path

# 直接以 scripts/xxx.py 运行时，把 backend 目录加入模块搜索路径
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.modules.agent.models import AgentConfig
from app.modules.agent.service import agent_workspace_dir
from app.modules.chat import service as chat_service
from app.modules.model.models import AiModel
from app.modules.model.service import get_default_model


def load_model_config() -> chat_service.ModelConfig:
    """取模型中心的默认模型（为空时取第一条）。"""
    with SessionLocal() as db:
        row = get_default_model(db) or db.scalar(select(AiModel).order_by(AiModel.id))
    if row is None:
        raise SystemExit("模型中心为空，无法验证；请先在「模型中心」配置模型")
    return chat_service.ModelConfig(
        id=row.id,
        name=row.name,
        provider=row.provider,
        model_code=row.model_code,
        base_url=row.base_url,
        api_key=row.api_key,
    )


def make_profile(workspace: Path) -> chat_service.AgentProfile:
    """构造与生产一致的最小智能体配置，agent_workspace 即长期记忆 workdir。"""
    return chat_service.AgentProfile(
        id=-1,
        name="长期记忆验证助手",
        project_id=0,
        system_prompt="你是 AIQE 的测试助手，请用简洁的中文回答。",
        skill_dirs=(),
        mcp_configs=(),
        agent_workspace=str(workspace),
    )


async def run_turn(workspace: Path, message: str, model_config) -> str:
    """每次调用 chat_once 都会新建一个 Agent 实例，等价于新会话。"""
    return await chat_service.chat_once(
        message,
        session_id=None,
        workspace_path=str(workspace),
        model_config=model_config,
        agent_profile=make_profile(workspace),
    )


def check_stable_workdir() -> None:
    """确认同一智能体两次解析出的工作目录完全一致（生产路径推导）。"""
    with SessionLocal() as db:
        agent = db.scalar(select(AgentConfig).order_by(AgentConfig.id))
        if agent is None:
            print("（数据库中暂无智能体，跳过真实 Agent 路径稳定性检查）")
            return
        first = agent_workspace_dir(db, agent)
        second = agent_workspace_dir(db, agent)
    if first is None:
        print("（真实智能体工作目录不可用，跳过路径稳定性检查）")
        return
    print(f"真实智能体 id={agent.id} 的 Memory workdir：{first / 'Memory'}")
    assert first == second, "同一 agent_id 两次解析出的 workdir 不一致"
    print("路径稳定性检查通过：同一 agent_id 得到相同 workdir")


async def main() -> int:
    model_config = load_model_config()
    base = Path(tempfile.mkdtemp(prefix="aiqe-agent-memory-"))
    agent_a = base / "agent_a"
    agent_b = base / "agent_b"
    agent_a.mkdir(parents=True)
    agent_b.mkdir(parents=True)
    print(f"验证目录：{base}")
    print(f"模型：{model_config.name}（{model_config.provider}/{model_config.model_code}）")
    check_stable_workdir()

    try:
        print("\n[1] 第一次对话：让 Agent A 记住信息")
        reply = await run_turn(
            agent_a,
            "请记住：用户住在长沙，喜欢简洁的中文回答。"
            "这条信息以后还会用到，请按长期记忆约定写入 Memory。",
            model_config,
        )
        print("A 回复：", reply)

        memory_dir = agent_a / "Memory"
        memory_md = memory_dir / "MEMORY.md"
        md_files = sorted(memory_dir.glob("*.md")) if memory_dir.is_dir() else []
        print(f"\n[2] Memory 目录：{memory_dir}")
        print("文件：", [path.name for path in md_files])
        for path in md_files:
            print(f"--- {path.name} ---")
            print(path.read_text(encoding="utf-8") or "<空>")
        assert memory_md.exists(), "未生成 Memory/MEMORY.md"
        assert any(path.name != "MEMORY.md" for path in md_files), "未生成记忆 .md 文件"

        print("\n[3] 丢弃 Agent A 实例，用同一工作空间重建全新实例并提问")
        recall = await run_turn(agent_a, "你还记得我住哪、喜欢什么回答风格吗？", model_config)
        print("新实例回复：", recall)
        assert "长沙" in recall, "新实例未能召回居住地"
        assert "简洁" in recall or "精简" in recall, "新实例未能召回回答风格"

        print("\n[4] 用另一个 Agent 工作空间 B 提问，验证记忆隔离")
        other = await run_turn(agent_b, "你还记得我住哪、喜欢什么回答风格吗？", model_config)
        print("B 回复：", other)
        assert "长沙" not in other, "不同 Agent 的记忆发生串扰"

        print("\n验证通过：跨实例召回成功，且不同 Agent 的 Memory 目录相互隔离。")
        return 0
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
