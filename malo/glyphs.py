from collections.abc import Collection

from fontTools.misc.transform import Transform
from fontTools.pens.filterPen import DecomposingFilterPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables, otTraverse
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates


def unicode_cmap(font: TTFont) -> dict[int, str]:
    cmap = font.getBestCmap()
    assert cmap is not None, "every source font maps unicode"
    return cmap


def transform_glyphs(
    font: TTFont, transform: Transform, skip: frozenset[str] = frozenset()
) -> None:
    glyf, hmtx = font["glyf"], font["hmtx"]
    linear = Transform(*transform[:4], 0, 0)
    inverse = linear.inverse()
    names = [name for name in font.getGlyphOrder() if name not in skip]
    for name in names:
        glyph = glyf[name]
        if glyph.isComposite():
            for component in glyph.components:
                x, y = linear.transformPoint((component.x, component.y))
                component.x, component.y = round(x), round(y)
                if hasattr(component, "transform"):
                    (xx, xy), (yx, yy) = component.transform
                    own = linear.transform(Transform(xx, xy, yx, yy, 0, 0)).transform(inverse)
                    component.transform = [[own.xx, own.xy], [own.yx, own.yy]]
        elif glyph.numberOfContours > 0:
            points = transform.transformPoints(glyph.coordinates)
            glyph.coordinates = GlyphCoordinates([(round(x), round(y)) for x, y in points])
    for name in names:
        glyph = glyf[name]
        if glyph.numberOfContours != 0:
            glyph.recalcBounds(glyf)
            hmtx[name] = (hmtx[name][0], glyph.xMin)


def transform_anchors(font: TTFont, transform: Transform) -> None:
    for path in otTraverse.dfs_base_table(font["GPOS"].table):
        anchor = path[-1].value
        if isinstance(anchor, otTables.Anchor):
            x, y = transform.transformPoint((anchor.XCoordinate, anchor.YCoordinate))
            anchor.XCoordinate, anchor.YCoordinate = round(x), round(y)


def register_glyphs(font: TTFont, added: dict[int, str], order: list[str]) -> None:
    font.setGlyphOrder(order)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(added)


def set_cell_glyph(font: TTFont, name: str, glyph: Glyph, cell: int) -> None:
    glyf = font["glyf"]
    glyph.recalcBounds(glyf)
    glyf[name] = glyph
    font["hmtx"][name] = (cell, glyph.xMin)


def draw_glyphs(
    font: TTFont, source: TTFont, unicodes: Collection[int], transform: Transform
) -> None:
    cmap, source_cmap, outlines = unicode_cmap(font), unicode_cmap(source), source.getGlyphSet()
    added = {cp: f"uni{cp:04X}" for cp in unicodes if cp not in cmap}
    cell = font["hmtx"][cmap[32]][0]
    if added:
        register_glyphs(font, added, font.getGlyphOrder() + list(added.values()))
    for cp in unicodes:
        outline = outlines[source_cmap[cp]]
        pen = TTGlyphPen(None)
        outline.draw(
            DecomposingFilterPen(TransformPen(pen, transform), outlines, reverseFlipped=True)
        )
        set_cell_glyph(font, cmap[cp], pen.glyph(), cell)


def merge_glyphs(latin: TTFont, source: TTFont, unicodes: Collection[int] | None = None) -> None:
    added = {}
    renamed = {}
    taken = set(latin.getGlyphOrder())
    for codepoint, glyph in sorted(unicode_cmap(source).items()):
        if unicodes is not None and codepoint not in unicodes:
            continue
        name = f"uni{codepoint:04X}"
        added[codepoint] = renamed.setdefault(glyph, f"{name}.cjk" if name in taken else name)
    glyph_order = latin.getGlyphOrder() + list(renamed.values())
    # read before setGlyphOrder, which extends the glyph order hdmx and LTSH decompile against.
    if "hdmx" in latin:
        upem, hdmx = latin["head"].unitsPerEm, latin["hdmx"].hdmx
        for ppem, widths in hdmx.items():
            hdmx[ppem] = dict(widths) | {
                new: round(source["hmtx"][old][0] * ppem / upem) for old, new in renamed.items()
            }
    if "LTSH" in latin:
        source_y_pels = source["LTSH"].yPels if "LTSH" in source else {}
        latin["LTSH"].yPels.update({new: source_y_pels.get(old, 1) for old, new in renamed.items()})
    for old, new in renamed.items():
        latin["glyf"][new] = source["glyf"][old]
        latin["hmtx"][new] = source["hmtx"][old]
    register_glyphs(latin, added, glyph_order)
    latin["OS/2"].recalcUnicodeRanges(latin)
    latin["OS/2"].recalcCodePageRanges(latin)
