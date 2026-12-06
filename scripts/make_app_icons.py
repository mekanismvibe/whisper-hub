"""Render the Live app's PNG icons from the favicon's waveform mark.

Run once after changing the mark (needs Pillow, which the hub itself does not use):
    python3 scripts/make_app_icons.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "whisper_hub" / "static" / "icons"
ACCENT = (99, 85, 245, 255)
# The favicon's strokes on its 32-unit grid: (x, half-height) around y = 16.
BARS = [(6.6, 0.0), (10, 5), (14, 9.5), (18, 6.5), (22, 3), (25.8, 0.0)]


def render(size: int, *, rounded: bool, scale: float) -> Image.Image:
    big = size * 4  # draw large, then downsample for smooth edges
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if rounded:
        draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 9 / 32), fill=ACCENT)
    else:
        draw.rectangle((0, 0, big, big), fill=ACCENT)
    unit = big / 32 * scale
    offset = big / 2 - 16 * unit
    width = 2.4 * unit
    for x, half in BARS:
        cx = offset + x * unit
        top = offset + (16 - half) * unit
        bottom = offset + (16 + half) * unit
        draw.rounded_rectangle(
            (cx - width / 2, top - width / 2, cx + width / 2, bottom + width / 2), radius=width / 2, fill="white"
        )
    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render(192, rounded=True, scale=1.0).save(OUT / "app-192.png")
    render(512, rounded=True, scale=1.0).save(OUT / "app-512.png")
    # Maskable: full-bleed background, mark inside the central 80 % safe zone.
    render(512, rounded=False, scale=0.72).save(OUT / "app-maskable-512.png")
    # iOS rounds the corners itself and dislikes transparency.
    render(180, rounded=False, scale=0.8).convert("RGB").save(OUT / "apple-touch-icon.png")


if __name__ == "__main__":
    main()
