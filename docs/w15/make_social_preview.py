"""Render the Tempo GitHub social preview (1280x640 PNG).

Local documentation tooling only; requires Pillow (``pip install pillow``).
Run from the repository root:

    python docs/w15/make_social_preview.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 640
GROUND = (9, 9, 13)
SURFACE = (16, 16, 24)
INK = (244, 243, 248)
MUTED = (164, 162, 186)
SUBTLE = (136, 134, 160)
ACCENT = (124, 58, 237)
ACCENT_SOFT = (167, 139, 250)
ACCENT_BRIGHT = (196, 181, 253)
MARK_BG = (18, 17, 29)
MARK_BORDER = (91, 56, 184)

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "social-preview.png"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(str(Path(r"C:\Windows\Fonts") / name), size)


def main() -> None:
    image = Image.new("RGB", (W, H), GROUND)
    draw = ImageDraw.Draw(image, "RGBA")

    # Soft violet field on the right.
    for radius, alpha in ((420, 18), (320, 22), (220, 28)):
        draw.ellipse(
            (W - radius - 40, H // 2 - radius, W - 40 + radius, H // 2 + radius),
            fill=(*ACCENT, alpha),
        )

    # Ground-to-surface vertical wash.
    for y in range(H):
        alpha = int(26 * (y / H))
        draw.line([(0, y), (W, y)], fill=(*SURFACE, alpha))

    # Tempo mark, 168 px, at the right.
    size, x0, y0 = 168, W - 168 - 96, H // 2 - 84
    scale = size / 32
    draw.rounded_rectangle(
        (x0, y0, x0 + size, y0 + size),
        radius=7.5 * scale,
        fill=MARK_BG,
        outline=MARK_BORDER,
        width=max(1, int(1.25 * scale)),
    )
    line_y = y0 + 16 * scale
    draw.line(
        [(x0 + 5 * scale, line_y), (x0 + 27 * scale, line_y)],
        fill=(*ACCENT_SOFT, 82),
        width=max(1, int(scale)),
    )
    draw.rounded_rectangle(
        (x0 + 7 * scale, y0 + 13 * scale, x0 + 10.2 * scale, y0 + 23 * scale),
        radius=1.6 * scale,
        fill=(124, 107, 168),
    )
    draw.rounded_rectangle(
        (x0 + 14.2 * scale, y0 + 6.8 * scale, x0 + 17.8 * scale, y0 + 25.2 * scale),
        radius=1.8 * scale,
        fill=ACCENT_SOFT,
    )
    draw.rounded_rectangle(
        (x0 + 21.8 * scale, y0 + 10.2 * scale, x0 + 25 * scale, y0 + 21.8 * scale),
        radius=1.6 * scale,
        fill=ACCENT_BRIGHT,
    )

    left = 96
    draw.text((left, 168), "Tempo", font=font(112, bold=True), fill=INK)
    draw.text(
        (left + 4, 300),
        "The right move, at the right time.",
        font=font(40),
        fill=ACCENT_SOFT,
    )
    draw.line([(left + 4, 372), (left + 84, 372)], fill=(*ACCENT, 255), width=4)
    draw.text(
        (left + 4, 402),
        "Adaptive deal intelligence for creator\u2013brand partnerships",
        font=font(26),
        fill=MUTED,
    )
    draw.text(
        (left + 4, 500),
        "OVO Hack 48  \u00b7  Track 3  \u00b7  Simulated, human-reviewed prototype",
        font=font(20),
        fill=SUBTLE,
    )

    image.save(OUT, "PNG", optimize=True)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
