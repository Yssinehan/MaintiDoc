"""Read labels, alarm codes and indicator colours on a photo without a vision model."""
import base64
import io
import re

import pytesseract
from PIL import Image, ImageOps
from pytesseract import Output

COLOURS = {"rouge": ((0, 10), (245, 255)), "orange": ((11, 32),), "vert": ((65, 110),)}
CODE = re.compile(r"\b(?:AL|FIG|PROC|DIAG|SAN|DEMO)-[A-Z0-9]+(?:-[A-Z0-9]+)*\b")


def read_text(image: Image.Image) -> str:
    gray = ImageOps.autocontrast(ImageOps.grayscale(image))
    if gray.width < 1200:
        gray = gray.resize((1200, round(gray.height * 1200 / gray.width)))
    words = pytesseract.image_to_data(gray, lang="fra+eng", config="--psm 11", output_type=Output.DICT, timeout=15)
    kept = [
        word.strip() for word, confidence in zip(words["text"], words["conf"], strict=True)
        if float(confidence) >= 60 and len(re.sub(r"\W", "", word)) >= 2
    ]
    return " ".join(kept)[:400]


def indicators(image: Image.Image) -> list[str]:
    """Report one compact bright spot per colour. Cables and coloured panels extend too far."""
    small = image.copy()
    small.thumbnail((480, 480))
    width, height = small.size
    pixels = small.convert("HSV").tobytes()
    found = []
    for name, ranges in COLOURS.items():
        spots = [
            divmod(index // 3, width) for index in range(0, len(pixels), 3)
            if pixels[index + 1] > 150 and pixels[index + 2] > 170
            and any(low <= pixels[index] <= high for low, high in ranges)
        ]
        if len(spots) < 0.0002 * width * height:
            continue
        rows, columns = [row for row, _ in spots], [column for _, column in spots]
        if max(rows) - min(rows) <= 0.12 * height and max(columns) - min(columns) <= 0.12 * width:
            found.append(name)
    return found


def observe(encoded: str) -> str:
    image = Image.open(io.BytesIO(base64.b64decode(encoded, validate=True)))
    if image.width * image.height > 16_000_000:
        raise ValueError("Dimensions d’image hors limites.")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2000, 2000))
    text, colours = read_text(image), indicators(image)
    codes = list(dict.fromkeys(CODE.findall(text.upper())))
    parts = []
    if codes:
        parts.append(f"identifiants lus : {', '.join(codes)}")
    if text:
        parts.append(f"texte lu : « {text[:200]} »")
    if colours:
        parts.append(f"tache lumineuse pouvant être un voyant : {', '.join(colours)}")
    return " ; ".join(parts) or "aucun texte ni voyant reconnu"
