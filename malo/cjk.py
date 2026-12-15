from pathlib import Path

from fontTools import subset
from fontTools.misc.transform import Transform
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.varLib import instancer

from .glyphs import transform_glyphs, unicode_cmap
from .grid import Grid
from .paths import CACHE
from .upstream import fetch_release

CJK_SCALE = 0.95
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
