import hashlib
import logging
import os
import re
import unicodedata
from collections import defaultdict
from contextlib import closing

import httpx
from qdrant_client import QdrantClient, models

from core.security.database import db
from core.security.identity import identity
from schemas.inference import EmbeddingInput, RerankInput
from services.inference.client import embed, rerank

logger = logging.getLogger(__name__)
COLLECTIONS = {"text": "maintidoc_text", "image": "maintidoc_image"}


def vector_store() -> QdrantClient:
    return QdrantClient(
        url=os.environ.get("QDRANT_URL", "http://qdrant:6333"), api_key=os.environ["QDRANT_API_KEY"],
        timeout=5, check_compatibility=False,
    )


def collection_name(branch: str, revision: str) -> str:
    return COLLECTIONS[branch] + "_" + hashlib.sha256(revision.encode()).hexdigest()[:16]


def upsert(branch: str, revision: str, points: list[models.PointStruct]) -> None:
    with closing(vector_store()) as client:
        name = collection_name(branch, revision)
        if not client.collection_exists(name):
            try:
                client.create_collection(
                    name, vectors_config=models.VectorParams(
                        size=len(points[0].vector), distance=models.Distance.COSINE,
                    ),
                )
            except Exception:
                if not client.collection_exists(name):
                    raise
        client.upsert(name, points, wait=True)


def eligible_versions(connection, groups: list[str], equipment: dict | None) -> list[str]:
    rows = connection.execute(
        """SELECT DISTINCT v.id FROM document_versions v JOIN document_acl a ON a.version_id=v.id
           WHERE v.status='published' AND a.group_id=ANY(%s::text[])
           AND (%s::text IS NULL OR (v.family=%s AND (v.model IS NULL OR v.model=%s)))""",
        (groups, equipment["family"] if equipment else None, equipment["family"] if equipment else None,
         equipment["model"] if equipment else None),
    )
    return [str(row["id"]) for row in rows]


def evidence_query(connection, ids: list[str], groups: list[str]) -> list[dict]:
    return connection.execute(
        """SELECT e.*,v.document_id,v.version,v.title FROM elements e
           JOIN document_versions v ON v.id=e.version_id
           WHERE e.id=ANY(%s::uuid[]) AND v.status='published'
           AND EXISTS (SELECT 1 FROM document_acl a WHERE a.version_id=v.id
               AND a.group_id=ANY(%s::text[]))""",
        (ids, groups),
    ).fetchall()


def fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, element_id in enumerate(dict.fromkeys(ranking), 1):
            scores[element_id] += 1 / (k + rank)
    return sorted(scores, key=lambda identifier: (-scores[identifier], identifier))


def lexical_ranking(connection, question: str, versions: list[str]) -> list[str]:
    """Rank exact French terms with PostgreSQL, ignoring accents on both sides."""
    folded = "".join(
        char for char in unicodedata.normalize("NFKD", question.lower()) if not unicodedata.combining(char)
    )
    words = list(dict.fromkeys(re.findall(r"[a-z0-9]{2,}", folded)))[:24]
    if not words:
        return []
    rows = connection.execute(
        """WITH query AS (SELECT to_tsquery('french', %s) AS value),
           passages AS (
               SELECT id, to_tsvector('french', regexp_replace(
                   translate(lower(body), 'àâäéèêëîïôöùûüç’', 'aaaeeeeiioouuuc '), '[^a-z0-9]+', ' ', 'g'
               )) AS words FROM elements WHERE version_id=ANY(%s::uuid[]) AND body<>''
           )
           SELECT id FROM passages, query WHERE words @@ value
           ORDER BY ts_rank(words, value) DESC, id LIMIT 20""",
        (" | ".join(words), versions),
    )
    return [str(row["id"]) for row in rows]


def retrieve(user_id: str, question: str, equipment: dict | None, photo: str | None) -> list[dict]:
    with db() as connection:
        user = identity(connection, user_id)
        versions = eligible_versions(connection, user["groups"], equipment)
        rankings = [lexical_ranking(connection, question, versions)] if versions else []
    if not versions:
        return []
    query_filter = models.Filter(must=[
        models.FieldCondition(key="version_id", match=models.MatchAny(any=versions)),
    ])
    with closing(vector_store()) as client:
        for branch in COLLECTIONS:
            try:
                queries = embed(EmbeddingInput(
                    branch=branch, texts=[question], images=[photo] if photo and branch == "image" else [],
                ))
            except httpx.HTTPError as error:
                # Exact terms still identify passages when the encoder is unavailable.
                logger.warning("Encodage %s indisponible : %s", branch, type(error).__name__)
                continue
            name = collection_name(branch, queries.revision)
            if not client.collection_exists(name):
                continue
            for vector in queries.vectors:
                points = client.query_points(
                    name, query=vector, query_filter=query_filter, limit=20, with_payload=False,
                ).points
                rankings.append([str(point.id) for point in points])
    candidates = fuse(rankings)[:30]
    references = list(dict.fromkeys(re.findall(r"\bfig-[0-9]+\b", question.casefold())))[:3]
    with db() as connection:
        current = identity(connection, user_id)
        valid_ids = set(eligible_versions(connection, current["groups"], equipment))
        if references and valid_ids:
            exact = connection.execute(
                """SELECT id FROM elements WHERE version_id=ANY(%s::uuid[]) AND kind='figure'
                   AND btrim(split_part(lower(body), ':', 1))=ANY(%s::text[])
                   ORDER BY page, id LIMIT 3""", (list(valid_ids), references),
            )
            candidates = list(dict.fromkeys([str(row["id"]) for row in exact] + candidates))
        rows = {
            str(row["id"]): row for row in evidence_query(connection, candidates, current["groups"])
            if str(row["version_id"]) in valid_ids
        }
    passages, figures = [], []
    for element_id in candidates:
        if row := rows.get(element_id):
            (figures if row["kind"] == "figure" else passages).append(row)
    if passages:
        result = rerank(RerankInput(question=question, documents=[row["body"][:3500] for row in passages]))
        passages = [row for _, row in sorted(
            zip(result.scores, passages, strict=True), key=lambda pair: -pair[0],
        )]
    return passages[:6] + figures[:3]
