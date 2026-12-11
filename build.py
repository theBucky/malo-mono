"""Build the Malo fonts: latin monospace glyphs with WenYuan Sans SC CJK glyphs at 2:1 width."""

import argparse
import importlib
import io
import json
import math
import shutil
import sys
import urllib.request
import zipfile
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Self

from fontTools import subset
from fontTools.misc.transform import Transform
from fontTools.pens.cu2quPen import Cu2QuPointPen
from fontTools.pens.filterPen import DecomposingFilterPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen, TTGlyphPointPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.ttLib.tables import otTables, otTraverse
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ufoLib.glifLib import readGlyphFromString
from fontTools.varLib import instancer

ROOT = Path(__file__).parent
UPSTREAM = ROOT / "sources" / "upstream"
CACHE = ROOT / "build"
OUTPUT = ROOT / "fonts"

VERSION = "0.1"

CJK_SCALE = 0.95
LINE_HEIGHT = 1.36
# ghostty draws box drawing itself, with lines as thick as the underline.
UNDERLINE_THICKNESS = 0.1

BOX_DRAWING = range(0x2500, 0x2580)
POWERLINE_SEPARATORS = range(0xE0B0, 0xE0B4)
CELL_ALIGNED = (*BOX_DRAWING, *range(0x2580, 0x25A0), *POWERLINE_SEPARATORS)
CJK_RANGES = (
    (0x2460, 0x24FF),
    (0x2E80, 0x2EFF),
    (0x2F00, 0x2FDF),
    (0x2FF0, 0x2FFF),
    (0x3000, 0x303F),
    (0x3040, 0x30FF),
    (0x3100, 0x312F),
    (0x31A0, 0x31EF),
    (0x3200, 0x33FF),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0xFE30, 0xFE6F),
    (0xFF00, 0xFFEF),
)


@dataclass(frozen=True)
class Style:
    name: str
    weight: int
    cjk_weight: int
    italic: bool

    @property
    def bold(self) -> bool:
        return self.weight >= 700

    @property
    def slug(self) -> str:
        return self.name.replace(" ", "")


STYLES = (
    Style("Regular", weight=400, cjk_weight=425, italic=False),
    Style("Italic", weight=400, cjk_weight=425, italic=True),
    Style("Bold", weight=700, cjk_weight=700, italic=False),
    Style("Bold Italic", weight=700, cjk_weight=700, italic=True),
)


@dataclass(frozen=True)
class Grid:
    upem: int
    cell: int
    midline: float
    slant: float

    @property
    def line_height(self) -> int:
        return round(LINE_HEIGHT * self.upem)

    @property
    def ascent(self) -> int:
        return round(self.midline + self.line_height / 2)

    @property
    def descent(self) -> int:
        return self.ascent - self.line_height

    @property
    def shear(self) -> Transform:
        return Transform(1, 0, self.slant, 1, -self.slant * self.midline, 0)

    @classmethod
    def of(cls, latin: TTFont) -> Self:
        cmap = unicode_cmap(latin)
        cap = latin["glyf"][cmap[ord("H")]]
        return cls(
            upem=latin["head"].unitsPerEm,
            cell=latin["hmtx"][cmap[ord(" ")]][0],
            midline=(cap.yMin + cap.yMax) / 2,
            slant=math.tan(math.radians(-latin["post"].italicAngle)),
        )


def download(url: str, name: str) -> Path:
    dest = CACHE / name
    if not dest.exists():
        print(f"download {url}")
        CACHE.mkdir(exist_ok=True)
        urllib.request.urlretrieve(url, dest)
    return dest


def fetch_release(repo: str, asset: str) -> Path:
    name = asset.format(tag="latest")
    if (dest := CACHE / name).exists():
        return dest
    latest = f"https://api.github.com/repos/{repo}/releases/latest"
    with urllib.request.urlopen(latest) as response:
        tag = json.load(response)["tag_name"]
    return download(
        f"https://github.com/{repo}/releases/download/{tag}/{asset.format(tag=tag)}", name
    )


def unicode_cmap(font: TTFont) -> dict[int, str]:
    cmap = font.getBestCmap()
    assert cmap is not None, "every source font maps unicode"
    return cmap


def load_meslo(style: Style) -> TTFont:
    version = "v1.2.1"
    release = download(
        f"https://github.com/andreberg/Meslo-Font/raw/{version}"
        f"/dist/{version}/Meslo%20LG%20{version}.zip",
        f"meslo-lg-{version}.zip",
    )
    with zipfile.ZipFile(release) as archive:
        font = TTFont(io.BytesIO(archive.read(f"Meslo LG {version}/MesloLGM-{style.slug}.ttf")))
        if style.bold:
            # meslo bold has no box drawing; regular's upright glyphs share its fpgm and prep.
            regular = TTFont(io.BytesIO(archive.read(f"Meslo LG {version}/MesloLGM-Regular.ttf")))
            merge_glyphs(font, regular, BOX_DRAWING)
    return font


def load_berkeley_mono(style: Style) -> TTFont:
    variant = style.name.replace("Italic", "Oblique").replace(" ", "-")
    return TTFont(UPSTREAM / f"BerkeleyMono-{variant}.ttf")


def pin_axes(font: TTFont, **axes: float) -> None:
    instancer.instantiateVariableFont(font, axes, inplace=True)
    # the instancer leaves an incomplete STAT table on pinned axes.
    del font["STAT"]
    font["name"].removeUnusedNames(font)


def load_geist_mono(style: Style) -> TTFont:
    release = fetch_release("vercel/geist-font", "geist-font-{tag}.zip")
    variant = "-Italic" if style.italic else ""
    with zipfile.ZipFile(release) as archive:
        font = TTFont(
            io.BytesIO(archive.read(f"geist-font/GeistMono/variable/GeistMono{variant}[wght].ttf"))
        )
    pin_axes(font, wght=style.weight if style.bold else 420)
    # coding ligatures in ss11 draw several characters in one cell.
    features = {
        record.FeatureTag
        for table in ("GSUB", "GPOS")
        for record in font[table].table.FeatureList.FeatureRecord
    }
    options = subset.Options(
        layout_features=sorted(features - {"ss11"}),
        name_IDs=["*"],
        glyph_names=True,
        notdef_outline=True,
        passthrough_tables=True,
    )
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=unicode_cmap(font))
    subsetter.subset(font)
    return font


def load_maple_mono(style: Style) -> TTFont:
    variant = "-Italic" if style.italic else ""
    font = TTFont(UPSTREAM / f"MapleMonoNL{variant}[wght].ttf")
    pin_axes(font, wght=style.weight)
    return font


def load_hack(style: Style) -> TTFont:
    release = fetch_release("source-foundry/Hack", "Hack-{tag}-ttf.zip")
    with zipfile.ZipFile(release) as archive:
        font = TTFont(io.BytesIO(archive.read(f"ttf/Hack-{style.slug}.ttf")))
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


def load_noto_sans_mono(style: Style) -> TTFont:
    tag = "NotoSansMono-v2.014"
    release = download(
        f"https://github.com/notofonts/latin-greek-cyrillic/releases/download/{tag}/{tag}.zip",
        f"{tag}.zip",
    )
    with zipfile.ZipFile(release) as archive:
        font = TTFont(
            io.BytesIO(archive.read("NotoSansMono/unhinted/variable/NotoSansMono[wdth,wght].ttf"))
        )
    pin_axes(font, wght=style.weight if style.bold else 420, wdth=100)
    if style.italic:
        font["post"].italicAngle = -11
    grid = Grid.of(font)
    berkeley = TTFont(UPSTREAM / f"BerkeleyMono-{'Bold' if style.bold else 'Regular'}.ttf")
    scale = grid.cell / Grid.of(berkeley).cell
    # noto sans mono lacks some of these symbols and draws the rest thin, small or two cells wide.
    symbols = (*map(ord, "฿←↑→↓↔↕↖↗↘↙∏∑∫■▲△▶▷▼▽◀◁◊\ufffd"), *range(0xE0A0, 0xE0A4))
    draw_glyphs(font, berkeley, symbols, Transform(scale, 0, 0, scale, 0, 0))
    # berkeley mono draws the powerline separators across its line box.
    line_box = berkeley["hhea"]
    line_scale = grid.line_height / (line_box.ascent - line_box.descent)
    fill = Transform(scale, 0, 0, line_scale, 0, grid.descent - line_box.descent * line_scale)
    draw_glyphs(font, berkeley, POWERLINE_SEPARATORS, fill)
    names = font["name"]
    names.setName(f"{names.getDebugName(0)} {berkeley['name'].getDebugName(0)}", 0, 3, 1, 0x409)
    cmap, glyf = unicode_cmap(font), font["glyf"]
    x_glyph, cap_glyph = glyf[cmap[ord("x")]], glyf[cmap[ord("H")]]
    x_mid = (x_glyph.yMin + x_glyph.yMax) / 2
    op_mid = (x_mid + (cap_glyph.yMin + cap_glyph.yMax) / 2) / 2
    # noto sans mono sets horizontal arrows near the baseline and `-` below `=<>+`.
    shifted = set()
    for codepoints, target in (
        (range(0x2190, 0x2200), x_mid),
        ([ord(c) for c in "-=<>+"], op_mid),
    ):
        for cp in codepoints:
            if cp in cmap:
                name = cmap[cp]
                glyph = glyf[name]
                dy = round(target - (glyph.yMin + glyph.yMax) / 2)
                glyph.coordinates = GlyphCoordinates([(x, y + dy) for x, y in glyph.coordinates])
                glyph.recalcBounds(glyf)
                shifted.add(name)
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite() and any(c.glyphName in shifted for c in glyph.components):
            glyph.recalcBounds(glyf)
    if style.italic:
        upright = frozenset(cmap[cp] for cp in CELL_ALIGNED)
        transform_glyphs(font, grid.shear, skip=upright)
        for path in otTraverse.dfs_base_table(font["GPOS"].table):
            anchor = path[-1].value
            if isinstance(anchor, otTables.Anchor):
                anchor.XCoordinate = round(
                    grid.shear.transformPoint((anchor.XCoordinate, anchor.YCoordinate))[0]
                )
        font["hhea"].caretSlopeRise = grid.upem
        font["hhea"].caretSlopeRun = round(grid.upem * grid.slant)
    return font


def load_helix_mono(style: Style) -> TTFont:
    tag, jb_version = "v1.0", "2.304"
    archive = download(
        f"https://github.com/HelixDB/helix-mono/archive/refs/tags/{tag}.zip",
        f"helix-mono-{tag}.zip",
    )
    tools = f"{archive}/helix-mono-{tag.removeprefix('v')}/tools"
    if tools not in sys.path:
        sys.path.insert(0, tools)
    weight = "Bold" if style.bold else "Regular"
    upright_path = CACHE / f"helix-mono-{tag}-{weight}.ttf"
    if not upright_path.exists():
        jb_weight = "ExtraBold" if style.bold else "Regular"
        source = download(
            f"https://raw.githubusercontent.com/JetBrains/JetBrainsMono/v{jb_version}"
            f"/fonts/ttf/JetBrainsMonoNL-{jb_weight}.ttf",
            f"JetBrainsMonoNL-v{jb_version}-{jb_weight}.ttf",
        )
        corners = importlib.import_module("corners")
        helix_jb = importlib.import_module("helix_jb")
        jbedit = importlib.import_module("jbedit")
        font, original = TTFont(source), TTFont(source)
        corners.apply(font, helix_jb.CORNER_K)
        metrics = jbedit.measure(original)
        metrics["weight"] = weight
        for edit in jbedit.EDITS:
            edit(font, original, metrics)
        jbedit.finalize(font)
        helix_jb.rename(font, weight)
        font.save(upright_path)
    upright = TTFont(upright_path)
    if not style.italic:
        return upright
    font = TTFont(upright_path)
    importlib.import_module("italic").italicize(font)
    cmap = unicode_cmap(font)
    for cp in CELL_ALIGNED:
        name = cmap[cp]
        font["glyf"][name] = upright["glyf"][name]
        font["hmtx"][name] = upright["hmtx"][name]
    return font


FAMILIES = {
    "Malo": load_meslo,
    "Malokeley": load_berkeley_mono,
    "Maloist": load_geist_mono,
    "Malople": load_maple_mono,
    "Maloha": load_hack,
    "Maloto": load_noto_sans_mono,
    "Malolix": load_helix_mono,
}


def wenyuan_subset() -> Path:
    path = CACHE / "wenyuan-subset.ttf"
    if path.exists():
        return path
    font = TTFont(fetch_release("takushun-wu/WenYuanFonts", "WenYuanSansSCVF.ttf"))
    print("subset wenyuan")
    options = subset.Options()
    options.drop_tables += ["BASE", "GDEF", "GPOS", "GSUB", "MVAR", "STAT", "VVAR", "vhea", "vmtx"]
    subsetter = subset.Subsetter(options)
    # half-width and combining forms do not fit a double cell, so leave them to fallback fonts.
    cmap, hmtx, upem = unicode_cmap(font), font["hmtx"], font["head"].unitsPerEm
    subsetter.populate(
        unicodes=[
            cp
            for start, end in CJK_RANGES
            for cp in range(start, end + 1)
            if cp in cmap and hmtx[cmap[cp]][0] == upem
        ]
    )
    subsetter.subset(font)
    font.save(path)
    return path


def transform_glyphs(
    font: TTFont, transform: Transform, skip: frozenset[str] = frozenset()
) -> None:
    glyf, hmtx = font["glyf"], font["hmtx"]
    linear = Transform(*transform[:4], 0, 0)
    names = [name for name in font.getGlyphOrder() if name not in skip]
    for name in names:
        glyph = glyf[name]
        if glyph.isComposite():
            for component in glyph.components:
                x, y = linear.transformPoint((component.x, component.y))
                component.x, component.y = round(x), round(y)
        elif glyph.numberOfContours > 0:
            points = transform.transformPoints(glyph.coordinates)
            glyph.coordinates = GlyphCoordinates([(round(x), round(y)) for x, y in points])
    for name in names:
        glyph = glyf[name]
        if glyph.numberOfContours != 0:
            glyph.recalcBounds(glyf)
            hmtx[name] = (hmtx[name][0], glyph.xMin)


def cjk_glyphs(weight: int, grid: Grid) -> TTFont:
    advance = 2 * grid.cell
    path = CACHE / f"wenyuan-{weight}-{grid.upem}-{advance}-{grid.midline:g}.ttf"
    if not path.exists():
        font = TTFont(wenyuan_subset())
        print(f"instantiate wenyuan {weight}")
        instancer.instantiateVariableFont(font, {"wght": weight, "ital": 0}, inplace=True)
        scale_upem(font, grid.upem)
        hmtx = font["hmtx"]
        for name in font.getGlyphOrder():
            hmtx[name] = (advance, 0)
        # wenyuan's typo metrics span the ideographic em box, which centres its hanzi.
        em_centre = (font["OS/2"].sTypoAscender + font["OS/2"].sTypoDescender) / 2
        shift_x = (advance - grid.upem * CJK_SCALE) / 2
        shift_y = grid.midline - em_centre * CJK_SCALE
        transform_glyphs(font, Transform(CJK_SCALE, 0, 0, CJK_SCALE, shift_x, shift_y))
        removeOverlaps(font)
        font.save(path)
    font = TTFont(path)
    if grid.slant:
        transform_glyphs(font, grid.shear)
    return font


def draw_glyphs(
    font: TTFont, source: TTFont, unicodes: Collection[int], transform: Transform
) -> None:
    cmap, source_cmap, outlines = unicode_cmap(font), unicode_cmap(source), source.getGlyphSet()
    added = {cp: f"uni{cp:04X}" for cp in unicodes if cp not in cmap}
    names = cmap | added
    glyph_order = font.getGlyphOrder() + list(added.values())
    glyf, hmtx = font["glyf"], font["hmtx"]
    for cp in unicodes:
        outline = outlines[source_cmap[cp]]
        pen = TTGlyphPen(None)
        outline.draw(
            DecomposingFilterPen(TransformPen(pen, transform), outlines, reverseFlipped=True)
        )
        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        glyf[names[cp]] = glyph
        hmtx[names[cp]] = (round(outline.width * transform.xx), glyph.xMin)
    font.setGlyphOrder(glyph_order)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(added)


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
    latin.setGlyphOrder(glyph_order)
    for table in latin["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(added)
    latin["OS/2"].recalcUnicodeRanges(latin)
    latin["OS/2"].recalcCodePageRanges(latin)


def set_line_height(font: TTFont, grid: Grid) -> None:
    hhea, os2 = font["hhea"], font["OS/2"]
    hhea.ascent, hhea.descent, hhea.lineGap = grid.ascent, grid.descent, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = grid.ascent, grid.descent, 0
    os2.usWinAscent, os2.usWinDescent = grid.ascent, -grid.descent
    if "VDMX" in font:
        del font["VDMX"]


def rename(font: TTFont, family: str, style: Style, copyright_notice: str) -> None:
    postscript_name = f"{family}-{style.slug}"
    name = font["name"]
    values = {
        0: copyright_notice,
        1: family,
        2: style.name,
        3: f"{VERSION};{postscript_name}",
        4: f"{family} {style.name}",
        5: f"Version {VERSION}",
        6: postscript_name,
    }
    # keep the license and the feature names that layout tables point to.
    name.names = [
        record for record in name.names if record.nameID in (13, 14) or record.nameID > 255
    ]
    for name_id, value in values.items():
        name.setName(value, name_id, 3, 1, 0x409)
    font["head"].fontRevision = float(VERSION)

    os2 = font["OS/2"]
    os2.usWeightClass = style.weight
    regular = not (style.bold or style.italic)
    os2.fsSelection = os2.fsSelection & ~0b1100001 | style.bold << 5 | style.italic | regular << 6
    font["head"].macStyle = style.bold | style.italic << 1


def build(family: str, style: Style) -> Path:
    latin = FAMILIES[family](style)
    grid = Grid.of(latin)
    cjk = cjk_glyphs(style.cjk_weight, grid)
    copyright_notice = f"{latin['name'].getDebugName(0)} {cjk['name'].getDebugName(0)}"
    merge_glyphs(latin, cjk)
    set_line_height(latin, grid)
    latin["post"].underlineThickness = round(UNDERLINE_THICKNESS * grid.upem)
    latin["post"].isFixedPitch = 1
    latin["OS/2"].xAvgCharWidth = grid.cell
    rename(latin, family, style, copyright_notice)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT / f"{latin['name'].getDebugName(6)}.ttf"
    latin.save(output)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", action="append", choices=FAMILIES)
    parser.add_argument("--style", action="append", choices=[s.name for s in STYLES])
    parser.add_argument(
        "--clean",
        action="store_true",
        help="drop cached downloads and intermediate fonts, as a run without filters does",
    )
    args = parser.parse_args()
    if args.clean or not (args.family or args.style):
        shutil.rmtree(CACHE, ignore_errors=True)
    for family in args.family or FAMILIES:
        for style in STYLES:
            if not args.style or style.name in args.style:
                print(f"built {build(family, style)}")


if __name__ == "__main__":
    main()
