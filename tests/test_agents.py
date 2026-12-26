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


@pytest.mark.asyncio
async def test_planning_agent_returns_a_proposal_without_execution():
    from static_core.agents import AgentRequest, PlanningAgent

    output = await PlanningAgent().run(AgentRequest(query="Plan a safe project migration"))
    assert output.status == "completed"
    assert "proposal" in output.model_dump()
    assert "no work was scheduled or executed" in output.summary


@pytest.mark.asyncio
async def test_coding_agent_uses_coordinator_and_only_returns_a_proposal():
    from static_core.agents import AgentRequest, CodingProposalAgent
    from static_core.providers.base import ChatResult

    class FakeCoordinator:
        def __init__(self):
            self.messages = None

        async def chat(self, messages):
            self.messages = messages
            return ChatResult(content="Suggested code", model="local-test", provider="ollama")

    coordinator = FakeCoordinator()
    output = await CodingProposalAgent(coordinator).run(
        AgentRequest(query="Write a Python function to add two values")
    )
    assert output.proposal == "Suggested code"
    assert "no files were changed" in output.summary
    assert coordinator.messages[0].role == "user"
    assert "Do not claim to have edited files" in coordinator.messages[0].content


@pytest.mark.asyncio
async def test_computer_assistance_never_launches_applications():
    from static_core.agents import AgentRequest, ComputerAssistanceAgent

    class FakeDesktop:
        available_apps = ["notepad", "calculator"]

        def __init__(self):
            self.launches = 0

    desktop = FakeDesktop()
    output = await ComputerAssistanceAgent(desktop).run(
        AgentRequest(query="Please open Notepad")
    )
    assert output.status == "completed"
    assert "preview" in output.proposal
    assert desktop.launches == 0


@pytest.mark.asyncio
async def test_computer_assistance_reports_disabled_desktop():
    from static_core.agents import AgentRequest, ComputerAssistanceAgent

    class DisabledDesktop:
        available_apps = []

    output = await ComputerAssistanceAgent(DisabledDesktop()).run(
        AgentRequest(query="Open an application")
    )
    assert output.status == "completed"
    assert "disabled or unavailable" in output.proposal
