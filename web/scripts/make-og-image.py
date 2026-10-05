"""Builds the 1200x630 share image (public/og-image.png) with the wordmark as real outlines.

Text is converted to paths from the bundled Cinzel font, so the image looks right without the font
installed anywhere (rsvg-convert, browsers, link-preview services). One-off dev tool, not part of the
build:   pip install fonttools brotli   then   python web/scripts/make-og-image.py <globe.svg>
where <globe.svg> is the tile-less globe written by `node scripts/make-icons.mjs <dir>`.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).parent.parent
FONT = ROOT / "public" / "fonts" / "cinzel-latin.woff2"
OUT_PNG = ROOT / "public" / "og-image.png"

BG, TEXT, ACCENT, ACCENT_BRIGHT = "#2c3930", "#dcd7c9", "#a27b5c", "#c49a78"


def load_font(weight: int) -> TTFont:
    font = TTFont(FONT)
    return instancer.instantiateVariableFont(font, {"wght": weight}) if "fvar" in font else font


def text_path(font: TTFont, text: str, size: float, tracking: float, x: float, y: float) -> tuple[str, float]:
    """SVG path data for `text` with its baseline at y, plus the total advance width."""
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    scale = size / font["head"].unitsPerEm
    pen = SVGPathPen(glyphs)
    cursor = x
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            cursor += size * 0.3
            continue
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
        cursor += glyphs[name].width * scale + tracking * size
    return pen.getCommands(), cursor - x


def fitted(font: TTFont, text: str, tracking: float, width: float) -> float:
    """The font size at which `text` (with its tracking, minus the trailing space) is exactly `width` wide."""
    _, w100 = text_path(font, text, 100, tracking, 0, 0)
    return 100 * width / (w100 - tracking * 100)


def main() -> None:
    globe_svg = Path(sys.argv[1]).read_text()
    inner = globe_svg[globe_svg.index(">") + 1 : globe_svg.rindex("</svg>")]

    bold, light = load_font(700), load_font(500)
    left, right_margin = 575, 70
    col = 1200 - left - right_margin  # the text column; the wordmark, tagline and subline are all fitted to it

    word_track = 0.34
    word_size = fitted(bold, "YEARTH", word_track, col)
    y_d, y_w = text_path(bold, "Y", word_size, word_track, left, 330)
    e_d, _ = text_path(bold, "EARTH", word_size, word_track, left + y_w, 330)
    tag_size = fitted(light, "NAME THE YEAR FROM THE GLOBE", 0.16, col)
    tag_d, _ = text_path(light, "NAME THE YEAR FROM THE GLOBE", tag_size, 0.16, left, 425)
    sub_size = fitted(light, "A DAILY GAME OF BORDERS, NAMES AND HISTORY", 0.16, col)
    sub_d, _ = text_path(light, "A DAILY GAME OF BORDERS, NAMES AND HISTORY", sub_size, 0.16, left, 470)
    url_d, _ = text_path(bold, "YEARTH.FUN", 26, 0.3, left, 545)
    total = col

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <radialGradient id="vg" cx="30%" cy="45%" r="85%"><stop offset="0" stop-color="#3a4a40"/><stop offset="1" stop-color="{BG}"/></radialGradient>
    <linearGradient id="rule" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT}"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#vg)"/>
  <svg x="40" y="75" width="480" height="480" viewBox="0 0 512 512">{inner}</svg>
  <path d="{y_d}" fill="{ACCENT_BRIGHT}"/>
  <path d="{e_d}" fill="{TEXT}"/>
  <rect x="{left}" y="372" width="{total}" height="2" fill="url(#rule)"/>
  <path d="{tag_d}" fill="{TEXT}" fill-opacity=".92"/>
  <path d="{sub_d}" fill="{ACCENT_BRIGHT}"/>
  <path d="{url_d}" fill="{ACCENT_BRIGHT}"/>
</svg>"""
    tmp = OUT_PNG.with_suffix(".svg")
    tmp.write_text(svg)
    subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", str(tmp), "-o", str(OUT_PNG)], check=True)
    tmp.unlink()
    print(f"wrote {OUT_PNG} ({OUT_PNG.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
