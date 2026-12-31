# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools[woff]"]
# ///
"""Draw the logo and the icon as SVG, from the Japanese font of the web (OFL license).

As drawings they look the same everywhere without loading the whole font (1 MB).
Usage: uv run --script scripts/draw_logo.py
"""

from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONT = Path('web/node_modules/@fontsource/zen-kaku-gothic-new/files')
PUBLIC = Path('web/public')
LAMP, NIGHT = '#ffc93c', '#16232b'
SPACING = 0.94  # Japanese letters come with a lot of air

font = TTFont(FONT/'zen-kaku-gothic-new-japanese-900-normal.woff2')
glyphs, names = font.getGlyphSet(), font.getBestCmap()


def place(text: str) -> tuple[list[tuple[str, float]], tuple[float, float, float, float]]:
    """Return each letter with its position, and the box around all of them."""
    letters, boxes, x = [], [], 0
    for char in text:
        pen = BoundsPen(glyphs)
        glyphs[names[ord(char)]].draw(pen)
        left, bottom, right, top = pen.bounds
        letters.append((names[ord(char)], x))
        boxes.append((x + left, bottom, x + right, top))
        x += glyphs[names[ord(char)]].width * SPACING
    lefts, bottoms, rights, tops = zip(*boxes)
    return letters, (min(lefts), min(bottoms), max(rights), max(tops))


def draw(letters: list[tuple[str, float]], scale: float, x: float, y: float) -> str:
    """SVG path of the letters. Fonts grow upwards and SVG downwards, so it flips them."""
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
    for name, offset in letters:
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + offset * scale, y)))
    return pen.getCommands()


def svg(size: str, content: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size}">{content}</svg>\n'


letters, (left, bottom, right, top) = place('次は？')
scale = 100 / (top - bottom)
path = draw(letters, scale, -left * scale, top * scale)
(PUBLIC/'logo.svg').write_text(
    svg(f'{(right - left) * scale:.0f} 100', f'<path fill="{LAMP}" d="{path}"/>'))

letters, (left, bottom, right, top) = place('次')
scale = 22 / max(right - left, top - bottom)
path = draw(letters, scale, 16 - (left + right) / 2 * scale, 16 + (bottom + top) / 2 * scale)
(PUBLIC/'favicon.svg').write_text(svg('32 32', (
    f'<rect width="32" height="32" rx="7" fill="{NIGHT}"/><path fill="{LAMP}" d="{path}"/>')))
