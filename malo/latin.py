import io
import zipfile
from collections.abc import Collection
from itertools import pairwise

from fontTools import subset
from fontTools.misc.transform import Transform
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from .family import Style
from .glyphs import (
    draw_glyphs,
    merge_glyphs,
    set_cell_glyph,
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

BERKELEY_BOX_DRAWING = "─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬╱╲╳"
BERKELEY_ARROWS = "←↑→↓↔↕↖↗↘↙"
BERKELEY_SHAPES = "■▲△▶▷▼▽◀◁◊"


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
        include_copyright(font, source)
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


def copyright_notice(*fonts: TTFont) -> str:
    return " ".join(text for font in fonts if (text := font["name"].getDebugName(0)))


def include_copyright(font: TTFont, source: TTFont) -> None:
    notice = copyright_notice(font, source)
    # getDebugName prefers an earlier macintosh record over the new windows record.
    font["name"].removeNames(nameID=0)
    font["name"].setName(notice, 0, 3, 1, 0x409)


def add_berkeley_symbols(
    font: TTFont, style: Style, grid: Grid, *, symbols: str, cells: Collection[int]
) -> None:
    with TTFont(berkeley_path(Style(bold=style.bold))) as source:
        scale = grid.cell / Grid.of(source).cell
        codes = (*map(ord, symbols), *POWERLINE_SYMBOLS)
        draw_glyphs(font, source, codes, Transform().scale(scale))
        line_box = source["hhea"]
        line_scale = grid.line_height / (line_box.ascent - line_box.descent)
        fill = Transform(scale, 0, 0, line_scale, 0, grid.descent - line_box.descent * line_scale)
        draw_glyphs(font, source, cells, fill)
        include_copyright(font, source)


def load_dejavu_sans_mono(style: Style) -> TTFont:
    release = "dejavu-fonts-ttf-2.37"
    path = download(
        f"https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/{release}.zip",
        f"{release}.zip",
    )
    variant = ("Bold" if style.bold else "") + ("Oblique" if style.italic else "")
    suffix = f"-{variant}" if variant else ""
    with zipfile.ZipFile(path) as archive:
        font = archived_font(archive, f"{release}/ttf/DejaVuSansMono{suffix}.ttf")
    # dejavu builds the combining low lines and overline from the spacing underscores.
    draw_glyphs(font, font, (0x0332, 0x0333, 0x203E), Transform())
    grid = Grid.of(font)
    add_berkeley_symbols(
        font,
        style,
        grid,
        symbols=f"_‗{BERKELEY_ARROWS}{BERKELEY_SHAPES}",
        cells=(*map(ord, BERKELEY_BOX_DRAWING), *BLOCK_ELEMENTS, *POWERLINE_SEPARATORS),
    )
    compose_tab_arrows(font, grid)
    return font


def compose_tab_arrows(font: TTFont, grid: Grid) -> None:
    # berkeley has no tab arrows. pair its arrows with its vertical rule.
    cmap, glyf = unicode_cmap(font), font["glyf"]
    rule = cmap[ord("│")]
    arrow_width = 0.78
    for tab, arrows in (("⇤", "←"), ("⇥", "→"), ("↹", "←→")):
        pen = TTGlyphPen(glyf.glyphs)
        scale, rise = (0.72, 0.42) if tab == "↹" else (1, 0)
        for arrow in arrows:
            name = cmap[ord(arrow)]
            glyph = glyf[name]
            height = glyph.yMax - glyph.yMin
            center = (glyph.yMax + glyph.yMin) / 2
            side = -1 if arrow == "←" else 1
            target = center - side * height * rise
            arrow_x = grid.cell * (1 - arrow_width) if arrow == "←" else 0
            pen.addComponent(name, (arrow_width, 0, 0, scale, arrow_x, target - center * scale))
            rule_scale = height * scale / grid.line_height
            rule_x = side * grid.cell * 0.4
            rule_y = target - grid.midline * rule_scale
            pen.addComponent(rule, (1, 0, 0, rule_scale, rule_x, rule_y))
        set_cell_glyph(font, cmap[ord(tab)], pen.glyph(), grid.cell)


def load_note_mono(style: Style) -> TTFont:
    font = note_font.build(style, monospace=True)
    add_berkeley_symbols(
        font,
        style,
        Grid.of(font),
        symbols=BERKELEY_BOX_DRAWING + "§©®¶฿†‡₹₺₽₿™∂∏∑√∫◊◌\ufffd",
        cells=BLOCK_ELEMENTS,
    )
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
    add_berkeley_symbols(
        font,
        style,
        grid,
        symbols=f"฿{BERKELEY_ARROWS}∏∑∫{BERKELEY_SHAPES}\ufffd",
        cells=POWERLINE_SEPARATORS,
    )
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
