"""Checkpointed, bounded orchestration for explicitly selected specialist agents.

The task runtime delegates only to registered non-executing specialists.
It never interprets model output as authority or executes operating-system actions.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from static_core.agents import AgentContext, AgentOutput, AgentRequest, SpecialistAgent
from static_core.task_store import TaskStoreError


class TaskStatus(StrEnum):
    PLANNED = "planned"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(StrEnum):
    PENDING = "pending"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class TaskStep(BaseModel):
    """One bounded read-only specialist-agent invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    step_id: str = Field(min_length=1, max_length=48, pattern=r"^[a-zA-Z0-9_-]+$")
    agent: str = Field(min_length=1, max_length=48, pattern=r"^[a-z_]+$")
    query: str = Field(min_length=2, max_length=1000)
    max_results: int = Field(default=5, ge=1, le=10)
    depends_on: list[str] = Field(default_factory=list, max_length=11)
    requires_approval: bool = False

    @model_validator(mode="after")
    def validate_query_and_dependencies(self) -> TaskStep:
        if len(self.query.strip()) < 2:
            raise ValueError("Step query must contain at least two non-space characters.")
        if self.step_id in self.depends_on or len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("Step dependencies must be unique and cannot include itself.")
        return self


class TaskPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str = Field(min_length=1, max_length=120)
    steps: list[TaskStep] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_dag(self) -> TaskPlan:
        seen: set[str] = set()
        for step in self.steps:
            if len(step.depends_on) > 5:
                raise ValueError("A step may depend on at most five earlier steps.")
            if step.step_id in seen:
                raise ValueError("Task step IDs must be unique.")
            if any(dependency not in seen for dependency in step.depends_on):
                raise ValueError("Dependencies must reference earlier steps in this plan.")
            seen.add(step.step_id)
        return self


class TaskStepRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: TaskStep
    status: StepStatus = StepStatus.PENDING
    approved: bool = False
    output: AgentOutput | None = None
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class TaskRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID = Field(default_factory=uuid4)
    title: str
    status: TaskStatus = TaskStatus.PLANNED
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    steps: list[TaskStepRecord]
    checkpoint: int = 0


class TaskEngineError(ValueError):
    """A task request cannot be accepted or advanced."""


class TaskStore(Protocol):
    def load(self, *, limit: int = 100) -> list[TaskRecord]: ...

    def save(self, record: TaskRecord) -> None: ...

    def clear(self) -> int: ...


class TaskEngine:
    """Bounded task ledger with deterministic checkpoints and optional persistence."""

    def __init__(
        self,
        agents: list[SpecialistAgent],
        *,
        max_tasks: int = 100,
        store: TaskStore | None = None,
    ) -> None:
        if max_tasks < 1:
            raise ValueError("max_tasks must be positive.")
        self._agents = {agent.name: agent for agent in agents}
        self._max_tasks = max_tasks
        self._store = store
        self._tasks: dict[UUID, TaskRecord] = {}
        if self._store is not None:
            for record in self._store.load(limit=max_tasks):
                if record.status is TaskStatus.RUNNING:
                    record.status = TaskStatus.PLANNED
                    for step in record.steps:
                        if step.status is StepStatus.RUNNING:
                            step.status = StepStatus.PENDING
                            step.started_at = None
                            step.error = (
                                "Interrupted by application restart; this non-executing "
                                "specialist step is safe to retry."
                            )
                    self._touch(record)
                    self._persist(record)
                self._tasks[record.task_id] = record

    @property
    def available_agents(self) -> list[str]:
        return sorted(self._agents)

    def create(self, plan: TaskPlan) -> TaskRecord:
        missing = sorted({step.agent for step in plan.steps if step.agent not in self._agents})
        if missing:
            raise TaskEngineError(f"Unregistered specialist agent(s): {', '.join(missing)}")
        record = TaskRecord(
            title=plan.title,
            steps=[TaskStepRecord(step=step) for step in plan.steps],
        )
        self._tasks[record.task_id] = record
        while len(self._tasks) > self._max_tasks:
            oldest = next(iter(self._tasks))
            del self._tasks[oldest]
        try:
            self._persist(record)
        except TaskEngineError:
            self._tasks.pop(record.task_id, None)
            raise
        return record.model_copy(deep=True)

    def get(self, task_id: UUID) -> TaskRecord:
        record = self._tasks.get(task_id)
        if record is None:
            raise TaskEngineError(
                "Task was not found or has expired from the bounded task history."
            )
        return record.model_copy(deep=True)

    def preview_context(self, task_id: UUID, step_id: str) -> list[AgentContext]:
        """Return the exact bounded dependency context without running the specialist."""
        record = self._require(task_id)
        step_record = self._step(record, step_id)
        return self._dependency_context(record, step_record.step)

    @staticmethod
    def _dependency_context(record: TaskRecord, step: TaskStep) -> list[AgentContext]:
        """Build context only from the step's explicitly declared completed dependencies."""
        if not step.depends_on:
            return []
        if len(step.depends_on) > 5:
            raise TaskEngineError("A dependent step may receive at most five prior results.")
        by_id = {item.step.step_id: item for item in record.steps}
        context: list[AgentContext] = []
        for dependency_id in step.depends_on:
            dependency = by_id.get(dependency_id)
            if (
                dependency is None
                or dependency.status is not StepStatus.COMPLETED
                or dependency.output is None
            ):
                raise TaskEngineError(
                    f"Dependency '{dependency_id}' has no completed result; "
                    "the dependent step cannot run."
                )
            output = dependency.output
            sources = [
                source.model_copy(
                    update={
                        "title": source.title[:200],
                        "uri": source.uri[:1000],
                        "snippet": source.snippet[:500],
                    }
                )
                for source in output.sources[:2]
            ]
            context.append(
                AgentContext(
                    step_id=dependency.step.step_id,
                    agent=dependency.step.agent,
                    summary=output.summary[:1000],
                    proposal=output.proposal[:1000] if output.proposal else None,
                    sources=sources,
                )
            )
        return context

    def list(self, *, limit: int = 50) -> list[TaskRecord]:
        if not 1 <= limit <= 100:
            raise TaskEngineError("Task history limit must be between 1 and 100.")
        records = [record.model_copy(deep=True) for record in list(self._tasks.values())[-limit:]]
        return records[::-1]

    def approve(self, task_id: UUID, step_id: str, *, confirmed: bool) -> TaskRecord:
        if not confirmed:
            raise TaskEngineError("Explicit confirmation is required to approve this checkpoint.")
        record = self._require(task_id)
        if record.status is not TaskStatus.AWAITING_APPROVAL:
            raise TaskEngineError("Task is not waiting for approval.")
        step_record = self._step(record, step_id)
        if step_record.status is not StepStatus.AWAITING_APPROVAL:
            raise TaskEngineError("Step is not awaiting approval.")
        step_record.approved = True
        step_record.status = StepStatus.PENDING
        record.status = TaskStatus.PLANNED
        self._touch(record)
        self._persist(record)
        return record.model_copy(deep=True)

    async def run(self, task_id: UUID) -> TaskRecord:
        record = self._require(task_id)
        if record.status is TaskStatus.RUNNING:
            raise TaskEngineError("Task is already running.")
        if record.status in {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}:
            raise TaskEngineError(f"Task cannot run from state '{record.status.value}'.")
        record.status = TaskStatus.RUNNING
        self._touch(record)
        self._persist(record)
        for index, step_record in enumerate(record.steps):
            if step_record.status is StepStatus.COMPLETED:
                continue
            if step_record.status in {StepStatus.FAILED, StepStatus.SKIPPED}:
                record.status = TaskStatus.FAILED
                self._touch(record)
                self._persist(record)
                return record.model_copy(deep=True)
            if step_record.step.requires_approval and not step_record.approved:
                step_record.status = StepStatus.AWAITING_APPROVAL
                record.status = TaskStatus.AWAITING_APPROVAL
                record.checkpoint = index
                self._touch(record)
                self._persist(record)
                return record.model_copy(deep=True)
            try:
                prior_results = self._dependency_context(record, step_record.step)
            except TaskEngineError as exc:
                step_record.status = StepStatus.FAILED
                step_record.error = str(exc)
                record.status = TaskStatus.FAILED
                self._touch(record)
                self._persist(record)
                return record.model_copy(deep=True)
            step_record.status = StepStatus.RUNNING
            step_record.started_at = datetime.now(UTC)
            step_record.error = None
            self._touch(record)
            self._persist(record)
            try:
                agent = self._agents[step_record.step.agent]
                request = AgentRequest(
                    query=step_record.step.query,
                    max_results=step_record.step.max_results,
                    prior_results=prior_results,
                )
                output = await agent.run(request)
                if record.status is TaskStatus.CANCELLED:
                    return record.model_copy(deep=True)
                step_record.output = output.model_copy(
                    update={"context_step_ids": [item.step_id for item in prior_results]}
                )
                step_record.status = (
                    StepStatus.COMPLETED if output.status == "completed" else StepStatus.FAILED
                )
                if step_record.status is StepStatus.FAILED:
                    step_record.error = "Specialist agent did not complete successfully."
                    record.status = TaskStatus.FAILED
                    self._touch(record)
                    self._persist(record)
                    return record.model_copy(deep=True)
            except Exception:
                if record.status is TaskStatus.CANCELLED:
                    return record.model_copy(deep=True)
                step_record.status = StepStatus.FAILED
                step_record.error = "Specialist agent failed; internal details were withheld."
                record.status = TaskStatus.FAILED
                self._touch(record)
                self._persist(record)
                return record.model_copy(deep=True)
            step_record.completed_at = datetime.now(UTC)
            record.checkpoint = index + 1
            self._touch(record)
            self._persist(record)
        record.status = TaskStatus.COMPLETED
        self._touch(record)
        self._persist(record)
        return record.model_copy(deep=True)

    def retry_failed(
        self, task_id: UUID, step_id: str, *, confirmed: bool
    ) -> TaskRecord:
        """Reset one failed non-executing specialist step; never starts it."""
        if not confirmed:
            raise TaskEngineError("Explicit confirmation is required to retry a failed step.")
        record = self._require(task_id)
        if record.status is not TaskStatus.FAILED:
            raise TaskEngineError("Only a failed task can be prepared for retry.")
        step_record = self._step(record, step_id)
        if step_record.status is not StepStatus.FAILED:
            raise TaskEngineError("The selected step is not failed.")
        index = next(
            position for position, item in enumerate(record.steps) if item is step_record
        )
        if any(item.status is not StepStatus.COMPLETED for item in record.steps[:index]):
            raise TaskEngineError("Earlier steps must remain completed before retry.")
        if any(item.status is not StepStatus.PENDING for item in record.steps[index + 1 :]):
            raise TaskEngineError("Later steps must remain pending before retry.")
        try:
            self._dependency_context(record, step_record.step)
        except TaskEngineError as exc:
            raise TaskEngineError(
                "The failed step's dependencies are no longer ready; create a new task."
            ) from exc
        step_record.status = StepStatus.PENDING
        step_record.output = None
        step_record.error = None
        step_record.started_at = None
        step_record.completed_at = None
        record.status = TaskStatus.PLANNED
        record.checkpoint = index
        self._touch(record)
        self._persist(record)
        return record.model_copy(deep=True)

    def cancel(self, task_id: UUID) -> TaskRecord:
        record = self._require(task_id)
        if record.status in {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}:
            raise TaskEngineError(f"Task cannot be cancelled from state '{record.status.value}'.")
        for step in record.steps:
            if step.status in {StepStatus.PENDING, StepStatus.AWAITING_APPROVAL}:
                step.status = StepStatus.SKIPPED
            elif step.status is StepStatus.RUNNING:
                step.status = StepStatus.CANCELLED
        record.status = TaskStatus.CANCELLED
        self._touch(record)
        self._persist(record)
        return record.model_copy(deep=True)

    def cancel_active(self) -> int:
        """Cancel every non-terminal task after an emergency-stop transition."""
        cancelled = 0
        for record in list(self._tasks.values()):
            if record.status in {
                TaskStatus.PLANNED,
                TaskStatus.RUNNING,
                TaskStatus.AWAITING_APPROVAL,
            }:
                try:
                    self.cancel(record.task_id)
                except TaskEngineError:
                    # In-memory cancellation is already latched before a persistence error.
                    continue
                cancelled += 1
        return cancelled

    def clear(self) -> int:
        try:
            deleted = self._store.clear() if self._store is not None else len(self._tasks)
        except TaskStoreError as exc:
            raise TaskEngineError("Task history could not be cleared.") from exc
        self._tasks.clear()
        return deleted

    def _persist(self, record: TaskRecord) -> None:
        if self._store is None:
            return
        try:
            self._store.save(record)
        except TaskStoreError as exc:
            raise TaskEngineError(
                "Task history could not be saved; task execution was stopped."
            ) from exc

    def _require(self, task_id: UUID) -> TaskRecord:
        record = self._tasks.get(task_id)
        if record is None:
            raise TaskEngineError(
                "Task was not found or has expired from the bounded task history."
            )
        return record

    @staticmethod
    def _step(record: TaskRecord, step_id: str) -> TaskStepRecord:
        for step in record.steps:
            if step.step.step_id == step_id:
                return step
        raise TaskEngineError("Task step was not found.")

    @staticmethod
    def _touch(record: TaskRecord) -> None:
        record.updated_at = datetime.now(UTC)
