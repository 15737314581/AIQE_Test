"""AI 自动化测试计划出入参模型（Pydantic v2）。"""

from pydantic import BaseModel, Field, field_validator

NAME_MAX = 200
DESC_MAX = 5000
SKILLS_MAX = 500
PROMPT_MAX = 8000
# 执行参数默认值，与前端确认框保持一致
DEFAULT_SKILLS_DIR = ".aiqe/skills"
DEFAULT_SYSTEM_PROMPT = (
    "当用户执行的时候 task 类型是 api 则，结合 huace-api-cli 进行执行；\n"
    "当用户执行的时候 task 类型是 web 则，结合 huace-web-cli 进行执行"
)
RECIPIENTS_MAX = 1000
FLOW_MAX = 200
# 计划优先级：高 / 中 / 低；空值表示尚未配置
PRIORITIES = {"", "high", "medium", "low"}
# 执行策略：串行 / 并行；空值表示尚未配置
STRATEGIES = {"", "serial", "parallel"}
# 通知渠道：邮件 / 企业微信 / 飞书，渠道接入后续实现
CHANNELS = {"email", "wecom", "feishu"}


def _check_name(value: str | None) -> str:
    """计划名称必填，长度 1-200。"""
    value = (value or "").strip()
    if not 1 <= len(value) <= NAME_MAX:
        raise ValueError(f"计划名称长度需为 1-{NAME_MAX} 位")
    return value


def _check_description(value: str | None) -> str:
    """说明选填，最长 5000。"""
    value = (value or "").strip()
    if len(value) > DESC_MAX:
        raise ValueError(f"计划说明长度不能超过 {DESC_MAX} 位")
    return value


def _check_flows(value: list[str] | None) -> list[str]:
    """执行范围：按选择顺序去重，忽略空白项。"""
    items: list[str] = []
    for item in value or []:
        flow_id = str(item or "").strip()
        if flow_id and flow_id not in items:
            items.append(flow_id)
    if len(items) > FLOW_MAX:
        raise ValueError(f"单个计划最多选择 {FLOW_MAX} 个编排")
    return items


def _check_priority(value: str | None) -> str:
    """计划优先级仅允许 high / medium / low / 空。"""
    value = (value or "").strip()
    if value not in PRIORITIES:
        raise ValueError("计划优先级仅支持 high、medium 或 low")
    return value


def _check_environment(value: str | None) -> str:
    """执行环境 Key 仅允许英文字母（与测试环境 Key 规则一致）。"""
    value = (value or "").strip()
    if value and not value.isalpha():
        raise ValueError("执行环境标识仅允许英文字母")
    return value


def _check_strategy(value: str | None) -> str:
    """执行策略仅允许 serial / parallel / 空。"""
    value = (value or "").strip()
    if value not in STRATEGIES:
        raise ValueError("执行策略仅支持 serial 或 parallel")
    return value


class NotificationConfig(BaseModel):
    """通知配置：渠道复选 + 接收人（逗号分隔字符串）。"""

    channels: list[str] = Field(default_factory=list, description="通知渠道")
    recipients: str = Field("", description="接收人，多个用逗号分隔")

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, value: list[str] | None) -> list[str]:
        items: list[str] = []
        for item in value or []:
            channel = str(item or "").strip()
            if channel not in CHANNELS:
                raise ValueError(f"不支持的通知渠道：{channel}")
            if channel not in items:
                items.append(channel)
        return items

    @field_validator("recipients")
    @classmethod
    def validate_recipients(cls, value: str | None) -> str:
        text = (value or "").strip()
        if len(text) > RECIPIENTS_MAX:
            raise ValueError(f"通知接收人长度不能超过 {RECIPIENTS_MAX} 位")
        return text


class PlanCreate(BaseModel):
    """新增计划入参：计划 ID 由后端生成，其余字段初始为空。"""

    name: str = Field(..., description="计划名称")
    description: str = Field("", description="计划说明")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)


class PlanUpdate(BaseModel):
    """编辑计划入参：未传的字段保留原值，便于兼容旧调用。"""

    name: str = Field(..., description="计划名称")
    description: str = Field("", description="计划说明")
    priority: str | None = Field(None, description="计划优先级")
    flows: list[str] | None = Field(None, description="选中的编排 ID 列表")
    environment_key: str | None = Field(None, description="执行环境 Key")
    execution_strategy: str | None = Field(None, description="执行策略")
    notification: NotificationConfig | None = Field(None, description="通知配置")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str | None) -> str | None:
        return None if value is None else _check_priority(value)

    @field_validator("flows")
    @classmethod
    def validate_flows(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _check_flows(value)

    @field_validator("environment_key")
    @classmethod
    def validate_environment_key(cls, value: str | None) -> str | None:
        return None if value is None else _check_environment(value)

    @field_validator("execution_strategy")
    @classmethod
    def validate_execution_strategy(cls, value: str | None) -> str | None:
        return None if value is None else _check_strategy(value)


class PlanListItem(BaseModel):
    """计划列表项：编排数量只返回计数，不返回编排内容。"""

    id: str
    dir_name: str
    name: str
    description: str = ""
    priority: str = "medium"
    flow_count: int = 0
    environment_key: str = ""
    execution_strategy: str = ""
    updated_at: str = ""
    # 最近一次执行状态：running / success / failed，空表示尚未执行
    run_status: str = ""
    last_run_id: str = ""


class PlanDetail(PlanListItem):
    """计划详情：编辑页使用，额外返回编排 ID 列表与通知配置。"""

    flows: list[str] = Field(default_factory=list)
    notification: dict = Field(default_factory=dict)


class PlanRunRequest(BaseModel):
    """立即执行入参：skills 目录与系统提示词允许用户覆盖。"""

    skills_dir: str = Field(DEFAULT_SKILLS_DIR, description="执行器 skills 目录")
    system_prompt: str = Field(DEFAULT_SYSTEM_PROMPT, description="执行器系统提示词")

    @field_validator("skills_dir")
    @classmethod
    def validate_skills_dir(cls, value: str | None) -> str:
        text = (value or "").strip() or DEFAULT_SKILLS_DIR
        if len(text) > SKILLS_MAX:
            raise ValueError(f"skills 目录长度不能超过 {SKILLS_MAX} 位")
        return text

    @field_validator("system_prompt")
    @classmethod
    def validate_system_prompt(cls, value: str | None) -> str:
        text = (value or "").strip() or DEFAULT_SYSTEM_PROMPT
        if len(text) > PROMPT_MAX:
            raise ValueError(f"系统提示词长度不能超过 {PROMPT_MAX} 位")
        return text
