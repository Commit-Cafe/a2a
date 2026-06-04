# -*- coding: utf-8 -*-
"""
Agent 元数据单一数据源 (Single Source of Truth, SSOT)

所有 Agent 相关的元数据、端口、显示名、委派关系、关键词都集中在本模块。
新增/删除/重命名 Agent 只需改本文件，调用方通过 import 使用。

阶段 3 状态：
    - Claude Agent 已移除（用户决策）
    - 3 槽位：GLM / DeepSeek / MiniMax
    - 端口已切换到 11001-11003（opencode-a2a 架构）
    - Bearer Token 通过环境变量注入
"""

import os
from typing import Dict, List, Optional, Tuple

# ────────────────────────────────────────────────────────────────────
#  Agent 基础元数据
# ────────────────────────────────────────────────────────────────────

AGENT_META: Dict[str, Dict[str, str]] = {
    "glm": {
        "display_name": "GLM-5.1",
        "provider": "zhipu",
        "port_a2a": "11001",
        "port_opencode": "4096",
        "role": "中文理解、内容生成、知识问答、生态适配",
        "permission": "Accept Edits",
        "color": "cyan",
        "css_class": "dot-g",
        "avatar_initial": "G",
    },
    "deepseek": {
        "display_name": "DeepSeek",
        "provider": "deepseek",
        "port_a2a": "11002",
        "port_opencode": "4097",
        "role": "代码编写、逻辑推理、数学",
        "permission": "Bypass Permissions",
        "color": "green",
        "css_class": "dot-d",
        "avatar_initial": "D",
    },
    "minimax": {
        "display_name": "MiniMax",
        "provider": "minimax",
        "port_a2a": "11003",
        "port_opencode": "4098",
        # M-8 fix: 与 PROGRAMMING_WORKFLOW_ROLES 一致（架构师/审查由 DeepSeek 担任，
        # minimax 在编程工作流中暂未分配角色）。将 role 改为"创意写作/多语言支持"，与
        # 实际 miniMax-M3 模型（MiniMax M3，创意写作型）能力对位。
        "role": "创意写作、多语言支持、跨语言交流",
        "permission": "Plan Mode",
        "color": "orange",
        "css_class": "dot-m",
        "avatar_initial": "M",
    },
}

# ────────────────────────────────────────────────────────────────────
#  派生元数据（自动从 AGENT_META 生成，不要手动维护）
# ────────────────────────────────────────────────────────────────────

VALID_AGENTS: Tuple[str, ...] = tuple(AGENT_META.keys())

DEFAULT_ENABLED: Dict[str, bool] = {aid: True for aid in AGENT_META}

AGENT_DISPLAY_NAMES: Dict[str, str] = {
    aid: meta["display_name"] for aid, meta in AGENT_META.items()
}

AGENT_ID_KEYWORDS: Tuple[str, ...] = tuple(AGENT_META.keys())

AGENT_CSS_CLASSES: Dict[str, str] = {
    aid: meta["css_class"] for aid, meta in AGENT_META.items()
}

AGENT_COLORS: Dict[str, str] = {
    aid: meta["color"] for aid, meta in AGENT_META.items()
}

AGENT_AVATAR_INITIALS: Dict[str, str] = {
    aid: meta["avatar_initial"] for aid, meta in AGENT_META.items()
}

# ────────────────────────────────────────────────────────────────────
#  委派关系（全连接：任意两 Agent 之间可互相委派）
# ────────────────────────────────────────────────────────────────────

DELEGATION_MAP: Dict[str, List[str]] = {
    aid: [other for other in AGENT_META if other != aid]
    for aid in AGENT_META
}

# 默认协商参与者（按 agent_id 顺序）
COLLAB_DEFAULT_PARTICIPANTS: List[str] = list(AGENT_META.keys())

# ────────────────────────────────────────────────────────────────────
#  编程协作工作流角色映射
#  原设计是 Claude(架构师) + GLM(实现)；阶段 -1 迁移到 DeepSeek(架构师/审查) + GLM(实现)
#  字段含义：analyst=需求分析、architect=架构设计、implementer=代码实现、reviewer=代码审查
# ────────────────────────────────────────────────────────────────────

PROGRAMMING_WORKFLOW_ROLES: Dict[str, str] = {
    "analyst": "glm",
    "architect": "deepseek",
    "implementer": "glm",
    "reviewer": "deepseek",
}


# ────────────────────────────────────────────────────────────────────
#  环境变量辅助
# ────────────────────────────────────────────────────────────────────

def get_env_port(agent_id: str, default: Optional[str] = None) -> str:
    """
    从环境变量读取 Agent 端口（可覆盖 AGENT_META 默认值）。

    环境变量名约定：{AGENT_ID_UPPER}_AGENT_PORT
    例如：GLM_AGENT_PORT=11001
    """
    if default is None:
        default = AGENT_META.get(agent_id, {}).get("port_a2a", "10000")
    return os.getenv(f"{agent_id.upper()}_AGENT_PORT", default)


def get_env_token(agent_id: str) -> Optional[str]:
    """
    从环境变量读取 A2A Bearer Token（阶段 3 使用，阶段 -1 通常为 None）。

    环境变量名约定：{AGENT_ID_UPPER}_A2A_TOKEN
    """
    return os.getenv(f"{agent_id.upper()}_A2A_TOKEN")


def build_auth_header(agent_id: str) -> Dict[str, str]:
    """
    为指定 Agent 构建 HTTP Auth headers（Bearer Token）。
    阶段 -1 通常返回空 dict；阶段 3 全量切换后会返回非空。
    """
    token = get_env_token(agent_id)
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def resolve_agent_url(agent_id: str) -> str:
    """解析 Agent 的 A2A 完整 URL（端口支持环境变量覆盖）。
    
    优先级：
    1. {AGENT_ID_UPPER}_AGENT_URL 环境变量（完整 URL，Docker 场景）
    2. A2A_HOST + 端口组合
    3. 默认 127.0.0.1 + 端口
    """
    # 优先使用完整 URL 环境变量
    full_url = os.getenv(f"{agent_id.upper()}_AGENT_URL")
    if full_url:
        return full_url
    host = os.getenv("A2A_HOST", "127.0.0.1")
    return f"http://{host}:{get_env_port(agent_id)}"


def is_known_agent(agent_id: str) -> bool:
    """检查 agent_id 是否为已知 Agent。"""
    return agent_id in AGENT_META


# ────────────────────────────────────────────────────────────────────
#  Agent 信息导出（供前端 /api/agent-meta 动态渲染使用）
# ────────────────────────────────────────────────────────────────────

def to_meta_payload(enabled_map: Optional[Dict[str, bool]] = None) -> Dict[str, object]:
    """
    生成给前端使用的精简元数据（与 /api/agent-meta 路由的返回结构一致）。

    Args:
        enabled_map: 启用状态映射（可选），缺省视为全部启用。

    Returns:
        {"agents": {agent_id: {display_name, role, color, css_class, avatar_initial, enabled}, ...},
         "default_collab_participants": [...]}
    """
    if enabled_map is None:
        enabled_map = DEFAULT_ENABLED
    return {
        "agents": {
            aid: {
                "display_name": meta["display_name"],
                "role": meta["role"],
                "color": meta["color"],
                "css_class": meta["css_class"],
                "avatar_initial": meta["avatar_initial"],
                "enabled": bool(enabled_map.get(aid, True)),
            }
            for aid, meta in AGENT_META.items()
        },
        "default_collab_participants": list(COLLAB_DEFAULT_PARTICIPANTS),
    }
