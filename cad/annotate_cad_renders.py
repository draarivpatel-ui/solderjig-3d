#!/usr/bin/env python3
"""Apply the required CAD-render honesty label to the hero PNG."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
LABEL = "CAD RENDER - NOT A PRINTED PART PHOTO"
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def load_font(size):
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def main():
    path = ROOT / "docs" / "render_hero_cad.png"
    if not path.exists():
        raise SystemExit("missing render " + str(path))
    image = Image.open(path).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(30 if image.width >= 1200 else 22)
    bounds = draw.textbbox((0, 0), LABEL, font=font)
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    pad_x = 18
    pad_y = 11
    margin = 26
    x0 = margin
    y1 = image.height - margin
    y0 = y1 - height - 2 * pad_y
    x1 = x0 + width + 2 * pad_x
    draw.rounded_rectangle((x0, y0, x1, y1), radius=8, fill=(5, 9, 15, 226), outline=(255, 139, 61, 255), width=2)
    draw.text((x0 + pad_x, y0 + pad_y - bounds[1]), LABEL, font=font, fill=(255, 255, 255, 255))
    result = Image.alpha_composite(image, overlay).convert("RGB")
    info = PngImagePlugin.PngInfo()
    info.add_text("HonestyLabel", LABEL)
    result.save(path, format="PNG", optimize=True, pnginfo=info)
    print(str(path) + ": CAD render label applied")


if __name__ == "__main__":
    main()
