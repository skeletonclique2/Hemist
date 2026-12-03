"""Branded header cards drawn locally with Pillow (no external API).

Colours follow the Hemist design system (.superdesign/design-system.md).
"""

import io
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

PAPER = "#F2EFE8"
INK = "#181817"
PLUM = "#6F355C"
STONE = "#C8C1B6"
MUTED = "#625E58"

SIZE = (1600, 900)  # 16:9 works for Medium covers and LinkedIn image posts.

# DejaVu ships in the Docker image (fonts-dejavu-core); the others cover local runs.
BOLD_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
REGULAR_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def _font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> List[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit_title(draw: ImageDraw.ImageDraw, title: str, max_width: int, max_lines: int) -> Tuple[ImageFont.FreeTypeFont, List[str]]:
    """Largest font size at which the title fits in max_lines."""
    for size in range(96, 40, -4):
        font = _font(BOLD_FONTS, size)
        lines = _wrap(draw, title, font, max_width)
        if len(lines) <= max_lines:
            return font, lines
    font = _font(BOLD_FONTS, 44)
    lines = _wrap(draw, title, font, max_width)[:max_lines]
    lines[-1] = lines[-1].rstrip(".,;:") + "…"
    return font, lines


def render_header_card(title: str, kicker: str, byline: str) -> bytes:
    """Return a PNG header card: kicker, wrapped title and byline on brand paper."""
    image = Image.new("RGB", SIZE, PAPER)
    draw = ImageDraw.Draw(image)
    width, height = SIZE
    margin = 120

    draw.rectangle([0, 0, 28, height], fill=PLUM)                       # brand band
    draw.line([margin, height - 150, width - margin, height - 150], fill=STONE, width=3)

    kicker_font = _font(BOLD_FONTS, 30)
    draw.text((margin, 120), kicker.upper(), font=kicker_font, fill=PLUM)

    title_font, lines = _fit_title(draw, title, width - 2 * margin, max_lines=4)
    line_height = int(title_font.size * 1.12)
    y = 200
    for line in lines:
        draw.text((margin, y), line, font=title_font, fill=INK)
        y += line_height

    byline_font = _font(REGULAR_FONTS, 32)
    draw.text((margin, height - 115), byline, font=byline_font, fill=MUTED)

    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
