"""Build Malo Note from pen strokes in baseline-relative coordinates."""

import math
from unicodedata import normalize

import pathops
from fontTools.agl import UV2AGL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph

from sources.note import mono
from sources.note.strokes import ACCENTS, ALTERNATES, BOLD, NOTDEF, STROKES, Drawing
from sources.note.symbols import ink, path_from, separators, symbols

from .files import NOTE
from .styles import ITALIC_ANGLE, Grid, Style

X_SCALE = 17.5
Y_SCALE = 18
SIDE_SPACE = 14
CELL = 600
MONO_Y_SCALE = 17
VARIANTS = {letter: f"{letter}.alt" for letter in ALTERNATES}


def glyph(path: pathops.Path) -> Glyph:
    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, max_err=0.5))
    return pen.glyph()


def outline(
    drawing: Drawing, pen_width: int, mark: pathops.Path | None = None
) -> tuple[Glyph, int]:
    left, strokes, right = drawing
    path = ink(path_from(strokes).transform(X_SCALE, 0, 0, Y_SCALE), pen_width)
    if mark is not None:
        path.addPath(mark)
    path = path.transform(translateX=left * X_SCALE + SIDE_SPACE - path.bounds[0])
    return glyph(path), round(path.bounds[2] + right * X_SCALE + SIDE_SPACE)


def text_outlines(style: Style, pen_width: int) -> dict[str, tuple[Glyph, int]]:
    strokes = STROKES | BOLD if style.bold else STROKES
    outlines = {char: outline(drawing, pen_width) for char, drawing in strokes.items()}
    for char, (base, accent) in ACCENTS.items():
        if style.bold and char not in "çÇ":
            lift = 60 if base.islower() else 0
            mark = path_from(accent).transform(X_SCALE, 0, 0, Y_SCALE, 0, lift)
            outlines[char] = outline(strokes[base], pen_width, ink(mark, 88))
        else:
            left, drawing, right = strokes[base]
            outlines[char] = outline((left, f"{drawing} {accent}", right), pen_width)
    return outlines


def mono_outline(char: str, strokes: str, pen_width: int, slant: float) -> pathops.Path:
    drawing = path_from(strokes)
    left, bottom, right, top = drawing.bounds
    source_width = right - left
    span = mono.STROKE_SPANS.get(char, min(451, X_SCALE * source_width))
    scale = span / source_width if source_width else X_SCALE
    shear = slant * MONO_Y_SCALE if char.isalnum() or char in "()[]{}&$" else 0
    path = drawing.transform(scale, 0, shear, MONO_Y_SCALE)

    if shear:
        left, _, right, _ = path.bounds
        width = right - left
        limit = CELL - pen_width - 44
        if width > limit and char.isalpha():
            overhang = shear * (top - bottom)
            scale *= (limit - overhang) / (width - overhang)
            path = drawing.transform(scale, 0, shear, MONO_Y_SCALE)
        elif width > limit:
            path = path.transform(limit / width, 0, 0, 1)

    path = ink(path, pen_width)
    left, _, right, _ = path.bounds
    center = mono.CENTERS.get(char, CELL / 2)
    return path.transform(translateX=center - (left + right) / 2)


def mono_paths(style: Style, grid: Grid, pen_width: int) -> dict[str, pathops.Path]:
    strokes = {char: drawing[1] for char, drawing in STROKES.items()}
    strokes.update(mono.STROKES)
    if style.bold:
        strokes.update(mono.BOLD)
    if style.italic:
        strokes.update(mono.ITALIC)
    for char, (base, bar) in mono.CROSSBARS.items():
        strokes[char] = f"{strokes[base]} {bar}"
    widths = mono.BOLD_WIDTHS if style.bold else {}
    paths = {
        char: mono_outline(char, drawing, widths.get(char, pen_width), grid.slant)
        for char, drawing in strokes.items()
    }

    paths["µ"] = paths["μ"]
    mark_width = 81 if style.bold else 68
    for mark, design in mono.MARKS.items():
        path = path_from(design.strokes).transform(1, 0, grid.slant, 1)
        accent = ink(path, design.width or mark_width)
        baseline = 0 if design.below else 710
        paths[mark] = accent.transform(translateX=CELL / 2, translateY=baseline)
        if design.spacing:
            paths[design.spacing] = paths[mark]
        for char in design.letters:
            base = normalize("NFD", char)[0]
            stem = "ı" if base == "i" and not design.below else base
            tall = base.isupper() or base == "l"
            y = 920 if tall and not design.below else baseline
            x = CELL / 2 + grid.slant * (y - (grid.midline if tall else 245))
            if char == "Ą":
                x = paths[base].bounds[2] - pen_width / 2 - 41
            elif mark == "\u0328":
                x += 145 if base == "a" else 70
            elif char == "Ĺ":
                x -= 130
            path = pathops.Path()
            path.addPath(paths[stem])
            path.addPath(accent.transform(translateX=x, translateY=y))
            if design.below:
                path.simplify(clockwise=True)
            paths[char] = path

    return paths


def features() -> str:
    classes = "\n".join(f"@{c} = [{c} {alt}];" for c, alt in VARIANTS.items())
    doubles = "\n".join(f"sub {c} {c}' by {alt};" for c, alt in VARIANTS.items())
    return f"""
        languagesystem DFLT dflt;
        languagesystem latn dflt;
        {classes}
        feature calt {{
            {doubles}
            sub [a e h i l n o r t] [{" ".join(VARIANTS)}]' by [{" ".join(VARIANTS.values())}];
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


def build(style: Style, *, monospace: bool) -> TTFont:
    outlines: dict[str, tuple[Glyph, int]] = {}
    if not monospace:
        grid = None
        pen_width = 116 if style.bold else 82
        angle = 0
        ascent, descent = 1020, -430
        x_height, cap_height, axis = 560, 790, 270
        strike, underline = 270, -125
        space = round(19 * X_SCALE) + 2 * SIDE_SPACE
        outlines[".notdef"] = outline(NOTDEF, pen_width)
        for letter, name in VARIANTS.items():
            outlines[name] = outline(ALTERNATES[letter], pen_width)
        characters = text_outlines(style, pen_width)
    else:
        pen_width = 111 if style.bold else 84
        angle = ITALIC_ANGLE if style.italic else 0
        grid = Grid(1000, CELL, 21 * MONO_Y_SCALE, math.tan(math.radians(angle)))
        ascent, descent = grid.ascent, grid.descent
        x_height, cap_height, axis = 532, 752, 306
        strike, underline = 310, -150
        space = CELL
        outlines[".notdef"] = glyph(mono_outline(".notdef", NOTDEF[1], pen_width, 0)), CELL
        characters = {
            char: (glyph(path), CELL) for char, path in mono_paths(style, grid, pen_width).items()
        }

    signs = symbols(pen_width, bold=style.bold)
    if monospace:
        signs["◀"] = signs["▶"].transform(-1, 0, 0, -1)
        signs["◁"] = signs["▷"].transform(-1, 0, 0, -1)
        signs["△"] = signs["▷"].transform(0, 1, -1, 0)
        signs["▽"] = signs["▷"].transform(0, -1, 1, 0)
    for char, path in signs.items():
        xmin, _, xmax, _ = path.bounds
        advance = round(xmax - xmin) + 112 if grid is None else CELL
        centered = path.transform(translateX=(advance - xmin - xmax) / 2, translateY=axis)
        characters[char] = glyph(centered), advance

    for char, path in separators(pen_width, CELL, ascent, descent).items():
        characters[char] = glyph(path), CELL

    cmap = {32: "space", 160: "space", 0x2010: "hyphen", 0x2011: "hyphen"}
    outlines["space"] = TTGlyphPen(None).glyph(), space
    for char, drawing in characters.items():
        cp = ord(char)
        name = UV2AGL.get(cp, f"uni{cp:04X}")
        cmap[cp] = name
        outlines[name] = drawing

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
        yStrikeoutPosition=strike,
    )
    builder.setupPost(
        italicAngle=-angle,
        isFixedPitch=int(grid is not None),
        underlinePosition=underline,
        underlineThickness=pen_width,
    )
    if grid is None:
        builder.font["head"].fontRevision = float(NOTE.version)
        builder.setupNameTable(NOTE.names(style))
        style.apply(builder.font)
        builder.addOpenTypeFeatures(features())
    else:
        builder.setupNameTable({})
        builder.font["OS/2"].panose.bProportion = 9
        if grid.slant:
            grid.set_caret(builder.font)
    return builder.font


if __name__ == "__main__":
    for style in (Style(), Style(bold=True)):
        NOTE.save(build(style, monospace=False), style)
