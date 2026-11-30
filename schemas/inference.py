from typing import Literal

from pydantic import Field

from schemas.response import ContractModel


class EmbeddingInput(ContractModel):
    branch: Literal["text", "image"]
    texts: list[str] = Field(default_factory=list, max_length=24)
    images: list[str] = Field(default_factory=list, max_length=8)


class Embeddings(ContractModel):
    revision: str
    vectors: list[list[float]]


class GenerateInput(ContractModel):
    prompt: Literal["answer", "visual_analysis", "evidence_check", "ticket_draft"]
    data: dict
    images: list[str] = Field(default_factory=list, max_length=4)
    alternate: bool = False


class Generation(ContractModel):
    text: str
    revision: str


class RerankInput(ContractModel):
    question: str = Field(max_length=4000)
    documents: list[str] = Field(max_length=40)


class RerankOutput(ContractModel):
    scores: list[float]
    revision: str
