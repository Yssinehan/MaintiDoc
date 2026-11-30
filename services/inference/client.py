import os

import httpx

from schemas.inference import (
    EmbeddingInput,
    Embeddings,
    GenerateInput,
    Generation,
    RerankInput,
    RerankOutput,
)


def base_url() -> str:
    return os.environ.get("INFERENCE_URL", "http://inference:8002")


def embed(payload: EmbeddingInput, timeout: float = 8) -> Embeddings:
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        response = client.post(base_url() + "/embed", json=payload.model_dump())
        response.raise_for_status()
    return Embeddings.model_validate_json(response.content)


async def generate(payload: GenerateInput, timeout: float) -> Generation:
    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        response = await client.post(base_url() + "/generate", json=payload.model_dump(exclude_defaults=True))
        response.raise_for_status()
    return Generation.model_validate_json(response.content)


def rerank(payload: RerankInput, timeout: float = 8) -> RerankOutput:
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        response = client.post(base_url() + "/rerank", json=payload.model_dump())
        response.raise_for_status()
    return RerankOutput.model_validate_json(response.content)
