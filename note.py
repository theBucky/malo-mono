"""Build Malo Note from pen strokes in baseline-relative coordinates."""

import math
from pathlib import Path

import pathops
from fontTools.agl import UV2AGL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph

from sources import note_mono
from sources.note import ACCENTS, ALTERNATES, NOTDEF, STROKES, Drawing
from sources.note_symbols import ink, path_from, separators, symbols
from styles import Grid, Style

OUTPUT = Path(__file__).parent / "fonts" / "MaloNote-Regular.ttf"
PEN_WIDTH = 82
X_SCALE = 17.5
Y_SCALE = 18
SIDE_SPACE = 14
CELL = 600
MONO_Y_SCALE = 17


def glyph(path: pathops.Path) -> Glyph:
    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, max_err=0.5))
    return pen.glyph()


def outline(drawing: Drawing) -> tuple[Glyph, int]:
    left, strokes, right = drawing
    path = ink(path_from(strokes).transform(X_SCALE, 0, 0, Y_SCALE), PEN_WIDTH)
    path = path.transform(translateX=left * X_SCALE + SIDE_SPACE - path.bounds[0])
    return glyph(path), round(path.bounds[2] + right * X_SCALE + SIDE_SPACE)


def mono_outline(char: str, strokes: str, pen_width: int, slant: float) -> Glyph:
    base = ACCENTS[char][0] if char in ACCENTS else char
    path = path_from(strokes)
    width = path.bounds[2] - path.bounds[0]
    span = note_mono.SPANS.get(base, min(451, X_SCALE * width))
    scale = span / width if width else X_SCALE
    shear = slant if base.isalnum() or base in "()[]{}&$" else 0
    path = path.transform(scale, 0, shear * MONO_Y_SCALE, MONO_Y_SCALE)
    width = path.bounds[2] - path.bounds[0]
    limit = CELL - pen_width - 44
    if shear and width > limit:
        path = path.transform(limit / width, 0, 0, 1)
    path = ink(path, pen_width)
    center = note_mono.CENTERS.get(char, CELL / 2)
    shift = center - (path.bounds[0] + path.bounds[2]) / 2
    return glyph(path.transform(translateX=shift))


def features(variants: dict[str, str]) -> str:
    classes = "\n".join(f"@{c} = [{c} {alt}];" for c, alt in variants.items())
    doubles = "\n".join(f"sub {c} {c}' by {alt};" for c, alt in variants.items())
    return f"""
        languagesystem DFLT dflt;
        languagesystem latn dflt;
        {classes}
        feature calt {{
            {doubles}
            sub [a e h i l n o r t] [{" ".join(variants)}]' by [{" ".join(variants.values())}];
        }} calt;

        @rounds = [@a @c @d @e @g @o @q @s];
        @short = [@m @n @p @r @u @v @w @x @y @z];
        @tails = [@a @c @d @e @t @z];
        feature kern {{
            enum pos T @rounds -165;
            enum pos T @short -155;
            enum pos Y @rounds -160;
            enum pos Y @short -116;
            enum pos V @rounds -80;
            enum pos W @rounds -48;
            enum pos [F P] @rounds -90;
            enum pos [V W F] @short -36;
            enum pos X [a c d e o q] -32;
            enum pos A [T V W Y] -145;
            enum pos L [T V Y] -122;
            enum pos [T V Y] A -125;
            enum pos [P F] A -98;
            enum pos W A -75;
            enum pos [T V W Y] [period comma] -95;
            enum pos [P F] [period comma] -218;
            enum pos [@v @w @y] @rounds -28;
            enum pos @r @rounds -34;
            enum pos @r [period comma] -65;
            enum pos [@a @d] @t -80;
            enum pos [@e @t @z] @t -40;
            enum pos @tails [@v @w] -28;
            enum pos [@g @y Q R] j 44;
            enum pos @t @h -28;
            enum pos @f [@i T] 30;
        }} kern;
    """


def build(style: Style | None = None) -> TTFont:
    characters = STROKES.copy()
    bold = style is not None and style.bold
    angle = 11 if style and style.italic else 0
    grid = None
    if style:
        pen_width = 111 if bold else 77
        grid = Grid(1000, CELL, 21 * MONO_Y_SCALE, math.tan(math.radians(angle)))
        ascent, descent = grid.ascent, grid.descent
        x_height, cap_height, axis = 532, 752, 306
        overrides = note_mono.STROKES.copy()
        if bold:
            overrides.update(note_mono.BOLD)
        if style.italic:
            overrides.update(note_mono.ITALIC)
        for char, strokes in overrides.items():
            characters[char] = (0, strokes, 0)
    else:
        pen_width = PEN_WIDTH
        ascent, descent = 1020, -430
        x_height, cap_height, axis = 560, 790, 270

    for char, (base, accent) in ACCENTS.items():
        left, strokes, right = characters[base]
        characters[char] = (left, f"{strokes} {accent}", right)

    cmap = {32: "space", 160: "space", 0x2010: "hyphen", 0x2011: "hyphen"}

    def name_for(char: str) -> str:
        codepoint = ord(char)
        name = UV2AGL.get(codepoint, f"uni{codepoint:04X}")
        cmap[codepoint] = name
        return name

    outlines: dict[str, tuple[Glyph, int]] = {}
    variants = {}
    if grid:
        widths = note_mono.BOLD_WIDTHS if bold else {}
        outlines["space"] = TTGlyphPen(None).glyph(), CELL
        outlines[".notdef"] = mono_outline(".notdef", NOTDEF[1], pen_width, grid.slant), CELL
        for char, (_, strokes, _) in characters.items():
            width = widths.get(char, pen_width)
            outlines[name_for(char)] = mono_outline(char, strokes, width, grid.slant), CELL
    else:
        outlines["space"] = TTGlyphPen(None).glyph(), round(19 * X_SCALE) + 2 * SIDE_SPACE
        outlines[".notdef"] = outline(NOTDEF)
        for char, drawing in characters.items():
            outlines[name_for(char)] = outline(drawing)
        for letter, drawing in ALTERNATES.items():
            name = f"{letter}.alt"
            variants[letter] = name
            outlines[name] = outline(drawing)

    for char, path in symbols(pen_width, bold=bold).items():
        xmin, _, xmax, _ = path.bounds
        advance = CELL if grid else round(xmax - xmin) + 112
        centered = path.transform(translateX=(advance - xmin - xmax) / 2, translateY=axis)
        outlines[name_for(char)] = glyph(centered), advance

    for char, path in separators(pen_width, CELL, ascent, descent).items():
        outlines[name_for(char)] = glyph(path), CELL

    builder = FontBuilder(1000)
    builder.setupGlyphOrder(sorted(outlines))
    builder.setupCharacterMap(cmap)
    builder.setupGlyf({name: shape for name, (shape, _) in outlines.items()})
    builder.setupHorizontalMetrics(
        {name: (advance, shape.xMin) for name, (shape, advance) in outlines.items()}
    )
    builder.setupHorizontalHeader(ascent=ascent, descent=descent)
    builder.setupOS2(
        version=4,
        fsType=0,
        fsSelection=0xC0,
        ulCodePageRange1=1,
        sTypoAscender=ascent,
        sTypoDescender=descent,
        usWinAscent=ascent,
        usWinDescent=-descent,
        sxHeight=x_height,
        sCapHeight=cap_height,
        yStrikeoutSize=pen_width,
        yStrikeoutPosition=310 if style else 270,
    )
    builder.setupPost(
        italicAngle=-angle,
        isFixedPitch=int(style is not None),
        underlinePosition=-150 if style else -125,
        underlineThickness=pen_width,
    )
    if grid:
        builder.setupNameTable({})
        builder.font["OS/2"].panose.bProportion = 9
        if grid.slant:
            builder.font["hhea"].caretSlopeRise = grid.upem
            builder.font["hhea"].caretSlopeRun = round(grid.upem * grid.slant)
    else:
        version = "1.400"
        builder.font["head"].fontRevision = float(version)
        builder.setupNameTable(
            {
                "familyName": "Malo Note",
                "styleName": "Regular",
                "uniqueFontIdentifier": f"{version};{OUTPUT.stem}",
                "fullName": "Malo Note Regular",
                "psName": OUTPUT.stem,
                "version": f"Version {version}",
            }
        )
        builder.addOpenTypeFeatures(features(variants))
    return builder.font


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    build().save(OUTPUT)
