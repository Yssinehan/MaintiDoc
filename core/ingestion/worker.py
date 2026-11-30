import base64
import hashlib
import logging
import time
import uuid
from collections import defaultdict

from psycopg.types.json import Jsonb
from qdrant_client import models

from core.ingestion.extract import Extracted, extract_pdf
from core.ingestion.objects import get, put, remove
from core.retrieval.search import upsert
from core.security.database import audit, db
from schemas.inference import EmbeddingInput
from services.inference.client import embed

EXTRACTION_VERSION = "pymupdf-tesseract-v2"
logger = logging.getLogger(__name__)


def next_job() -> dict | None:
    with db() as connection:
        row = connection.execute(
            """SELECT * FROM document_versions WHERE status='queued'
               ORDER BY document_id,version LIMIT 1 FOR UPDATE SKIP LOCKED"""
        ).fetchone()
        if row:
            connection.execute("UPDATE document_versions SET status='processing' WHERE id=%s", (row["id"],))
    return row


def index(row: dict, elements: list[Extracted], staged: list[str]) -> None:
    with db() as connection:
        groups = [r["group_id"] for r in connection.execute(
            "SELECT group_id FROM document_acl WHERE version_id=%s", (row["id"],),
        )]
    if not groups or not elements:
        raise ValueError("Aucun élément ou groupe à publier.")
    branches: dict[str, list] = defaultdict(list)
    records = []
    for item in elements:
        element_id = uuid.uuid4()
        key = None
        if item.image:
            key = "figures/" + uuid.uuid4().hex
            staged.append(key)
            put(key, item.image, "image/jpeg")
            branches["image"].append((element_id, item))
        if item.text:
            branches["text"].append((element_id, item))
        content_hash = hashlib.sha256(item.image or item.text.encode()).hexdigest()
        records.append((element_id, row["id"], item.page, item.label, Jsonb(item.bbox),
                        item.kind, item.text, key, content_hash))

    revisions = {}
    for branch, entries in branches.items():
        for start in range(0, len(entries), 8):
            batch = entries[start:start+8]
            payload = EmbeddingInput(
                branch=branch,
                texts=[item.text for _, item in batch] if branch == "text" else [],
                images=[base64.b64encode(item.image).decode() for _, item in batch] if branch == "image" else [],
            )
            vectors = embed(payload, timeout=45)
            previous = revisions.setdefault(branch, vectors.revision)
            if vectors.revision != previous:
                raise ValueError("Révision de modèle modifiée pendant l’indexation.")
            upsert(branch, vectors.revision, [
                models.PointStruct(
                    id=str(element_id), vector=vector,
                    payload={"version_id": str(row["id"]), "groups": groups, "kind": item.kind},
                )
                for (element_id, item), vector in zip(batch, vectors.vectors, strict=True)
            ])
    with db() as connection:
        current = connection.execute(
            "SELECT status FROM document_versions WHERE id=%s FOR UPDATE", (row["id"],),
        ).fetchone()
        if current["status"] != "processing":
            raise ValueError("Version retirée pendant l’indexation.")
        with connection.cursor() as cursor:
            cursor.executemany("INSERT INTO elements VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", records)
        connection.execute(
            """UPDATE document_versions SET status='published',extraction_version=%s,
               text_revision=%s,image_revision=%s WHERE id=%s""",
            (EXTRACTION_VERSION, revisions.get("text"), revisions.get("image"), row["id"]),
        )
        audit(connection, "ingestion", "published")


def process(row: dict) -> None:
    staged: list[str] = []
    try:
        blob = get(row["object_key"])
        if hashlib.sha256(blob).hexdigest() != row["digest"]:
            raise ValueError("Empreinte PDF incorrecte.")
        index(row, extract_pdf(blob), staged)
    except Exception as exc:  # noqa: BLE001 - a failed document must leave the processing queue.
        with db() as connection:
            connection.execute(
                "UPDATE document_versions SET status='failed' WHERE id=%s AND status='processing'",
                (row["id"],),
            )
            audit(connection, "ingestion", type(exc).__name__)
        for key in staged:
            try:
                remove(key)
            except Exception as cleanup_error:  # noqa: BLE001 - continue removing the other objects.
                logger.warning("Nettoyage après échec d’import : %s", type(cleanup_error).__name__)


def main() -> None:
    # The Compose worker has one replica. A terminated import stays outside the published index.
    with db() as connection:
        connection.execute("UPDATE document_versions SET status='failed' WHERE status='processing'")
    while True:
        row = next_job()
        if row:
            process(row)
        else:
            time.sleep(1)


if __name__ == "__main__":
    main()
