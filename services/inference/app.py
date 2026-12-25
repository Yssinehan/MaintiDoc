import base64
import hashlib
import io
import json
import logging
import math
import os
import re
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import httpx
import yaml
from fastapi import FastAPI, HTTPException
from PIL import Image

from schemas.inference import (
    EmbeddingInput,
    Embeddings,
    GenerateInput,
    Generation,
    RerankInput,
    RerankOutput,
)
from services.inference import local


@asynccontextmanager
async def lifespan(server: FastAPI):
    with httpx.Client(trust_env=False) as client:
        server.state.model_client = client
        if os.environ.get("MODEL_MODE") == "ollama":
            threading.Thread(target=warm_model, args=(client,), daemon=True).start()
        yield


def warm_model(client: httpx.Client) -> None:
    try:
        with LOCK:
            local.warm(client)
    except HTTPException as error:
        logger.warning("Préchargement du modèle local : %s", error.detail)


app = FastAPI(title="MaintiDoc inference", docs_url=None, redoc_url=None, lifespan=lifespan)
PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
LOCK = threading.Lock()
logger = logging.getLogger(__name__)


def fixture_retrieval() -> bool:
    return os.environ.get("MAINTIDOC_DEMO") == "1" and os.environ.get("MODEL_MODE") in {
        "fixture", "ollama",
    }


def require_demo() -> None:
    if not fixture_retrieval():
        raise HTTPException(503, "Le modèle Ollama est réservé au mode de démonstration.")


def system_prompt(name: str) -> str:
    instructions = []
    for filename in ("common_v1.yaml", f"{name}_v1.yaml"):
        prompt = yaml.safe_load((PROMPTS / filename).read_text(encoding="utf-8"))
        instructions.append(prompt["system"])
    return "\n\n".join(instructions)


def configuration(name: str) -> tuple[str, str]:
    model, revision = os.environ[f"{name}_MODEL_ID"], os.environ[f"{name}_REVISION"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Révision du modèle non figée.")
    return model, revision


@lru_cache
def encoder(name: str):
    from sentence_transformers import SentenceTransformer

    model, revision = configuration(name)
    return SentenceTransformer(model, revision=revision, local_files_only=True)


@lru_cache
def cross_encoder():
    from sentence_transformers import CrossEncoder

    model, revision = configuration("RERANKER")
    return CrossEncoder(model, revision=revision, local_files_only=True, max_length=512)


@lru_cache
def vision_language_model():
    import torch
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

    model, revision = configuration("VLM")
    processor = AutoProcessor.from_pretrained(
        model, revision=revision, local_files_only=True, max_pixels=602_112,
    )
    loaded = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model, revision=revision, local_files_only=True,
        torch_dtype=torch.bfloat16, device_map="auto",
    )
    return processor, loaded


def decode_image(value: str) -> Image.Image:
    if len(value) > 14_000_000:
        raise ValueError("Image trop volumineuse.")
    image = Image.open(io.BytesIO(base64.b64decode(value, validate=True)))
    if image.width * image.height > 16_000_000:
        raise ValueError("Dimensions d’image hors limites.")
    return image.convert("RGB")


def fixture_vector(value: str) -> list[float]:
    vector = [0.0] * 64
    for token in re.findall(r"\w+", value.lower()):
        part = hashlib.sha256(token.encode()).digest()
        vector[part[0] % len(vector)] += 1
    magnitude = math.sqrt(sum(n*n for n in vector))
    return [n / magnitude for n in vector] if magnitude else [1.0] + vector[1:]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": os.environ["MODEL_MODE"] if fixture_retrieval() else "transformers"}


@app.get("/ready")
def ready() -> dict:
    if os.environ.get("MODEL_MODE") == "ollama":
        require_demo()
        for model in (local.model_name(), local.embedding_model()):
            local.revision(app.state.model_client, model)
    elif not fixture_retrieval():
        try:
            for name in ("TEXT", "CLIP_TEXT", "CLIP_IMAGE", "RERANKER", "VLM"):
                configuration(name)
        except (KeyError, ValueError):
            raise HTTPException(503, "Modèles à configurer.") from None
    return health()


@app.post("/embed", response_model=Embeddings)
def embed(payload: EmbeddingInput) -> Embeddings:
    if payload.branch == "text" and payload.images:
        raise HTTPException(422, "La branche texte accepte uniquement du texte.")
    if not payload.texts and not payload.images or any(len(text) > 6000 for text in payload.texts):
        raise HTTPException(422, "Entrée d’encodage hors limites.")
    if os.environ.get("MODEL_MODE") == "ollama" and payload.branch == "text":
        require_demo()
        return local.embed(app.state.model_client, payload.texts)
    if fixture_retrieval():
        return Embeddings(
            revision="fixture-" + payload.branch,
            vectors=[fixture_vector(text) for text in payload.texts]
            + [fixture_vector("fixture image") for _ in payload.images],
        )
    with LOCK:
        if payload.branch == "text":
            vectors = encoder("TEXT").encode(payload.texts, normalize_embeddings=True).tolist()
            return Embeddings(revision=configuration("TEXT")[1], vectors=vectors)
        clip_text, clip_image = configuration("CLIP_TEXT")[1], configuration("CLIP_IMAGE")[1]
        vectors = []
        if payload.texts:
            vectors.extend(encoder("CLIP_TEXT").encode(payload.texts, normalize_embeddings=True).tolist())
        if payload.images:
            images = [decode_image(value) for value in payload.images]
            vectors.extend(encoder("CLIP_IMAGE").encode(images, normalize_embeddings=True).tolist())
        return Embeddings(revision=f"{clip_text}:{clip_image}", vectors=vectors)


@app.post("/rerank", response_model=RerankOutput)
def rerank(payload: RerankInput) -> RerankOutput:
    if fixture_retrieval() and os.environ.get("MODEL_MODE") == "ollama":
        return RerankOutput(
            revision="lexical-v1", scores=local.lexical_scores(payload.question, payload.documents),
        )
    if fixture_retrieval():
        question = fixture_vector(payload.question)
        return RerankOutput(revision="fixture", scores=[
            sum(a*b for a, b in zip(question, fixture_vector(doc))) for doc in payload.documents
        ])
    with LOCK:
        scores = cross_encoder().predict(
            [(payload.question, text) for text in payload.documents],
        ).tolist()
        return RerankOutput(revision=configuration("RERANKER")[1], scores=scores)


def fixture_generation(payload: GenerateInput) -> str:
    data = payload.data
    claims = data.get("claims_to_check", [])
    response = {
        "request_id": data["request_id"], "trace_id": data["trace_id"], "status": "answered",
        "answer": "", "citations": [], "uncertainties": [], "clarification_question": None,
        "proposed_action": None,
    }
    if payload.prompt == "visual_analysis":
        response.update(status="needs_clarification", clarification_question="Quel modèle est indiqué sur la plaque ?")
    elif payload.prompt == "evidence_check" and claims:
        response["answer"] = "Éléments de preuve fictifs concordants."
    elif data.get("retrieved_evidence"):
        proof = data["retrieved_evidence"][0]
        response["answer"] = "Extrait de démonstration [C1] " + proof["text"]
        response["citations"] = [{
            key: proof[key] for key in ("document_id", "document_version", "page", "element_id")
        } | {"claim_ids": ["C1"]}]
    else:
        response.update(status="insufficient_evidence", answer="Aucun élément documentaire disponible.")
    return json.dumps(response, ensure_ascii=False)


@app.post("/generate", response_model=Generation)
def generate(payload: GenerateInput) -> Generation:
    mode = os.environ.get("MODEL_MODE")
    if mode == "fixture" and fixture_retrieval():
        return Generation(text=fixture_generation(payload), revision="fixture")
    if mode == "ollama":
        require_demo()
        with LOCK:
            return local.generate(payload, app.state.model_client)
    system = system_prompt(payload.prompt)
    schema = (PROMPTS.parent / "schemas" / "response.schema.json").read_text(encoding="utf-8")
    data = json.dumps(payload.data, ensure_ascii=False)
    messages = [
        {"role": "system", "content": [{"type": "text", "text": system + "\n" + schema}]},
        {"role": "user", "content": [
            *[{"type": "image", "image": decode_image(value)} for value in payload.images],
            {"type": "text", "text": data},
        ]},
    ]
    with LOCK:
        processor, model = vision_language_model()
        inputs = processor.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt",
        ).to(model.device)
        if inputs.input_ids.shape[-1] > 8192:
            raise HTTPException(422, "Contexte trop long.")
        outputs = model.generate(**inputs, max_new_tokens=850, do_sample=False)
        text = processor.decode(outputs[0][inputs.input_ids.shape[-1]:], skip_special_tokens=True)
    return Generation(text=text, revision=configuration("VLM")[1])
