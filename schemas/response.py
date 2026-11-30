"""Contracts from specification section 14; authorization is enforced server-side later."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Citation(ContractModel):
    document_id: str = Field(min_length=1)
    document_version: str = Field(min_length=1)
    page: int = Field(ge=1, description="Physical PDF page, one-based")
    element_id: str = Field(min_length=1)
    claim_ids: list[str] = Field(min_length=1)


class TicketDraft(ContractModel):
    """Draft metadata comes from the trusted backend, never from model authority."""

    draft_id: str = Field(min_length=1)
    draft_version: int = Field(ge=1)
    draft_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    equipment_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)


class ErrorDetail(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    retryable: bool


class ResponseEnvelope(ContractModel):
    request_id: str = Field(min_length=1)
    trace_id: str = Field(min_length=1)
    status: Literal[
        "answered", "needs_clarification", "insufficient_evidence",
        "pending_approval", "completed", "failed"
    ]
    answer: str
    citations: list[Citation]
    uncertainties: list[str]
    clarification_question: str | None
    proposed_action: TicketDraft | None
    ticket_id: str | None = Field(default=None, min_length=1)
    error: ErrorDetail | None = None

    @model_validator(mode="after")
    def enforce_state_invariants(self) -> "ResponseEnvelope":
        if self.status == "needs_clarification" and not (
            self.clarification_question and self.clarification_question.strip()
        ):
            raise ValueError("needs_clarification requires a non-empty question")
        if self.status == "pending_approval" and self.proposed_action is None:
            raise ValueError("pending_approval requires a draft")
        # A completed request may end without a ticket. Presence of an ID is the only
        # structural creation marker; its authenticity needs service verification.
        if self.ticket_id is not None and self.status != "completed":
            raise ValueError("ticket_id is only allowed for completed requests")
        if self.status == "failed" and self.error is None:
            raise ValueError("failed requires a public error detail")
        if self.status != "failed" and self.error is not None:
            raise ValueError("error is only allowed for failed requests")
        return self
