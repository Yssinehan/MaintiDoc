"""Encode published passages again when the text model changes. Citations keep their identifiers."""
import time

from qdrant_client import models

from core.retrieval.search import upsert
from core.security.database import audit, db
from schemas.inference import EmbeddingInput
from services.inference.client import embed

BATCH = 3
MAX_CHARACTERS = 2500


def reindex(version: dict) -> int:
    with db() as connection:
        groups = [row["group_id"] for row in connection.execute(
            "SELECT group_id FROM document_acl WHERE version_id=%s", (version["id"],),
        )]
        elements = connection.execute(
            "SELECT id,kind,body FROM elements WHERE version_id=%s AND body<>'' ORDER BY id", (version["id"],),
        ).fetchall()
    revision = None
    for start in range(0, len(elements), BATCH):
        batch = elements[start:start + BATCH]
        result = embed(EmbeddingInput(branch="text", texts=[row["body"][:MAX_CHARACTERS] for row in batch]), timeout=45)
        if revision not in (None, result.revision):
            raise ValueError("Révision de modèle modifiée pendant l’indexation.")
        revision = result.revision
        upsert("text", revision, [
            models.PointStruct(
                id=str(row["id"]), vector=vector,
                payload={"version_id": str(version["id"]), "groups": groups, "kind": row["kind"]},
            )
            for row, vector in zip(batch, result.vectors, strict=True)
        ])
    if revision:
        with db() as connection:
            connection.execute("UPDATE document_versions SET text_revision=%s WHERE id=%s", (revision, version["id"]))
            audit(connection, "ingestion", "reindexed")
    return len(elements)


def main() -> None:
    current = embed(EmbeddingInput(branch="text", texts=["version"]), timeout=45).revision
    with db() as connection:
        versions = connection.execute(
            """SELECT id,title FROM document_versions
               WHERE status='published' AND text_revision IS DISTINCT FROM %s""", (current,),
        ).fetchall()
    for version in versions:
        start = time.perf_counter()
        count = reindex(version)
        print(f"{version['title']} : {count} passages en {time.perf_counter() - start:.0f} s", flush=True)
    print(f"Index texte à jour : {current}")


if __name__ == "__main__":
    main()
