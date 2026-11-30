import io
import os

import urllib3
from minio import Minio

MAX_PDF = 50_000_000
MAX_IMAGE = 10_000_000


def client() -> Minio:
    return Minio(
        os.environ["S3_ENDPOINT"], access_key=os.environ["S3_ACCESS_KEY"],
        secret_key=os.environ["S3_SECRET_KEY"], region=os.environ.get("S3_REGION", "garage"),
        secure=os.environ.get("S3_TLS") == "1",
        http_client=urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=2, read=5), retries=False,
        ),
    )


def bucket() -> str:
    return os.environ.get("S3_BUCKET", "maintidoc")


def put(key: str, data: bytes, media_type: str) -> None:
    client().put_object(bucket(), key, io.BytesIO(data), len(data), content_type=media_type)


def get(key: str, limit: int = MAX_PDF) -> bytes:
    response = client().get_object(bucket(), key)
    try:
        result = response.read(limit + 1)
        if len(result) > limit:
            raise ValueError("Objet trop volumineux.")
        return result
    finally:
        response.close()
        response.release_conn()


def remove(key: str) -> None:
    client().remove_object(bucket(), key)
