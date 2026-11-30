import base64
import io
import logging
import os
import re
from contextlib import nullcontext
from pathlib import Path

import httpx
from fastapi import HTTPException
from PIL import Image

from schemas.inference import Generation

MODEL = "gemini-3.5-flash-lite"
ALTERNATE_MODEL = "gemini-3.1-flash-lite"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
logger = logging.getLogger(__name__)


def api_key() -> str:
    path = os.environ.get("GEMINI_API_KEY_FILE", "/run/secrets/gemini_api_key")
    try:
        key = Path(path).read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        raise HTTPException(503, "Clé Gemini à configurer.") from None
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
        raise HTTPException(503, "Clé Gemini à configurer.")
    return key


def image_part(image: Image.Image) -> dict:
    image.thumbnail((896, 896))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return {"inlineData": {
        "mimeType": "image/jpeg", "data": base64.b64encode(buffer.getvalue()).decode("ascii"),
    }}


def post(client: httpx.Client, method: str, body: dict, timeout: float, *, key: str, model: str) -> dict:
    try:
        response = client.post(
            f"{ENDPOINT}/{model}:{method}", json=body, timeout=timeout, headers={"x-goog-api-key": key},
        )
        response.raise_for_status()
        result = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        logger.warning("Gemini %s %s : HTTP %d", model, method, status)
        if status in {404, 429} or 500 <= status < 600:
            raise HTTPException(503, "L’API Gemini est temporairement indisponible.") from None
        raise HTTPException(502, "L’API Gemini a refusé la requête.") from None
    except httpx.TransportError as exc:
        logger.warning("Gemini %s %s : %s", model, method, type(exc).__name__)
        raise HTTPException(503, "L’API Gemini est temporairement indisponible.") from None
    except (httpx.RequestError, ValueError):
        logger.warning("Gemini %s : réponse indisponible ou illisible", method)
        raise HTTPException(502, "L’API Gemini est indisponible.") from None
    if not isinstance(result, dict):
        raise HTTPException(502, "Réponse Gemini illisible.")
    return result


def generate(
    system: str, data: str, schema: dict, images: list[Image.Image], *, client: httpx.Client | None = None,
    model: str = MODEL,
) -> Generation:
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [*map(image_part, images), {"text": data}]}],
        "generationConfig": {
            "candidateCount": 1,
            "maxOutputTokens": 850,
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    key = api_key()
    with (nullcontext(client) if client is not None else httpx.Client(trust_env=False)) as session:
        count = post(session, "countTokens", {"generateContentRequest": {
            "model": f"models/{model}", **body,
        }}, timeout=6, key=key, model=model).get("totalTokens")
        if type(count) is not int or count < 1:
            raise HTTPException(502, "Comptage des jetons Gemini illisible.")
        if count > 8192:
            raise HTTPException(422, "Contexte trop long.")
        result = post(session, "generateContent", body, timeout=20, key=key, model=model)
    try:
        candidate = result["candidates"][0]
        if candidate["finishReason"] != "STOP":
            raise ValueError
        text = "".join(
            part.get("text", "") for part in candidate["content"]["parts"] if not part.get("thought")
        )
        if not text.strip():
            raise ValueError
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "Gemini n’a pas renvoyé de réponse exploitable.") from None
    return Generation(text=text, revision=result.get("modelVersion") or model)
