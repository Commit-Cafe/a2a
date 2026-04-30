# -*- coding: utf-8 -*-
"""
Skill Loader - 加载和管理 Agent Skills
支持从 Matt Pocock 的 skills 目录加载技能
"""

import os
import re
import logging
from typing import Dict, List, Optional

logger = logging.getLogger("skill-loader")

# Skills 目录路径
SKILLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".zcode-Dproject", ".agents", "skills"))


class SkillLoader:
    """Skills 加载器 - 支持索引构建和按需加载"""

    def __init__(self, skills_dir: str = SKILLS_DIR):
        self.skills_dir = skills_dir
        self._skills_cache: Dict[str, str] = {}
        self._skills_index: Dict[str, Dict[str, str]] = {}
        self._load_skills_index()

    def _load_skills_index(self):
        """加载所有 skills 的索引（仅 name + description）"""
        if not os.path.exists(self.skills_dir):
            logger.warning(f"Skills directory not found: {self.skills_dir}")
            return

        for skill_name in os.listdir(self.skills_dir):
            skill_path = os.path.join(self.skills_dir, skill_name, "SKILL.md")
            if os.path.exists(skill_path):
                try:
                    with open(skill_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        frontmatter = self._extract_frontmatter(content)
                        if frontmatter:
                            self._skills_index[skill_name] = frontmatter
                            logger.debug(f"Loaded skill index: {skill_name}")
                except Exception as e:
                    logger.error(f"Failed to load skill {skill_name}: {e}")

    def _extract_frontmatter(self, content: str) -> Optional[Dict[str, str]]:
        """从 Markdown 中提取 YAML frontmatter"""
        match = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL | re.MULTILINE)
        if not match:
            return None

        frontmatter_text = match.group(1)
        frontmatter = {}

        # 简单解析 YAML（仅支持 key: value 格式）
        for line in frontmatter_text.split('\n'):
            line = line.strip()
            if ':' in line:
                key, value = line.split(':', 1)
                frontmatter[key.strip()] = value.strip()

        return frontmatter

    def build_skills_index_prompt(self) -> str:
        """构建 skills 索引提示（用于 System Prompt）"""
        if not self._skills_index:
            return ""

        lines = [
            "# Available Skills",
            "",
            "You have access to the following specialized skills for software development and collaboration.",
            "When a user's request matches a skill's description, you can use that skill by outputting:",
            "",
            "<use_skill>skill-name</use_skill>",
            "",
            "The full skill workflow will be loaded for you automatically.",
            "",
            "## Skills Index:",
            ""
        ]

        for skill_name, frontmatter in sorted(self._skills_index.items()):
            name = frontmatter.get('name', skill_name)
            description = frontmatter.get('description', 'No description')
            lines.append(f"- **{name}**: {description}")

        return "\n".join(lines)

    def load_skill(self, skill_name: str) -> Optional[str]:
        """加载完整的 skill 内容"""
        # 检查缓存
        if skill_name in self._skills_cache:
            return self._skills_cache[skill_name]

        # 从文件加载
        skill_path = os.path.join(self.skills_dir, skill_name, "SKILL.md")
        if not os.path.exists(skill_path):
            logger.warning(f"Skill not found: {skill_name}")
            return None

        try:
            with open(skill_path, 'r', encoding='utf-8') as f:
                content = f.read()
                self._skills_cache[skill_name] = content
                logger.info(f"Loaded full skill: {skill_name}")
                return content
        except Exception as e:
            logger.error(f"Failed to load skill {skill_name}: {e}")
            return None

    def get_available_skills(self) -> List[str]:
        """获取所有可用的 skill 名称"""
        return list(self._skills_index.keys())

    def get_skill_description(self, skill_name: str) -> Optional[str]:
        """获取 skill 的描述"""
        frontmatter = self._skills_index.get(skill_name)
        if frontmatter:
            return frontmatter.get('description')
        return None


# 全局单例
_skill_loader = None


def get_skill_loader() -> SkillLoader:
    """获取全局 SkillLoader 实例"""
    global _skill_loader
    if _skill_loader is None:
        _skill_loader = SkillLoader()
    return _skill_loader
