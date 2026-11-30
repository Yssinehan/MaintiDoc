"""Check authenticated access and persistence on the local demonstration stack."""
import hashlib
import hmac
import json
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker", "compose", "-p", "maintidoc-localtest", "--env-file", ".env.demo",
    "-f", "docker-compose.cpu.yml", "-f", "docker-compose.garage.yml",
    "-f", "docker-compose.local-test.yml",
]


def configuration() -> dict[str, str]:
    return dict(
        line.partition("=")[::2] for line in (ROOT / ".env.demo").read_text().splitlines() if line
    )


def postgres(statement: str) -> subprocess.CompletedProcess:
    script = (
        'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -h 127.0.0.1 -U "$POSTGRES_USER" '
        '-d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -At <<\'SQL\'\n' + statement + "\nSQL\n"
    )
    return subprocess.run(
        [*COMPOSE, "exec", "-T", "postgres", "sh", "-s"], cwd=ROOT, input=script.encode(),
        capture_output=True, check=True, timeout=20,
    )


def transport(url: str, method: str, data=None, headers=None) -> tuple[int, bytes]:
    try:
        with urlopen(Request(url, data=data, method=method, headers=headers or {}), timeout=8) as result:
            return result.status, result.read()
    except HTTPError as error:
        return error.code, error.read()


def sign(key: bytes, value: str) -> bytes:
    return hmac.digest(key, value.encode(), "sha256")


def object_request(config, method: str, key: str, data: bytes = b"", *, auth: bool = True):
    host = "127.0.0.1:53900"
    path = f"/{config['S3_BUCKET']}/{key}"
    headers = {}
    if auth:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        date = timestamp[:8]
        payload = hashlib.sha256(data).hexdigest()
        signed = "host;x-amz-content-sha256;x-amz-date"
        canonical = f"{method}\n{path}\n\nhost:{host}\nx-amz-content-sha256:{payload}\nx-amz-date:{timestamp}\n\n{signed}\n{payload}"
        scope = f"{date}/garage/s3/aws4_request"
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        message = f"AWS4-HMAC-SHA256\n{timestamp}\n{scope}\n{digest}"
        date_key = sign(("AWS4" + config["S3_SECRET_KEY"]).encode(), date)
        signing_key = sign(sign(sign(date_key, "garage"), "s3"), "aws4_request")
        headers = {
            "Host": host, "x-amz-date": timestamp, "x-amz-content-sha256": payload,
            "Authorization": (
                f"AWS4-HMAC-SHA256 Credential={config['S3_ACCESS_KEY']}/{scope}, "
                f"SignedHeaders={signed}, Signature={sign(signing_key, message).hex()}"
            ),
        }
    return transport("http://" + host + path, method, data if method == "PUT" else None, headers)


def main() -> None:
    config = configuration()
    marker = "probe_" + uuid.uuid4().hex
    object_key = marker + ".txt"
    endpoint = "http://127.0.0.1:56333/collections/" + marker
    qdrant = {"api-key": config["QDRANT_API_KEY"], "content-type": "application/json"}
    payload = json.dumps({"vectors": {"size": 3, "distance": "Cosine"}}).encode()
    content = b"MaintiDoc phase 1"
    try:
        postgres(f"CREATE TABLE {marker}(value text); INSERT INTO {marker} VALUES ('persisted');")
        assert transport(endpoint, "PUT", payload, qdrant)[0] in {200, 201}
        assert transport(endpoint, "GET", headers={"api-key": "invalid"})[0] in {401, 403}
        assert object_request(config, "PUT", object_key, content)[0] in {200, 201}
        assert object_request(config, "GET", object_key, auth=False)[0] in {401, 403}
        subprocess.run([*COMPOSE, "restart", "postgres", "qdrant", "object-storage"], cwd=ROOT, check=True, timeout=45)
        subprocess.run(
            [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "60"], cwd=ROOT, check=True, timeout=75,
        )
        assert postgres(f"SELECT value FROM {marker};").stdout.strip() == b"persisted"
        assert transport(endpoint, "GET", headers=qdrant)[0] == 200
        assert object_request(config, "GET", object_key) == (200, content)
        assert object_request(config, "GET", object_key, auth=False)[0] in {401, 403}
        print("PostgreSQL, Qdrant et Garage : accès authentifiés et persistance vérifiés.")
        print("Qdrant refuse la clé invalide et Garage refuse la lecture anonyme.")
    finally:
        postgres(f"DROP TABLE IF EXISTS {marker};")
        transport(endpoint, "DELETE", headers=qdrant)
        object_request(config, "DELETE", object_key)


if __name__ == "__main__":
    main()
