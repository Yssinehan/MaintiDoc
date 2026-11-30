"""Create a page-only copy of the supplied SAN manual for local ingestion."""
import argparse
import hashlib
from pathlib import Path

import pymupdf

from core.ingestion.extract import validate

DEFAULT_SOURCE = Path("docs/MaintiDoc_SAN/Manuel_Maintenance_SAN_Projet_Integrateur.pdf")
DEFAULT_TARGET = Path("data/processed/san/Manuel_Maintenance_SAN_pages.pdf")


def page_copy(path: Path) -> bytes:
    with pymupdf.open(path) as source, pymupdf.open() as destination:
        if source.embfile_names() != ["Content Credentials"]:
            raise ValueError("Vérifier les pièces jointes du manuel avant de préparer la copie.")
        destination.insert_pdf(source, links=False, annots=False, widgets=False)
        labels = source.get_page_labels()
        if labels:
            destination.set_page_labels(labels)
        copy = destination.tobytes(garbage=4, deflate=True)
    with pymupdf.open(stream=copy, filetype="pdf") as document:
        validate(document)
    return copy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_TARGET)
    args = parser.parse_args()
    copy = page_copy(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(copy)
    print(f"Original SHA-256 {hashlib.sha256(args.source.read_bytes()).hexdigest()}")
    print(f"Copie SHA-256 {hashlib.sha256(copy).hexdigest()}")
    print(f"PDF à importer : {args.output}")


if __name__ == "__main__":
    main()
