import asyncio

import pytest

from static_core.agents import AgentManager, AgentOutput
from static_core.research import ResearchQuery


class FakeAgent:
    name = "web_research"

    async def run(self, request: ResearchQuery) -> AgentOutput:
        return AgentOutput(agent=self.name, status="completed", summary=request.query)


class SlowAgent:
    name = "file_search"

    async def run(self, request: ResearchQuery) -> AgentOutput:
        await asyncio.sleep(0.1)
        return AgentOutput(agent=self.name, status="completed", summary="late")


@pytest.mark.asyncio
async def test_agent_manager_runs_only_requested_enabled_agents():
    manager = AgentManager([FakeAgent(), SlowAgent()], timeout_seconds=1)
    outputs = await manager.run(ResearchQuery(query="STATIC", include_files=False))
    assert [output.agent for output in outputs] == ["web_research"]


@pytest.mark.asyncio
async def test_agent_manager_applies_timeout():
    manager = AgentManager([SlowAgent()], timeout_seconds=0.01)
    outputs = await manager.run(ResearchQuery(query="STATIC", include_web=False))
    assert outputs[0].status == "timed_out"


@pytest.mark.asyncio
async def test_agent_manager_reports_disabled_requested_agent():
    manager = AgentManager([FakeAgent()])
    outputs = await manager.run(ResearchQuery(query="STATIC", include_web=False))
    assert outputs[0].agent == "file_search"
    assert outputs[0].status == "disabled"
