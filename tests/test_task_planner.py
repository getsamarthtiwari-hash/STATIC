import pytest

from static_core.providers.base import ChatResult
from static_core.task_planner import TaskPlanner, TaskPlannerError


class FakeCoordinator:
    def __init__(self, content):
        self.content = content
        self.messages = []

    async def chat(self, messages):
        self.messages.extend(messages)
        return ChatResult(content=self.content, model="local-test", provider="ollama")


@pytest.mark.asyncio
async def test_task_planner_returns_validated_plan_without_executing():
    coordinator = FakeCoordinator(
        '{"title":"Research STATIC","steps":[{"step_id":"plan","agent":"planning",'
        '"query":"Outline the STATIC agent architecture","depends_on":[]}]}' 
    )
    planner = TaskPlanner(coordinator)
    plan = await planner.propose(
        "Plan the next STATIC milestone",
        available_agents=["planning", "coding"],
    )
    assert plan.title == "Research STATIC"
    assert plan.steps[0].agent == "planning"
    assert len(coordinator.messages) == 1
    assert "untrusted data" in coordinator.messages[0].content


@pytest.mark.asyncio
async def test_task_planner_rejects_invalid_json_and_unknown_agents():
    invalid = TaskPlanner(FakeCoordinator("not json"))
    with pytest.raises(TaskPlannerError, match="valid bounded"):
        await invalid.propose("Create a plan", available_agents=["planning"])

    unknown = TaskPlanner(
        FakeCoordinator(
            '{"title":"Unsafe","steps":[{"step_id":"x","agent":"shell",'
            '"query":"Run a command"}]}'
        )
    )
    with pytest.raises(TaskPlannerError, match="unavailable specialist"):
        await unknown.propose("Create a plan", available_agents=["planning"])


@pytest.mark.asyncio
async def test_task_planner_rejects_invalid_dependencies_and_empty_directory():
    planner = TaskPlanner(
        FakeCoordinator(
            '{"title":"Invalid","steps":[{"step_id":"first","agent":"planning",'
            '"query":"Do work","depends_on":["later"]},{"step_id":"later",'
            '"agent":"planning","query":"More work"}]}'
        )
    )
    with pytest.raises(TaskPlannerError, match="valid bounded"):
        await planner.propose("Create a plan", available_agents=["planning"])
    with pytest.raises(TaskPlannerError, match="No specialist agents"):
        await planner.propose("Create a plan", available_agents=[])
