import io
import re
from dataclasses import dataclass

import pymupdf
import pytesseract
from PIL import Image, ImageOps
from pytesseract import Output

from core.ingestion.objects import MAX_IMAGE, MAX_PDF

MAX_PAGES = 200
MAX_PIXELS = 16_000_000
MAX_XREFS = 100_000
ACTIVE = re.compile(
    r"/(?:JavaScript|JS|OpenAction|AA|Launch|RichMedia|EmbeddedFiles?|XFA|GoToR|SubmitForm"
    r"|ImportData|Movie|Sound|FileAttachment)(?![A-Za-z0-9])"
)


@dataclass(frozen=True)
class Extracted:
    page: int
    label: str
    bbox: tuple
    kind: str
    text: str
    image: bytes | None = None


def clean_image(blob: bytes) -> bytes:
    if len(blob) > MAX_IMAGE:
        raise ValueError("Image trop volumineuse.")
    with Image.open(io.BytesIO(blob), formats=("JPEG", "PNG", "WEBP")) as image:
        if image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Dimensions ou format d’image non pris en charge.")
        clean = ImageOps.exif_transpose(image).convert("RGB")
        output = io.BytesIO()
        clean.save(output, "JPEG", quality=90)
        return output.getvalue()


def validate(document: pymupdf.Document) -> None:
    if document.needs_pass or document.page_count < 1 or document.page_count > MAX_PAGES:
        raise ValueError("PDF protégé ou nombre de pages invalide.")
    if document.xref_length() > MAX_XREFS or document.embfile_count():
        raise ValueError("Structure PDF hors limites.")
    for xref in range(1, document.xref_length()):
        content = document.xref_object(xref)
        # PDF names may escape an individual byte as #xx.
        names = re.sub(r"#([0-9a-fA-F]{2})", lambda m: chr(int(m[1], 16)), content)
        if ACTIVE.search(names):
            raise ValueError("Contenu PDF actif ou pièce jointe détectés.")


def raster(page, clip=None, scale: float = 2.0) -> pymupdf.Pixmap:
    rect = page.rect if clip is None else page.rect & clip
    if rect.is_empty or rect.get_area() * scale**2 > MAX_PIXELS:
        raise ValueError("Page ou figure hors limites de rendu.")
    return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip, alpha=False)


def page_image(blob: bytes, number: int, bbox: list[float]) -> bytes:
    """Render one source page with the cited area outlined."""
    with pymupdf.open(stream=blob, filetype="pdf") as document:
        page = document[number - 1]
        page.draw_rect(pymupdf.Rect(bbox) + (-3, -3, 3, 3), color=(0.85, 0.35, 0.05), width=1.5)
        return raster(page, scale=1.6).tobytes("jpeg")


def ocr(page) -> list[tuple]:
    pixmap = raster(page)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    words = pytesseract.image_to_data(image, lang="fra+eng", output_type=Output.DICT, timeout=20)
    lines: dict[tuple, list] = {}
    for i, text in enumerate(words["text"]):
        if text.strip() and float(words["conf"][i]) >= 0:
            key = (words["block_num"][i], words["par_num"][i], words["line_num"][i])
            x, y, width, height = (words[k][i] for k in ("left", "top", "width", "height"))
            rect = pymupdf.Rect(x / 2, y / 2, (x + width) / 2, (y + height) / 2)
            # The raster follows page rotation. Store boxes in the unrotated PDF coordinate space.
            lines.setdefault(key, []).append((text.strip(), rect * page.derotation_matrix))
    results = []
    for line in lines.values():
        rect = pymupdf.Rect(line[0][1])
        for _, word in line[1:]:
            rect.include_rect(word)
        results.append((tuple(rect), " ".join(text for text, _ in line)))
    if not results:
        raise ValueError("La page scannée ne contient aucun texte OCR exploitable.")
    return results


def join_lines(blocks: list[tuple]) -> list[tuple]:
    """Rebuild paragraphs from PDFs that store each printed line as a separate block."""
    joined: list[tuple] = []
    height = 0.0
    for box, text in blocks:
        single = "\n" not in text
        size = box[3] - box[1]
        if joined and single and height:
            previous, before = joined[-1]
            if (
                abs(previous[0] - box[0]) <= 2 and abs(size - height) <= height * .1
                and -height * .3 <= box[1] - previous[3] <= height * .6
                and previous[2] - previous[0] >= 300 and len(before) + len(text) < 1100
            ):
                area = (min(previous[0], box[0]), previous[1], max(previous[2], box[2]), box[3])
                joined[-1] = (area, f"{before} {text}")
                continue
        joined.append((box, text))
        height = size if single else 0.0
    return joined


def extract_pdf(blob: bytes) -> list[Extracted]:
    if len(blob) > MAX_PDF or not blob.startswith(b"%PDF-"):
        raise ValueError("Type ou taille PDF invalide.")
    elements = []
    with pymupdf.open(stream=blob, filetype="pdf") as document:
        validate(document)
        for page in document:
            number = page.number + 1
            label = page.get_label() or str(number)
            blocks = join_lines([
                (tuple(block[:4]), block[4].strip()) for block in page.get_text("blocks")
                if block[6] == 0 and block[4].strip()
            ])
            use_ocr = sum(len(text) for _, text in blocks) < 32
            for area, text in (ocr(page) if use_ocr else blocks):
                for offset in range(0, len(text), 1800):
                    elements.append(Extracted(
                        number, label, area, "ocr" if use_ocr else "text", text[offset:offset+1800],
                    ))
            for table in page.find_tables().tables:
                elements.append(Extracted(number, label, tuple(table.bbox), "table", table.to_markdown()))
            figures = []
            for item in page.get_image_info(hashes=False, xrefs=True):
                if item["width"] >= 64 and item["height"] >= 64:
                    figures.append((pymupdf.Rect(item["bbox"]), item["xref"]))
            for box in page.cluster_drawings():
                if box.width >= 80 and box.height >= 50 and not any(
                    (box & area).get_area() > box.get_area() * .7 for area, _ in figures
                ):
                    figures.append((box, 0))
            for area, xref in figures[:32]:
                original = document.extract_image(xref) if xref else None
                image = original["image"] if original else None
                try:
                    image = clean_image(image) if image else None
                except (OSError, ValueError):
                    image = None
                if image is None:
                    image = raster(page, area * page.rotation_matrix).tobytes("jpeg")
                caption = next(
                    (text for box, text in blocks
                     if 0 <= box[1] - area.y1 <= 40
                     and text.lower().startswith(("fig.", "fig-", "figure", "schéma"))),
                    "",
                )
                elements.append(Extracted(number, label, tuple(area), "figure", caption, image))
            if len(elements) > 15_000:
                raise ValueError("Nombre maximal d’éléments PDF dépassé.")
    return elements
