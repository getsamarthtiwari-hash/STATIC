"""Typed contracts shared by STATIC's coordinator and policy layer."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ActionRequest(BaseModel):
    """A proposed action; this model does not execute anything."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    action_id: UUID = Field(default_factory=uuid4)
    capability: str = Field(min_length=1, max_length=80)
    operation: str = Field(min_length=1, max_length=80)
    resource: str = Field(min_length=1, max_length=512)
    risk: RiskLevel
    parameters: dict[str, object] = Field(default_factory=dict)

    @field_validator("capability", "operation", "resource")
    @classmethod
    def reject_whitespace_only(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value


class PermissionGrant(BaseModel):
    """An explicit, expiring grant for a capability/operation/resource tuple."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    grant_id: UUID = Field(default_factory=uuid4)
    capability: str = Field(min_length=1, max_length=80)
    operations: frozenset[str] = Field(min_length=1)
    resource_scope: frozenset[str] = Field(min_length=1)
    granted_at: datetime
    expires_at: datetime
    requires_confirmation: bool = True


class PolicyDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    reason: str
    grant_id: UUID | None = None
