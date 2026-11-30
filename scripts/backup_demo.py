"""Cold, consistent snapshot for the Garage demonstration deployment."""
import argparse
import hashlib
import json
import re
import subprocess
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {
    "postgres": ["/var/lib/postgresql/maintidoc-data"],
    "qdrant": ["/qdrant/storage"],
    "object-storage": ["/var/lib/garage"],
}
FILES = ("docker-compose.cpu.yml", "docker-compose.garage.yml")


def command(*args, **kwargs):
    return subprocess.run(["docker", *args], cwd=ROOT, check=True, timeout=240, **kwargs)


def compose(project, use_application, mlflow, *args, **kwargs):
    files = [*FILES]
    if use_application:
        files.append("docker-compose.application.yml")
    if mlflow:
        files.append("docker-compose.mlflow.yml")
    config = [part for file in files for part in ("-f", file)]
    return command("compose", "-p", project, "--env-file", ".env.demo", *config, *args, **kwargs)


def image(container):
    return command("inspect", "--format", "{{.Image}}", container, capture_output=True, text=True).stdout.strip()


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def container(project, use_application, mlflow, service):
    result = compose(project, use_application, mlflow, "ps", "-a", "-q", service, capture_output=True, text=True)
    identifiers = result.stdout.split()
    if len(identifiers) != 1:
        raise ValueError(f"Conteneur attendu pour {service}.")
    return identifiers[0]


def backup(path, application, mlflow):
    project = "maintidoc-demo"
    path.mkdir(parents=True, exist_ok=False)
    sources = SOURCES | ({"mlflow": ["/mlflow"]} if mlflow else {})
    compose(project, application, mlflow, "stop")
    artifacts = []
    for service, paths in sources.items():
        id_ = container(project, application, mlflow, service)
        for index, source in enumerate(paths):
            filename = f"{service}-{index}.tar"
            target = path / filename
            with target.open("wb") as archive:
                command("cp", "-a", f"{id_}:{source}/.", "-", stdout=archive)
            artifacts.append({
                "service": service, "source": source, "image_id": image(id_),
                "filename": filename, "sha256": sha(target),
            })
    (path / "manifest.json").write_text(json.dumps({
        "runtime": application, "mlflow": mlflow, "artifacts": artifacts,
    }, indent=2), encoding="utf-8")
    print("Sauvegarde créée. Redémarrez le projet avec la commande de démarrage habituelle.")


def restore(path, project):
    if not re.fullmatch(r"maintidoc-restore-[a-z0-9]+", project):
        raise ValueError("Utilisez un nom de projet maintidoc-restore-<identifiant>.")
    filters = ("--filter", "label=com.docker.compose.project=" + project, "--quiet")
    volumes = command("volume", "ls", *filters, capture_output=True, text=True)
    containers = command("ps", "--all", *filters, capture_output=True, text=True)
    if volumes.stdout.strip() or containers.stdout.strip():
        raise ValueError("Le projet de restauration existe déjà.")
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    mlflow = manifest["mlflow"]
    sources = SOURCES | ({"mlflow": ["/mlflow"]} if mlflow else {})
    expected = {(service, f"{service}-{i}.tar", source)
                for service, paths in sources.items() for i, source in enumerate(paths)}
    items = manifest["artifacts"]
    if {(item["service"], item["filename"], item["source"]) for item in items} != expected:
        raise ValueError("Manifeste de sauvegarde invalide.")
    for item in items:
        if sha(path / item["filename"]) != item["sha256"]:
            raise ValueError("Empreinte d’archive incorrecte.")
    compose(project, False, mlflow, "create")
    for item in items:
        id_ = container(project, False, mlflow, item["service"])
        if image(id_) != item["image_id"]:
            raise ValueError("L’image locale diffère de celle de la sauvegarde.")
        # PostgreSQL creates PGDATA on its first start. Copy the directory into its
        # pre-existing mounted parent instead of writing into a non-existent directory.
        destination = item["source"]
        if item["service"] == "postgres":
            parent = str(Path(destination).parent).replace("\\", "/")
            temporary = path / (uuid.uuid4().hex + ".tar")
            archive_with_prefix(path / item["filename"], temporary, "maintidoc-data")
            try:
                with temporary.open("rb") as archive:
                    command("cp", "-a", "-", f"{id_}:{parent}", stdin=archive)
            finally:
                temporary.unlink(missing_ok=True)
        else:
            with (path / item["filename"]).open("rb") as archive:
                command("cp", "-a", "-", f"{id_}:{destination}", stdin=archive)
    compose(project, False, mlflow, "up", "-d", "--wait", "--wait-timeout", "150")
    print(f"Données restaurées dans le projet isolé {project}.")


def archive_with_prefix(source, target, prefix):
    import tarfile

    with tarfile.open(source, "r") as original, tarfile.open(target, "w") as archive:
        for item in original:
            normalized = item.name.removeprefix("./").strip("/")
            if ".." in normalized.split("/") or item.issym() or item.islnk():
                raise ValueError("Entrée d’archive inattendue.")
            item.name = f"{prefix}/{normalized}" if normalized and normalized != "." else prefix
            archive.addfile(item, original.extractfile(item) if item.isfile() else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("backup")
    save.add_argument("directory", type=Path)
    save.add_argument("--application", action="store_true")
    save.add_argument("--mlflow", action="store_true")
    load = commands.add_parser("restore")
    load.add_argument("directory", type=Path)
    load.add_argument("project")
    args = parser.parse_args()
    if args.command == "backup":
        backup(args.directory.resolve(), args.application, args.mlflow)
    else:
        restore(args.directory.resolve(), args.project)


if __name__ == "__main__":
    main()
