# -*- coding: utf-8 -*-
"""
历史记录管理模块
支持对话历史的保存、加载、导出
"""

import json
import logging
import os
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger("history-manager")


@dataclass
class Message:
    """消息数据结构"""
    role: str  # user, claude, glm, system
    content: str
    timestamp: str
    agent_name: Optional[str] = None


@dataclass
class Session:
    """会话数据结构"""
    session_id: str
    title: str
    created_at: str
    updated_at: str
    messages: List[Message]
    metadata: Dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class HistoryManager:
    """历史记录管理器"""

    def __init__(self, storage_dir: str = "history"):
        """
        初始化历史记录管理器

        Args:
            storage_dir: 历史记录存储目录
        """
        self.storage_dir = storage_dir
        self._ensure_storage_dir()

    def _ensure_storage_dir(self):
        """确保存储目录存在"""
        if not os.path.exists(self.storage_dir):
            os.makedirs(self.storage_dir)

    def create_session(self, title: str = "新对话") -> Session:
        """
        创建新会话

        Args:
            title: 会话标题

        Returns:
            Session: 新创建的会话
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        return Session(
            session_id=session_id,
            title=title,
            created_at=now,
            updated_at=now,
            messages=[]
        )

    def add_message(
        self,
        session: Session,
        role: str,
        content: str,
        agent_name: Optional[str] = None
    ):
        """
        添加消息到会话

        Args:
            session: 会话对象
            role: 角色（user/claude/glm/system）
            content: 消息内容
            agent_name: Agent 名称
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = Message(
            role=role,
            content=content,
            timestamp=timestamp,
            agent_name=agent_name
        )
        session.messages.append(message)
        session.updated_at = timestamp

    def save_session(self, session: Session):
        """
        保存会话到文件

        Args:
            session: 要保存的会话
        """
        file_path = os.path.join(self.storage_dir, f"{session.session_id}.json")

        # 转换为可序列化的字典
        data = {
            "session_id": session.session_id,
            "title": session.title,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "metadata": session.metadata,
            "messages": [asdict(msg) for msg in session.messages]
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_session(self, session_id: str) -> Optional[Session]:
        """
        从文件加载会话

        Args:
            session_id: 会话 ID

        Returns:
            Session: 加载的会话，如果不存在返回 None
        """
        file_path = os.path.join(self.storage_dir, f"{session_id}.json")

        if not os.path.exists(file_path):
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        messages = [Message(**msg) for msg in data["messages"]]

        return Session(
            session_id=data["session_id"],
            title=data["title"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            messages=messages,
            metadata=data.get("metadata", {})
        )

    def list_sessions(self) -> List[Dict]:
        """
        列出所有会话

        Returns:
            List[Dict]: 会话列表（仅包含元数据）
        """
        sessions = []

        if not os.path.exists(self.storage_dir):
            return sessions

        for filename in os.listdir(self.storage_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(self.storage_dir, filename)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    sessions.append({
                        "session_id": data["session_id"],
                        "title": data["title"],
                        "created_at": data["created_at"],
                        "updated_at": data["updated_at"],
                        "message_count": len(data["messages"])
                    })
                except (json.JSONDecodeError, KeyError, IOError) as e:
                    logger.warning(f"无法读取会话文件 {filename}: {e}")
                    continue

        # 按更新时间倒序排序
        sessions.sort(key=lambda x: x["updated_at"], reverse=True)
        return sessions

    def delete_session(self, session_id: str) -> bool:
        """
        删除会话

        Args:
            session_id: 会话 ID

        Returns:
            bool: 是否删除成功
        """
        import re
        safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', session_id)
        if not safe_id or safe_id != session_id:
            return False
        file_path = os.path.join(self.storage_dir, f"{safe_id}.json")

        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False

    def export_session_markdown(self, session: Session) -> str:
        """
        导出会话为 Markdown 格式

        Args:
            session: 要导出的会话

        Returns:
            str: Markdown 格式的会话内容
        """
        lines = []
        lines.append(f"# {session.title}")
        lines.append(f"\n**创建时间：** {session.created_at}")
        lines.append(f"**更新时间：** {session.updated_at}")
        lines.append(f"**消息数量：** {len(session.messages)}")
        lines.append("\n---\n")

        for msg in session.messages:
            role_emoji = {
                "user": "🧑",
                "claude": "🤖 Claude",
                "glm": "🤖 GLM-5.1",
                "system": "⚙️"
            }.get(msg.role, msg.role)

            lines.append(f"## {role_emoji} ({msg.timestamp})")
            lines.append(f"\n{msg.content}\n")
            lines.append("\n---\n")

        return "\n".join(lines)

    def export_session_json(self, session: Session) -> str:
        """
        导出会话为 JSON 格式

        Args:
            session: 要导出的会话

        Returns:
            str: JSON 格式的会话内容
        """
        data = {
            "session_id": session.session_id,
            "title": session.title,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "metadata": session.metadata,
            "messages": [asdict(msg) for msg in session.messages]
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def search_sessions(self, keyword: str) -> List[Dict]:
        """
        搜索包含关键词的会话

        Args:
            keyword: 搜索关键词

        Returns:
            List[Dict]: 匹配的会话列表
        """
        results = []

        if not os.path.exists(self.storage_dir):
            return results

        for filename in os.listdir(self.storage_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(self.storage_dir, filename)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    # 搜索标题和消息内容
                    if keyword.lower() in data["title"].lower():
                        results.append({
                            "session_id": data["session_id"],
                            "title": data["title"],
                            "created_at": data["created_at"],
                            "match_type": "title"
                        })
                        continue

                    for msg in data["messages"]:
                        if keyword.lower() in msg["content"].lower():
                            results.append({
                                "session_id": data["session_id"],
                                "title": data["title"],
                                "created_at": data["created_at"],
                                "match_type": "content"
                            })
                            break
                except (json.JSONDecodeError, KeyError, IOError) as e:
                    logger.warning(f"无法读取会话文件 {filename}: {e}")
                    continue

        return results
