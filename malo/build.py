"""Build the monospace families with WenYuan Sans SC at 2:1 width."""

import argparse
import shutil
from collections.abc import Callable
from pathlib import Path

from fontTools.ttLib import TTFont

from . import latin
from .cjk import cjk_glyphs
from .family import STYLES, Family, Style
from .glyphs import merge_glyphs
from .grid import Grid
from .note.font import NOTE_MONO
from .paths import CACHE

# ghostty draws box drawing itself, with lines as thick as the underline.
UNDERLINE_THICKNESS = 0.1

LATIN_LOADERS: dict[Family, Callable[[Style], TTFont]] = {
    Family("Malo"): latin.load_meslo,
    Family("Malokeley", "0.6"): latin.load_malokeley,
    Family("Maloist"): latin.load_geist_mono,
    Family("Malople"): latin.load_maple_mono,
    Family("Malovu"): latin.load_dejavu_sans_mono,
    Family("Maloto"): latin.load_noto_sans_mono,
    Family("Malopen", "0.2"): latin.load_openmono,
    NOTE_MONO: latin.load_note_mono,
}


def set_metrics(font: TTFont, grid: Grid) -> None:
    hhea, os2 = font["hhea"], font["OS/2"]
    hhea.ascent, hhea.descent, hhea.lineGap = grid.ascent, grid.descent, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = grid.ascent, grid.descent, 0
    os2.usWinAscent, os2.usWinDescent = grid.ascent, -grid.descent
    os2.xAvgCharWidth = grid.cell
    font["post"].underlineThickness = round(UNDERLINE_THICKNESS * grid.upem)
    font["post"].isFixedPitch = 1
    if "VDMX" in font:
        del font["VDMX"]


def set_identity(font: TTFont, family: Family, style: Style, copyright_notice: str) -> None:
    name = font["name"]
    # ids 13 and 14 hold licenses; layout features reference custom ids above 255.
    name.names = [
        record for record in name.names if record.nameID in (13, 14) or record.nameID > 255
    ]
    name.setName(copyright_notice, 0, 3, 1, 0x409)
    for name_id, value in family.names(style).items():
        name.setName(value, name_id, 3, 1, 0x409)
    font["head"].fontRevision = float(family.version)
    style.apply(font)


def build(family: Family, style: Style) -> Path:
    font = LATIN_LOADERS[family](style)
    grid = Grid.of(font)
    cjk = cjk_glyphs(style.cjk_weight, grid)
    merge_glyphs(font, cjk)
    set_metrics(font, grid)
    set_identity(font, family, style, latin.copyright_notice(font, cjk))
    return family.save(font, style)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    families = {family.slug: family for family in LATIN_LOADERS}
    parser.add_argument("--family", action="append", choices=families)
    parser.add_argument("--style", action="append", choices=[s.name for s in STYLES])
    parser.add_argument(
        "--clean",
        action="store_true",
        help="drop cached downloads and intermediate fonts, as a run without filters does",
    )
    args = parser.parse_args()
    if args.clean or not (args.family or args.style):
        shutil.rmtree(CACHE, ignore_errors=True)
    for family in args.family or families:
        for style in STYLES:
            if not args.style or style.name in args.style:
                print(f"built {build(families[family], style)}")


if __name__ == "__main__":
    main()
