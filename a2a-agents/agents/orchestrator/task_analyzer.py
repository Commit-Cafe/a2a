import json
import logging
import os
import uuid
from typing import List, Optional

import httpx

from .models import AgentInfo, TaskPlan, SubTask
from .prompts import TASK_ANALYSIS_PROMPT, AGENT_DESCRIPTION_TEMPLATE, SKILL_TEMPLATE
from .skill_matcher import SkillMatcher

logger = logging.getLogger("orchestrator.task_analyzer")


class TaskAnalyzer:
    def __init__(self):
        self._skill_matcher = SkillMatcher()
        self._llm_providers = []
        self._init_llm_providers()

    def _init_llm_providers(self):
        # 阶段 -1: 移除 Claude provider（用户决策 Claude 移除）
        deepseek_key = os.getenv("DEEPSEEK_API_KEY", "")
        deepseek_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
        deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        if deepseek_key:
            self._llm_providers.append({
                "type": "deepseek", "api_key": deepseek_key,
                "base_url": deepseek_url, "model": deepseek_model,
            })

        glm_key = os.getenv("GLM_API_KEY", "")
        glm_url = os.getenv("GLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4").rstrip("/")
        glm_model = os.getenv("GLM_MODEL", "glm-5.1")
        if glm_key:
            self._llm_providers.append({
                "type": "glm", "api_key": glm_key,
                "base_url": glm_url, "model": glm_model,
            })

        minimax_key = os.getenv("MINIMAX_API_KEY", "")
        minimax_url = os.getenv("MINIMAX_BASE_URL", "https://api.minimax.chat/v1").rstrip("/")
        minimax_model = os.getenv("MINIMAX_MODEL", "MiniMax-M3")
        if minimax_key:
            self._llm_providers.append({
                "type": "minimax", "api_key": minimax_key,
                "base_url": minimax_url, "model": minimax_model,
            })

    async def analyze(
        self,
        user_message: str,
        available_agents: List[AgentInfo],
    ) -> TaskPlan:
        if not available_agents:
            return self._fallback_plan(user_message, available_agents)

        prompt = self._build_prompt(user_message, available_agents)

        try:
            raw = await self._call_llm(prompt)
            plan = self._parse_response(raw, user_message, available_agents)
            return plan
        except Exception as e:
            logger.error(f"Task analysis failed: {e}")
            return self._fallback_plan(user_message, available_agents)

    def _build_prompt(self, user_message: str, agents: List[AgentInfo]) -> str:
        agent_descriptions = []
        agent_ids = []
        for a in agents:
            skills_text = "\n".join(
                SKILL_TEMPLATE.format(name=s.name, description=s.description)
                for s in a.skills
            )
            agent_descriptions.append(
                AGENT_DESCRIPTION_TEMPLATE.format(
                    name=a.name,
                    agent_id=a.agent_id,
                    description=a.description,
                    tags=", ".join(a.tags),
                    skills=skills_text,
                )
            )
            agent_ids.append(a.agent_id)

        return TASK_ANALYSIS_PROMPT.format(
            agent_descriptions="\n\n".join(agent_descriptions),
            agent_ids=", ".join(agent_ids),
            user_message=user_message,
        )

    async def _call_llm(self, prompt: str) -> str:
        last_error = None
        for provider in self._llm_providers:
            try:
                result = await self._call_provider(provider, prompt)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"LLM provider {provider['type']} failed: {e}")
                last_error = e
        if last_error:
            raise last_error
        return ""

    async def _call_provider(self, provider: dict, prompt: str) -> str:
        p_type = provider["type"]
        api_key = provider["api_key"]
        base_url = provider["base_url"]
        model = provider["model"]

        # 阶段 -1: 移除 claude 专用分支（Claude Agent 已移除）
        if p_type in ("deepseek", "glm", "minimax"):
            return await self._call_openai_compat(api_key, base_url, model, prompt)
        return ""

    async def _call_openai_compat(self, api_key: str, base_url: str, model: str, prompt: str) -> str:
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 2048,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"OpenAI-compat API error ({resp.status_code}): {resp.text[:200]}")
            data = resp.json()
            choices = data.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
        return ""

    def _parse_response(
        self, raw: str, user_message: str, agents: List[AgentInfo]
    ) -> TaskPlan:
        json_str = raw
        if "```json" in raw:
            json_str = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            json_str = raw.split("```")[1].split("```")[0].strip()

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"Task analyzer JSON parse failed: {e}, raw: {raw[:200]}")
            raise ValueError(f"JSON parse error: {e}")

        sub_tasks = []
        for i, st in enumerate(data.get("sub_tasks", [])):
            sub_tasks.append(SubTask(
                task_id=f"sub_{i}",
                description=st.get("description", ""),
                assigned_agent=st.get("assigned_agent"),
                depends_on=st.get("depends_on", []),
                priority=st.get("priority", i),
            ))

        suggested = data.get("suggested_agents", [])
        available_ids = [a.agent_id for a in agents]
        suggested = [s for s in suggested if s in available_ids]
        if not suggested and agents:
            suggested = [agents[0].agent_id]

        return TaskPlan(
            plan_id=str(uuid.uuid4())[:8],
            task_type=data.get("task_type", "chat"),
            complexity=data.get("complexity", "simple"),
            user_message=user_message,
            required_skills=data.get("required_skills", []),
            suggested_agents=suggested,
            sub_tasks=sub_tasks,
            execution_strategy=data.get("execution_strategy", "direct"),
            confidence=data.get("confidence", 0.5),
            reasoning=data.get("reasoning", ""),
        )

    def _fallback_plan(self, user_message: str, agents: List[AgentInfo] = None) -> TaskPlan:
        fallback_agent = "deepseek"
        if agents:
            fallback_agent = agents[0].agent_id if agents else "deepseek"
        return TaskPlan(
            plan_id=str(uuid.uuid4())[:8],
            task_type="chat",
            complexity="simple",
            user_message=user_message,
            required_skills=["chat"],
            suggested_agents=[fallback_agent],
            sub_tasks=[],
            execution_strategy="direct",
            confidence=0.3,
            reasoning=f"Fallback: LLM analysis unavailable, defaulting to chat with {fallback_agent}",
        )
