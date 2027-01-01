import asyncio

import pytest
from pydantic import ValidationError

from static_core.agents import AgentOutput
from static_core.task_engine import (
    StepStatus,
    TaskEngine,
    TaskEngineError,
    TaskPlan,
    TaskStatus,
)


class StubAgent:
    name = "web_research"

    def __init__(self):
        self.calls = []

    async def run(self, request):
        self.calls.append(request)
        return AgentOutput(agent=self.name, status="completed", summary=request.query)


def plan(*, approval=False):
    return TaskPlan(
        title="Research task",
        steps=[
            {
                "step_id": "research",
                "agent": "web_research",
                "query": "STATIC architecture",
                "requires_approval": approval,
            },
            {
                "step_id": "followup",
                "agent": "web_research",
                "query": "STATIC security",
                "depends_on": ["research"],
            },
        ],
    )


def test_plan_rejects_forward_dependencies_and_duplicate_ids():
    with pytest.raises(ValidationError):
        TaskPlan(
            title="Invalid",
            steps=[
                {
                    "step_id": "first",
                    "agent": "web_research",
                    "query": "valid query",
                    "depends_on": ["later"],
                },
                {"step_id": "later", "agent": "web_research", "query": "another query"},
            ],
        )
    with pytest.raises(ValidationError):
        TaskPlan(
            title="Invalid",
            steps=[
                {"step_id": "same", "agent": "web_research", "query": "valid query"},
                {"step_id": "same", "agent": "web_research", "query": "another query"},
            ],
        )


def test_plan_rejects_empty_or_oversized_plans():
    with pytest.raises(ValidationError):
        TaskPlan(title="Empty", steps=[])
    with pytest.raises(ValidationError):
        TaskPlan(
            title="Too many",
            steps=[
                {"step_id": f"s{i}", "agent": "web_research", "query": "valid query"}
                for i in range(13)
            ],
        )


def test_create_rejects_unregistered_agent():
    engine = TaskEngine([])
    with pytest.raises(TaskEngineError, match="Unregistered"):
        engine.create(
            TaskPlan(
                title="Unknown",
                steps=[{"step_id": "x", "agent": "shell", "query": "run command"}],
            )
        )


@pytest.mark.asyncio
async def test_task_runs_steps_in_order_and_records_checkpoints():
    agent = StubAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan())
    result = await engine.run(task.task_id)
    assert result.status is TaskStatus.COMPLETED
    assert result.checkpoint == 2
    assert [call.query for call in agent.calls] == ["STATIC architecture", "STATIC security"]
    assert agent.calls[0].prior_results == []
    assert [item.step_id for item in agent.calls[1].prior_results] == ["research"]
    assert all(step.status is StepStatus.COMPLETED for step in result.steps)


@pytest.mark.asyncio
async def test_task_pauses_at_approval_and_resumes_after_explicit_confirmation():
    agent = StubAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan(approval=True))
    waiting = await engine.run(task.task_id)
    assert waiting.status is TaskStatus.AWAITING_APPROVAL
    assert waiting.steps[0].status is StepStatus.AWAITING_APPROVAL
    assert agent.calls == []

    with pytest.raises(TaskEngineError, match="Explicit confirmation"):
        engine.approve(task.task_id, "research", confirmed=False)

    engine.approve(task.task_id, "research", confirmed=True)
    completed = await engine.run(task.task_id)
    assert completed.status is TaskStatus.COMPLETED
    assert len(agent.calls) == 2


@pytest.mark.asyncio
async def test_failed_step_stops_remaining_plan():
    class FailingAgent(StubAgent):
        async def run(self, request):
            self.calls.append(request)
            raise RuntimeError("private local detail")

    agent = FailingAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan())
    result = await engine.run(task.task_id)
    assert result.status is TaskStatus.FAILED
    assert result.steps[0].error == "Specialist agent failed; internal details were withheld."
    assert result.steps[1].status is StepStatus.PENDING
    assert len(agent.calls) == 1


def test_cancel_marks_pending_steps_skipped_and_terminal():
    engine = TaskEngine([StubAgent()])
    task = engine.create(plan())
    cancelled = engine.cancel(task.task_id)
    assert cancelled.status is TaskStatus.CANCELLED
    assert all(step.status is StepStatus.SKIPPED for step in cancelled.steps)
    with pytest.raises(TaskEngineError, match="cannot run"):
        asyncio.run(engine.run(task.task_id))


def test_task_history_is_bounded_and_returns_copies():
    engine = TaskEngine([StubAgent()], max_tasks=2)
    first = engine.create(plan())
    second = engine.create(plan())
    third = engine.create(plan())
    assert [task.task_id for task in engine.list()] == [third.task_id, second.task_id]
    with pytest.raises(TaskEngineError, match="not found"):
        engine.get(first.task_id)
    snapshot = engine.get(second.task_id)
    snapshot.title = "tampered"
    assert engine.get(second.task_id).title == "Research task"


def test_unknown_task_and_invalid_history_limit_are_rejected():
    from uuid import uuid4

    engine = TaskEngine([StubAgent()])
    with pytest.raises(TaskEngineError, match="not found"):
        engine.get(uuid4())
    with pytest.raises(TaskEngineError, match="limit"):
        engine.list(limit=0)


@pytest.mark.asyncio
async def test_cancelling_in_flight_step_prevents_later_steps():
    started = asyncio.Event()
    release = asyncio.Event()

    class WaitingAgent(StubAgent):
        async def run(self, request):
            self.calls.append(request)
            started.set()
            await release.wait()
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    agent = WaitingAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan())
    running = asyncio.create_task(engine.run(task.task_id))
    await started.wait()
    cancelled = engine.cancel(task.task_id)
    assert cancelled.status is TaskStatus.CANCELLED
    release.set()
    result = await running
    assert result.status is TaskStatus.CANCELLED
    assert result.steps[0].status is StepStatus.CANCELLED
    assert result.steps[1].status is StepStatus.SKIPPED
    assert len(agent.calls) == 1


@pytest.mark.asyncio
async def test_duplicate_concurrent_run_is_rejected():
    started = asyncio.Event()
    release = asyncio.Event()

    class WaitingAgent(StubAgent):
        async def run(self, request):
            started.set()
            await release.wait()
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    engine = TaskEngine([WaitingAgent()])
    task = engine.create(plan())
    running = asyncio.create_task(engine.run(task.task_id))
    await started.wait()
    with pytest.raises(TaskEngineError, match="already running"):
        await engine.run(task.task_id)
    release.set()
    assert (await running).status is TaskStatus.COMPLETED


@pytest.mark.asyncio
async def test_cancelled_agent_exception_does_not_overwrite_task_cancellation():
    started = asyncio.Event()
    release = asyncio.Event()

    class FailingAfterCancelAgent(StubAgent):
        async def run(self, request):
            started.set()
            await release.wait()
            raise RuntimeError("private failure")

    engine = TaskEngine([FailingAfterCancelAgent()])
    task = engine.create(plan())
    running = asyncio.create_task(engine.run(task.task_id))
    await started.wait()
    engine.cancel(task.task_id)
    release.set()
    result = await running
    assert result.status is TaskStatus.CANCELLED
    assert result.steps[0].status is StepStatus.CANCELLED


def test_task_engine_fails_closed_when_persistent_checkpoint_cannot_be_saved():
    from static_core.task_engine import TaskEngineError
    from static_core.task_store import TaskStoreError

    class FailingStore:
        def load(self, *, limit=100):
            return []

        def save(self, record):
            raise TaskStoreError("private disk detail")

        def clear(self):
            return 0

    engine = TaskEngine([StubAgent()], store=FailingStore())
    with pytest.raises(TaskEngineError, match="could not be saved"):
        engine.create(plan())
    assert engine.list() == []


@pytest.mark.asyncio
async def test_dependent_step_receives_only_declared_completed_results():
    from static_core.research import ResearchSource

    class ResearchAgent(StubAgent):
        async def run(self, request):
            self.calls.append(request)
            return AgentOutput(
                agent=self.name,
                status="completed",
                summary="Found a relevant architecture document.",
                sources=[
                    ResearchSource(
                        source_type="web",
                        title="STATIC architecture",
                        uri="https://example.com/static",
                        snippet="The architecture uses a local coordinator.",
                    )
                ],
            )

    class SynthesisAgent:
        name = "research_synthesis"

        def __init__(self):
            self.calls = []

        async def run(self, request):
            self.calls.append(request)
            return AgentOutput(
                agent=self.name,
                status="completed",
                summary="Synthesized dependency evidence.",
                proposal="The design is local-first.",
            )

    research = ResearchAgent()
    synthesis = SynthesisAgent()
    engine = TaskEngine([research, synthesis])
    task = engine.create(
        TaskPlan(
            title="Research and synthesize",
            steps=[
                {
                    "step_id": "research",
                    "agent": "web_research",
                    "query": "STATIC architecture",
                },
                {
                    "step_id": "synthesis",
                    "agent": "research_synthesis",
                    "query": "Summarize the architecture",
                    "depends_on": ["research"],
                },
            ],
        )
    )

    result = await engine.run(task.task_id)
    assert result.status is TaskStatus.COMPLETED
    inherited = synthesis.calls[0].prior_results
    assert len(inherited) == 1
    assert inherited[0].step_id == "research"
    assert inherited[0].summary == "Found a relevant architecture document."
    assert inherited[0].sources[0].uri == "https://example.com/static"
    assert result.steps[1].output.context_step_ids == ["research"]


def test_context_preview_is_read_only_and_requires_completed_dependencies():
    engine = TaskEngine([StubAgent()])
    task = engine.create(plan())
    with pytest.raises(TaskEngineError, match="no completed result"):
        engine.preview_context(task.task_id, "followup")

    preview = engine.preview_context(task.task_id, "research")
    assert preview == []


@pytest.mark.asyncio
async def test_context_preview_returns_bounded_attributed_dependency_results():
    from static_core.research import ResearchSource

    class EvidenceAgent(StubAgent):
        async def run(self, request):
            return AgentOutput(
                agent=self.name,
                status="completed",
                summary="S" * 1500,
                proposal="P" * 1500,
                sources=[
                    ResearchSource(
                        source_type="file",
                        title="T" * 400,
                        uri="local-file://root-1/document.md",
                        snippet="N" * 1000,
                    )
                ],
            )

    agent = EvidenceAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan())
    await engine.run(task.task_id)
    preview = engine.preview_context(task.task_id, "followup")
    assert len(preview) == 1
    assert preview[0].step_id == "research"
    assert len(preview[0].summary) == 1000
    assert len(preview[0].proposal) == 1000
    assert len(preview[0].sources[0].title) == 200
    assert len(preview[0].sources[0].snippet) == 500


def test_task_step_limits_dependency_count():
    with pytest.raises(ValidationError):
        TaskPlan(
            title="Too many dependencies",
            steps=[
                {
                    "step_id": f"source{i}",
                    "agent": "web_research",
                    "query": f"source query {i}",
                }
                for i in range(6)
            ]
            + [
                {
                    "step_id": "synthesis",
                    "agent": "web_research",
                    "query": "synthesis query",
                    "depends_on": [f"source{i}" for i in range(6)],
                }
            ],
        )


@pytest.mark.asyncio
async def test_failed_non_executing_step_can_be_prepared_for_explicit_retry():
    class FlakyAgent(StubAgent):
        def __init__(self):
            super().__init__()
            self.fail_once = True

        async def run(self, request):
            self.calls.append(request)
            if self.fail_once:
                self.fail_once = False
                raise RuntimeError("private failure")
            return AgentOutput(agent=self.name, status="completed", summary=request.query)

    agent = FlakyAgent()
    engine = TaskEngine([agent])
    task = engine.create(plan())
    failed = await engine.run(task.task_id)
    assert failed.status is TaskStatus.FAILED
    assert failed.steps[0].status is StepStatus.FAILED

    with pytest.raises(TaskEngineError, match="Explicit confirmation"):
        engine.retry_failed(task.task_id, "research", confirmed=False)

    prepared = engine.retry_failed(task.task_id, "research", confirmed=True)
    assert prepared.status is TaskStatus.PLANNED
    assert prepared.steps[0].status is StepStatus.PENDING
    assert prepared.steps[0].error is None
    assert prepared.steps[1].status is StepStatus.PENDING
    assert len(agent.calls) == 1  # preparation never runs the specialist

    completed = await engine.run(task.task_id)
    assert completed.status is TaskStatus.COMPLETED
    assert len(agent.calls) == 3


def test_failed_step_retry_rejects_wrong_state_or_unready_dependencies():
    engine = TaskEngine([StubAgent()])
    task = engine.create(plan())
    with pytest.raises(TaskEngineError, match="failed task"):
        engine.retry_failed(task.task_id, "research", confirmed=True)

    task_record = engine._require(task.task_id)
    task_record.status = TaskStatus.FAILED
    task_record.steps[0].status = StepStatus.FAILED
    task_record.steps[1].status = StepStatus.COMPLETED
    with pytest.raises(TaskEngineError, match="Later steps"):
        engine.retry_failed(task.task_id, "research", confirmed=True)
