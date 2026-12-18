import io
import zipfile
from collections.abc import Collection
from itertools import pairwise
from types import SimpleNamespace

from fontTools import subset
from fontTools.misc.transform import Transform
from fontTools.pens.cu2quPen import Cu2QuPointPen
from fontTools.pens.ttGlyphPen import TTGlyphPointPen
from fontTools.ttLib import TTFont
from fontTools.ufoLib.glifLib import readGlyphFromString
from fontTools.varLib import instancer

from .family import Style
from .glyphs import (
    draw_glyphs,
    merge_glyphs,
    transform_anchors,
    transform_glyphs,
    unicode_cmap,
)
from .grid import ITALIC_ANGLE, Grid
from .note import font as note_font
from .paths import UPSTREAM
from .upstream import berkeley_path, download, fetch_release

BOX_DRAWING = range(0x2500, 0x2580)
BLOCK_ELEMENTS = range(0x2580, 0x25A0)
POWERLINE_SEPARATORS = range(0xE0B0, 0xE0B4)
POWERLINE_SYMBOLS = range(0xE0A0, 0xE0A4)
CELL_ALIGNED = (*BOX_DRAWING, *BLOCK_ELEMENTS, *POWERLINE_SEPARATORS)


def archived_font(archive: zipfile.ZipFile, member: str) -> TTFont:
    return TTFont(io.BytesIO(archive.read(member)))


def load_meslo(style: Style) -> TTFont:
    version = "v1.2.1"
    release = download(
        f"https://github.com/andreberg/Meslo-Font/raw/{version}"
        f"/dist/{version}/Meslo%20LG%20{version}.zip",
        f"meslo-lg-{version}.zip",
    )
    prefix = f"Meslo LG {version}/MesloLGM-"
    with zipfile.ZipFile(release) as archive:
        font = archived_font(archive, f"{prefix}{style.slug}.ttf")
        if style.bold:
            # meslo bold has no box drawing; regular's upright glyphs share its fpgm and prep.
            regular = archived_font(archive, f"{prefix}Regular.ttf")
            merge_glyphs(font, regular, BOX_DRAWING)
    return font


def load_malokeley(style: Style) -> TTFont:
    font = TTFont(berkeley_path(style, bold_variant="ExtraBold"))
    cmap = unicode_cmap(font)
    scale_tittles(font, {cmap[ord(letter)] for letter in "ij"}, 0.8)
    grid = Grid.of(font)
    scale = 600 / grid.cell
    # berkeley slants from the baseline.
    slant = Transform(1, 0, grid.slant, 1, 0, 0)
    stretch = slant.scale(scale, 1).transform(slant.inverse())
    transform_glyphs(font, stretch)
    transform_anchors(font, stretch)
    hmtx = font["hmtx"]
    hmtx.metrics = {
        name: (round(advance * scale), lsb) for name, (advance, lsb) in hmtx.metrics.items()
    }
    return font


def pin_axes(font: TTFont, **axes: float) -> None:
    instancer.instantiateVariableFont(font, axes, inplace=True)
    # the instancer leaves an incomplete STAT table on pinned axes.
    del font["STAT"]
    font["name"].removeUnusedNames(font)


def drop_features(font: TTFont, dropped: set[str]) -> None:
    features = {
        record.FeatureTag
        for table in ("GSUB", "GPOS")
        for record in font[table].table.FeatureList.FeatureRecord
    }
    options = subset.Options(
        layout_features=sorted(features - dropped),
        name_IDs=["*"],
        glyph_names=True,
        notdef_outline=True,
        passthrough_tables=True,
    )
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=unicode_cmap(font))
    subsetter.subset(font)


def load_geist_mono(style: Style) -> TTFont:
    release = fetch_release("vercel/geist-font", "geist-font-{tag}.zip")
    variant = "-Italic" if style.italic else ""
    with zipfile.ZipFile(release) as archive:
        font = archived_font(archive, f"geist-font/GeistMono/variable/GeistMono{variant}[wght].ttf")
    pin_axes(font, wght=style.weight if style.bold else 420)
    # coding ligatures in ss11 draw several characters in one cell.
    drop_features(font, {"ss11"})
    return font


def load_maple_mono(style: Style) -> TTFont:
    variant = "-Italic" if style.italic else ""
    font = TTFont(UPSTREAM / f"MapleMonoNL{variant}[wght].ttf")
    pin_axes(font, wght=style.weight)
    return font


def load_openmono(style: Style) -> TTFont:
    version = "v1.002"
    font = TTFont(
        download(
            f"https://github.com/anomalyco/openmono/raw/{version}"
            f"/fonts/OpenMonoNerd/ttf/OpenMonoNerd-{style.slug}.ttf",
            f"OpenMonoNerd-{version}-{style.slug}.ttf",
        )
    )
    gsub, glyf, hmtx = font["GSUB"].table, font["glyf"], font["hmtx"]
    lookups: dict[str, set[int]] = {}
    for record in gsub.FeatureList.FeatureRecord:
        lookups.setdefault(record.FeatureTag, set()).update(record.Feature.LookupListIndex)
    # cv01 is the zero with a tall slash.
    for index in lookups["cv01"]:
        for subtable in gsub.LookupList.Lookup[index].SubTable:
            for default, alternate in subtable.mapping.items():
                glyf[default], hmtx[default] = glyf[alternate], hmtx[alternate]
    # the ligature sets for each programming language reuse lookups of calt.
    drop_features(font, {"cv01"} | {tag for tag, used in lookups.items() if used & lookups["calt"]})
    cmap = unicode_cmap(font)
    dotted = {cmap[ord(letter)] for letter in "ijįɨɉʝϳіјḭịĳᶖ"}
    # turkic text and the wide forms substitute copies of these letters.
    for lookup in font["GSUB"].table.LookupList.Lookup:
        if lookup.LookupType == 1:
            for subtable in lookup.SubTable:
                dotted |= {subtable.mapping[name] for name in dotted & subtable.mapping.keys()}
    scale_tittles(font, dotted, 0.8)
    with TTFont(berkeley_path(style)) as source:
        grid = Grid.of(source)
        # berkeley slants from the baseline; openmono slants from mid-cap height.
        dx = (Grid.of(font).cell - grid.cell) / 2 + grid.shear.dx
        draw_glyphs(font, source, [ord("`")], Transform().translate(dx))
        font["name"].setName(copyright_notice(font, source), 0, 3, 1, 0x409)
    return font


def scale_tittles(font: TTFont, dotted: set[str], scale: float) -> None:
    glyf = font["glyf"]
    x_height = font["OS/2"].sxHeight
    for name in dotted:
        glyph = glyf[name]
        for start, stop in pairwise([0, *(end + 1 for end in glyph.endPtsOfContours)]):
            xs, ys = zip(*glyph.coordinates[start:stop])
            if min(ys) > x_height:
                cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                glyph.coordinates[start:stop] = [
                    (round(cx + (x - cx) * scale), round(cy + (y - cy) * scale))
                    for x, y in zip(xs, ys)
                ]
        glyph.recalcBounds(glyf)


def load_hack(style: Style) -> TTFont:
    release = fetch_release("source-foundry/Hack", "Hack-{tag}-ttf.zip")
    with zipfile.ZipFile(release) as archive:
        font = archived_font(archive, f"ttf/Hack-{style.slug}.ttf")
    commit = "9fab7328cfc208046cb7f3d713ec97a724d8219a"
    designs = download(
        f"https://github.com/source-foundry/alt-hack/archive/{commit}.zip",
        f"alt-hack-{commit}.zip",
    )
    with zipfile.ZipFile(designs) as archive:
        glif = archive.read(
            f"alt-hack-{commit}/glyphs/u0030-forwardslash/{style.slug.lower()}/zero.glif"
        )
    source = SimpleNamespace()
    pen = TTGlyphPointPen(None)
    readGlyphFromString(glif, source, Cu2QuPointPen(pen, max_err=1))
    glyph = pen.glyph()
    glyf = font["glyf"]
    glyph.recalcBounds(glyf)
    name = unicode_cmap(font)[ord("0")]
    glyf[name] = glyph
    font["hmtx"][name] = (source.width, glyph.xMin)
    return font


def copyright_notice(*fonts: TTFont) -> str:
    return " ".join(text for font in fonts if (text := font["name"].getDebugName(0)))


def add_berkeley_symbols(
    font: TTFont, style: Style, grid: Grid, cells: range, symbols: Collection[int]
) -> None:
    source = TTFont(berkeley_path(Style(bold=style.bold)))
    scale = grid.cell / Grid.of(source).cell
    draw_glyphs(font, source, symbols, Transform(scale, 0, 0, scale, 0, 0))
    line_box = source["hhea"]
    line_scale = grid.line_height / (line_box.ascent - line_box.descent)
    fill = Transform(scale, 0, 0, line_scale, 0, grid.descent - line_box.descent * line_scale)
    draw_glyphs(font, source, cells, fill)
    font["name"].setName(copyright_notice(font, source), 0, 3, 1, 0x409)


def load_note_mono(style: Style) -> TTFont:
    font = note_font.build(style, monospace=True)
    symbols = (
        *map(ord, "─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬╱╲╳"),
        *map(ord, "§©®¶฿†‡₹₺₽₿™∂∏∑√∫◊◌\ufffd"),
        *POWERLINE_SYMBOLS,
    )
    add_berkeley_symbols(font, style, Grid.of(font), BLOCK_ELEMENTS, symbols)
    return font


def load_noto_sans_mono(style: Style) -> TTFont:
    tag = "NotoSansMono-v2.014"
    release = download(
        f"https://github.com/notofonts/latin-greek-cyrillic/releases/download/{tag}/{tag}.zip",
        f"{tag}.zip",
    )
    with zipfile.ZipFile(release) as archive:
        font = archived_font(archive, "NotoSansMono/unhinted/variable/NotoSansMono[wdth,wght].ttf")
    pin_axes(font, wght=style.weight if style.bold else 420, wdth=100)
    if style.italic:
        font["post"].italicAngle = -ITALIC_ANGLE
    grid = Grid.of(font)
    symbols = (*map(ord, "฿←↑→↓↔↕↖↗↘↙∏∑∫■▲△▶▷▼▽◀◁◊\ufffd"), *POWERLINE_SYMBOLS)
    add_berkeley_symbols(font, style, grid, POWERLINE_SEPARATORS, symbols)
    align_noto_operators(font, grid)
    if style.italic:
        slant_noto(font, grid)
    return font


def align_noto_operators(font: TTFont, grid: Grid) -> None:
    cmap, glyf = unicode_cmap(font), font["glyf"]
    x_glyph = glyf[cmap[ord("x")]]
    op_mid = ((x_glyph.yMin + x_glyph.yMax) / 2 + grid.midline) / 2
    # noto sans mono sets horizontal arrows near the baseline and `-` below `=<>+`.
    shifted = {cmap[cp] for cp in (*range(0x2190, 0x2200), *map(ord, "-=<>+")) if cp in cmap}
    for name in shifted:
        glyph = glyf[name]
        dy = round(op_mid - (glyph.yMin + glyph.yMax) / 2)
        glyph.coordinates.translate((0, dy))
        glyph.recalcBounds(glyf)
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite() and any(c.glyphName in shifted for c in glyph.components):
            glyph.recalcBounds(glyf)


def slant_noto(font: TTFont, grid: Grid) -> None:
    cmap = unicode_cmap(font)
    upright = frozenset(cmap[cp] for cp in CELL_ALIGNED)
    shear = grid.shear
    transform_glyphs(font, shear, skip=upright)
    transform_anchors(font, shear)
    grid.set_caret(font)
