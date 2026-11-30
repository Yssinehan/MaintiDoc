"""Generate local credentials and certificates once."""
import argparse
import ipaddress
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def certificate(
    name: str,
    directory: Path,
    authority: tuple | None = None,
) -> tuple:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    issuer, issuer_key = (subject, key) if authority is None else (
        authority[0].subject, authority[1]
    )
    now = datetime.now(UTC)
    builder = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=90))
        .add_extension(x509.BasicConstraints(ca=authority is None, path_length=None), True)
    )
    if authority:
        builder = builder.add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName(name), x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
            ]),
            False,
        ).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
    cert = builder.sign(issuer_key, hashes.SHA256())
    (directory / f"{name}.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    if authority:
        path = directory / f"{name}.key"
        path.touch(mode=0o600)
        path.write_bytes(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
    return cert, key


def setup(credentials_only: bool = False) -> None:
    env = ROOT / ".env.demo"
    directory = ROOT / "secrets" / "demo"
    if not credentials_only:
        directory.mkdir(parents=True, exist_ok=True)
        if not all((directory / name).is_file() for name in (
            "ca.pem", "api.pem", "api.key", "mcp-maintenance.pem", "mcp-maintenance.key",
        )):
            ca = certificate("ca", directory)
            certificate("api", directory, ca)
            certificate("mcp-maintenance", directory, ca)
    if env.exists():
        print("Configuration existante dans .env.demo.")
        return
    password = secrets.token_urlsafe(32)
    values = {
        "POSTGRES_DB": "maintidoc_demo", "POSTGRES_USER": "maintidoc",
        "POSTGRES_PASSWORD": password, "QDRANT_API_KEY": secrets.token_urlsafe(32),
        "DATABASE_URL": f"postgresql://maintidoc:{password}@postgres:5432/maintidoc_demo",
        "MLFLOW_BACKEND_STORE_URI": (
            f"postgresql+pg8000://maintidoc:{password}@postgres:5432/maintidoc_demo"
        ),
        "GARAGE_RPC_SECRET": secrets.token_hex(32),
        "S3_ACCESS_KEY": "GK" + secrets.token_hex(12),
        "S3_SECRET_KEY": secrets.token_hex(32),
        "S3_BUCKET": "maintidoc",
        "MINIO_IMAGE": "quay.io/minio/aistor/minio",
        "MINIO_LICENSE_FILE": "./secrets/demo/minio.license",
        "MINIO_ROOT_USER": secrets.token_hex(12),
        "MINIO_ROOT_PASSWORD": secrets.token_urlsafe(32),
        "MCP_CLIENT_SECRET": secrets.token_urlsafe(32),
        "APPROVAL_SECRET": secrets.token_urlsafe(32),
    }
    for user in ("TECH_PUMPS", "TECH_COMPRESSORS", "MANAGER_DEMO", "ADMIN_DEMO"):
        values["PASSWORD_" + user] = secrets.token_urlsafe(24)
    env.touch(mode=0o600, exist_ok=False)
    env.write_text("".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8")
    print("Configuration locale créée dans .env.demo. Les mots de passe y sont consultables.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials-only", action="store_true")
    setup(parser.parse_args().credentials_only)
