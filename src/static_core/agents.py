"""Bounded specialist-agent orchestration. Agents are read-only data gatherers."""

from __future__ import annotations

import asyncio
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from static_core.research import FileHunter, ResearchQuery, ResearchSource, WebHunter


class AgentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    agent: str
    status: str
    summary: str
    sources: list[ResearchSource] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SpecialistAgent(Protocol):
    name: str

    async def run(self, request: ResearchQuery) -> AgentOutput:
        """Gather bounded evidence; never execute actions."""


class WebResearchAgent:
    name = "web_research"

    def __init__(self, hunter: WebHunter) -> None:
        self._hunter = hunter

    async def run(self, request: ResearchQuery) -> AgentOutput:
        sources = await self._hunter.search(request.query, request.max_results)
        return AgentOutput(
            agent=self.name,
            status="completed",
            summary=f"Found {len(sources)} web source(s).",
            sources=sources,
        )


class FileSearchAgent:
    name = "file_search"

    def __init__(self, hunter: FileHunter) -> None:
        self._hunter = hunter

    async def run(self, request: ResearchQuery) -> AgentOutput:
        sources = await self._hunter.search(request.query, request.max_results)
        return AgentOutput(
            agent=self.name,
            status="completed",
            summary=f"Found {len(sources)} matching local file(s).",
            sources=sources,
        )


class AgentManager:
    """Runs selected specialist agents with hard time and concurrency bounds."""

    def __init__(
        self,
        agents: list[SpecialistAgent],
        *,
        timeout_seconds: float = 15.0,
        max_parallel: int = 2,
    ) -> None:
        self._agents = {agent.name: agent for agent in agents}
        self._timeout = timeout_seconds
        self._semaphore = asyncio.Semaphore(max_parallel)

    @property
    def available_agents(self) -> list[str]:
        return sorted(self._agents)

    async def run(self, request: ResearchQuery) -> list[AgentOutput]:
        selected: list[SpecialistAgent] = []
        unavailable: list[AgentOutput] = []
        if request.include_web:
            if "web_research" in self._agents:
                selected.append(self._agents["web_research"])
            else:
                unavailable.append(
                    AgentOutput(
                        agent="web_research",
                        status="disabled",
                        summary="External web research is disabled in configuration.",
                    )
                )
        if request.include_files:
            if "file_search" in self._agents:
                selected.append(self._agents["file_search"])
            else:
                unavailable.append(
                    AgentOutput(
                        agent="file_search",
                        status="disabled",
                        summary="No local file-search roots are configured.",
                    )
                )

        async def execute(agent: SpecialistAgent) -> AgentOutput:
            async with self._semaphore:
                try:
                    return await asyncio.wait_for(agent.run(request), timeout=self._timeout)
                except TimeoutError:
                    return AgentOutput(
                        agent=agent.name,
                        status="timed_out",
                        summary="Agent exceeded its time budget.",
                        warnings=["Increase no limits automatically; narrow the query and retry."],
                    )
                except Exception:
                    return AgentOutput(
                        agent=agent.name,
                        status="unavailable",
                        summary="Agent could not complete this request.",
                        warnings=[
                            "The internal error was withheld to avoid leaking local details."
                        ],
                    )

        completed = await asyncio.gather(*(execute(agent) for agent in selected))
        return [*completed, *unavailable]
