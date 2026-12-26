import asyncio

from static_core.agents import AgentOutput
from static_core.task_engine import (
    StepStatus,
    TaskEngine,
    TaskPlan,
    TaskRecord,
    TaskStatus,
    TaskStep,
    TaskStepRecord,
)
from static_core.task_store import SQLiteTaskStore


class StubAgent:
    name = "planning"

    async def run(self, request):
        return AgentOutput(
            agent=self.name,
            status="completed",
            summary=request.query,
            proposal="A safe plan.",
        )


def approval_plan():
    return TaskPlan(
        title="Persistent approval",
        steps=[
            {
                "step_id": "plan",
                "agent": "planning",
                "query": "Plan a small task",
                "requires_approval": True,
            }
        ],
    )


def test_task_history_survives_restart_and_approval_checkpoint(tmp_path):
    path = str(tmp_path / "tasks.db")
    first = TaskEngine([StubAgent()], store=SQLiteTaskStore(path))
    created = first.create(approval_plan())
    waiting = asyncio.run(first.run(created.task_id))
    assert waiting.status is TaskStatus.AWAITING_APPROVAL

    second = TaskEngine([StubAgent()], store=SQLiteTaskStore(path))
    recovered = second.get(created.task_id)
    assert recovered.status is TaskStatus.AWAITING_APPROVAL
    assert recovered.steps[0].status is StepStatus.AWAITING_APPROVAL

    second.approve(created.task_id, "plan", confirmed=True)
    completed = asyncio.run(second.run(created.task_id))
    assert completed.status is TaskStatus.COMPLETED

    third = TaskEngine([StubAgent()], store=SQLiteTaskStore(path))
    assert third.get(created.task_id).status is TaskStatus.COMPLETED
    assert third.get(created.task_id).steps[0].output.proposal == "A safe plan."


def test_interrupted_running_task_recovers_to_safe_retryable_checkpoint(tmp_path):
    path = str(tmp_path / "tasks.db")
    store = SQLiteTaskStore(path)
    record = TaskRecord(
        title="Interrupted task",
        status=TaskStatus.RUNNING,
        steps=[
            TaskStepRecord(
                step=TaskStep(
                    step_id="plan",
                    agent="planning",
                    query="Prepare a plan",
                ),
                status=StepStatus.RUNNING,
            )
        ],
    )
    store.save(record)

    recovered_engine = TaskEngine([StubAgent()], store=SQLiteTaskStore(path))
    recovered = recovered_engine.get(record.task_id)
    assert recovered.status is TaskStatus.PLANNED
    assert recovered.steps[0].status is StepStatus.PENDING
    assert "Interrupted by application restart" in recovered.steps[0].error

    completed = asyncio.run(recovered_engine.run(record.task_id))
    assert completed.status is TaskStatus.COMPLETED


def test_task_history_is_bounded_and_can_be_cleared(tmp_path):
    path = str(tmp_path / "tasks.db")
    store = SQLiteTaskStore(path, max_tasks=2)
    engine = TaskEngine([StubAgent()], max_tasks=2, store=store)
    first = engine.create(
        TaskPlan(
            title="First",
            steps=[{"step_id": "a", "agent": "planning", "query": "First task"}],
        )
    )
    second = engine.create(
        TaskPlan(
            title="Second",
            steps=[{"step_id": "b", "agent": "planning", "query": "Second task"}],
        )
    )
    third = engine.create(
        TaskPlan(
            title="Third",
            steps=[{"step_id": "c", "agent": "planning", "query": "Third task"}],
        )
    )
    restarted = TaskEngine([StubAgent()], max_tasks=2, store=SQLiteTaskStore(path, max_tasks=2))
    assert [task.task_id for task in restarted.list()] == [third.task_id, second.task_id]
    assert engine.clear() == 2
    assert SQLiteTaskStore(path).load() == []
    assert first.task_id not in [task.task_id for task in restarted.list()]


def test_task_history_is_not_persisted_without_store(tmp_path):
    engine = TaskEngine([StubAgent()])
    created = engine.create(approval_plan())
    assert engine.get(created.task_id).status is TaskStatus.PLANNED
    assert not (tmp_path / "tasks.db").exists()
