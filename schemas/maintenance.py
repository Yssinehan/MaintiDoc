from typing import Annotated

from pydantic import Field, StringConstraints

from schemas.response import ContractModel

EquipmentId = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]
Title = Annotated[str, StringConstraints(min_length=1, max_length=160)]
Description = Annotated[str, StringConstraints(min_length=1, max_length=4000)]
ApprovalToken = Annotated[str, StringConstraints(min_length=32, max_length=128)]


class DraftInput(ContractModel):
    title: Title
    description: Description


class Decision(ContractModel):
    draft_version: int = Field(ge=1)
    draft_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class LoginInput(ContractModel):
    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class Intervention(ContractModel):
    intervention_id: str
    date: str
    status: str
    description: str


class History(ContractModel):
    items: list[Intervention]


class OpenTicket(ContractModel):
    ticket_id: str
    created_at: str
    status: str
    title: str


class OpenTickets(ContractModel):
    items: list[OpenTicket]


class TicketCreated(ContractModel):
    ticket_id: str
