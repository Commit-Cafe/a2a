import logging
from typing import List, Optional

from .models import AgentInfo

logger = logging.getLogger("orchestrator.skill_matcher")


class SkillMatcher:
    def match(
        self,
        required_skills: List[str],
        available_agents: List[AgentInfo],
        top_k: int = 3,
    ) -> List[AgentInfo]:
        if not required_skills or not available_agents:
            return available_agents[:top_k]

        scored = []
        required_lower = [s.lower() for s in required_skills]

        for agent in available_agents:
            if not agent.is_available:
                continue
            score = self._compute_score(required_lower, agent)
            scored.append((agent, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [s[0] for s in scored[:top_k]]

    def _compute_score(self, required_skills: List[str], agent: AgentInfo) -> float:
        score = 0.0
        agent_tags_lower = [t.lower() for t in agent.tags]

        for skill in required_skills:
            if skill in agent_tags_lower:
                score += 2.0
                continue

            for s in agent.skills:
                skill_tags_lower = [t.lower() for t in s.tags]
                if skill in skill_tags_lower:
                    score += 1.5
                    break
            else:
                if self._fuzzy_match(skill, agent_tags_lower):
                    score += 0.5

        return score

    def _fuzzy_match(self, skill: str, tags: List[str]) -> bool:
        skill_lower = skill.lower()
        for tag in tags:
            if skill_lower in tag or tag in skill_lower:
                return True
        return False

    def find_best_agent(
        self,
        required_skills: List[str],
        available_agents: List[AgentInfo],
        preferred: Optional[str] = None,
    ) -> Optional[AgentInfo]:
        if preferred:
            for a in available_agents:
                if a.agent_id == preferred and a.is_available:
                    return a

        matches = self.match(required_skills, available_agents, top_k=1)
        return matches[0] if matches else None
