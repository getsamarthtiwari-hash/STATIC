from static_core.task_engine import StepStatus, TaskEngine, TaskPlan, TaskStatus
from static_core.task_progress import build_task_progress


class Agent:
    name = "planning"

    async def run(self, request):
        raise AssertionError("progress projection must not run agents")


def make_record(plan):
    return TaskEngine([Agent()]).create(plan)


def test_progress_marks_dependency_ready_and_blocked_without_mutating_record():
    record = make_record(
        TaskPlan(
            title="Dependency progress",
            steps=[
                {"step_id": "first", "agent": "planning", "query": "First step"},
                {
                    "step_id": "second",
                    "agent": "planning",
                    "query": "Second step",
                    "depends_on": ["first"],
                },
            ],
        )
    )
    before = record.model_dump(mode="json")
    progress = build_task_progress(record)
    assert progress.status is TaskStatus.PLANNED
    assert progress.total_steps == 2
    assert progress.progress_percent == 0
    assert progress.ready_step_ids == ["first"]
    assert progress.blocked_step_ids == ["second"]
    assert progress.current_step_id is None
    assert record.model_dump(mode="json") == before


def test_progress_reports_approval_checkpoint_and_completed_steps():
    record = make_record(
        TaskPlan(
            title="Approval checkpoint",
            steps=[
                {"step_id": "first", "agent": "planning", "query": "First step"},
                {
                    "step_id": "second",
                    "agent": "planning",
                    "query": "Second step",
                    "requires_approval": True,
                },
            ],
        )
    )
    record.steps[0].status = StepStatus.COMPLETED
    record.steps[1].status = StepStatus.AWAITING_APPROVAL
    record.status = TaskStatus.AWAITING_APPROVAL
    progress = build_task_progress(record)
    assert progress.completed_steps == 1
    assert progress.progress_percent == 50
    assert progress.awaiting_approval_steps == 1
    assert progress.current_step_id == "second"
    assert progress.ready_step_ids == []
    assert progress.blocked_step_ids == []


def test_progress_counts_terminal_failures_and_cancellations():
    record = make_record(
        TaskPlan(
            title="Terminal states",
            steps=[
                {"step_id": "failed", "agent": "planning", "query": "Failed step"},
                {"step_id": "cancelled", "agent": "planning", "query": "Cancelled step"},
            ],
        )
    )
    record.steps[0].status = StepStatus.FAILED
    record.steps[1].status = StepStatus.CANCELLED
    record.status = TaskStatus.CANCELLED
    progress = build_task_progress(record)
    assert progress.failed_steps == 1
    assert progress.cancelled_steps == 1
    assert progress.progress_percent == 0
