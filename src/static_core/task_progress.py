"""Read-only task progress projection for the task ledger."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from static_core.task_engine import StepStatus, TaskRecord, TaskStatus


class TaskProgress(BaseModel):
    """A derived snapshot; it never advances, approves, or persists a task."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: UUID
    status: TaskStatus
    total_steps: int = Field(ge=1)
    completed_steps: int = Field(ge=0)
    pending_steps: int = Field(ge=0)
    awaiting_approval_steps: int = Field(ge=0)
    running_steps: int = Field(ge=0)
    failed_steps: int = Field(ge=0)
    skipped_steps: int = Field(ge=0)
    cancelled_steps: int = Field(ge=0)
    progress_percent: int = Field(ge=0, le=100)
    current_step_id: str | None
    ready_step_ids: list[str]
    blocked_step_ids: list[str]


def build_task_progress(record: TaskRecord) -> TaskProgress:
    """Summarize persisted step states without changing the supplied record."""
    counts = {status: 0 for status in StepStatus}
    by_id = {item.step.step_id: item for item in record.steps}
    ready: list[str] = []
    blocked: list[str] = []
    for item in record.steps:
        counts[item.status] += 1
        if item.status is StepStatus.PENDING:
            dependencies = [by_id.get(step_id) for step_id in item.step.depends_on]
            if all(
                dep is not None and dep.status is StepStatus.COMPLETED for dep in dependencies
            ):
                ready.append(item.step.step_id)
            else:
                blocked.append(item.step.step_id)

    total = len(record.steps)
    completed = counts[StepStatus.COMPLETED]
    active = next(
        (
            item.step.step_id
            for item in record.steps
            if item.status in {StepStatus.RUNNING, StepStatus.AWAITING_APPROVAL}
        ),
        None,
    )
    return TaskProgress(
        task_id=record.task_id,
        status=record.status,
        total_steps=total,
        completed_steps=completed,
        pending_steps=counts[StepStatus.PENDING],
        awaiting_approval_steps=counts[StepStatus.AWAITING_APPROVAL],
        running_steps=counts[StepStatus.RUNNING],
        failed_steps=counts[StepStatus.FAILED],
        skipped_steps=counts[StepStatus.SKIPPED],
        cancelled_steps=counts[StepStatus.CANCELLED],
        progress_percent=(completed * 100) // total,
        current_step_id=active,
        ready_step_ids=ready,
        blocked_step_ids=blocked,
    )
