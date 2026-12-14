"""Build Malo Note from pen strokes in baseline-relative coordinates."""

from pathlib import Path

import pathops
from fontTools.agl import UV2AGL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib.tables._g_l_y_f import Glyph

from sources.note import ACCENTS, ALTERNATES, NOTDEF, STROKES, Drawing

FAMILY = "Malo Note"
VERSION = "1.300"
OUTPUT = Path(__file__).parent / "fonts" / f"{FAMILY.replace(' ', '')}-Regular.ttf"

X_SCALE = 17.5
Y_SCALE = 18
PEN_WIDTH = 82
SIDE_SPACE = 14


def outline(drawing: Drawing) -> tuple[Glyph, int]:
    left, strokes, right = drawing
    path = pathops.Path()
    parse_path(strokes, path.getPen())
    path = path.transform(X_SCALE, 0, 0, Y_SCALE)
    path.stroke(PEN_WIDTH, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 1)
    path.convertConicsToQuads()
    path.simplify(clockwise=True)
    path = path.transform(translateX=left * X_SCALE + SIDE_SPACE - path.bounds[0])

    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, max_err=0.5))
    return pen.glyph(), round(path.bounds[2] + right * X_SCALE + SIDE_SPACE)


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


def build() -> None:
    characters = STROKES.copy()
    for char, (base, accent) in ACCENTS.items():
        left, strokes, right = STROKES[base]
        characters[char] = (left, f"{strokes} {accent}", right)

    cmap = {32: "space", 160: "space", 0x2010: "hyphen", 0x2011: "hyphen"}
    glyphs = {"space": TTGlyphPen(None).glyph()}
    advances = {"space": round(19 * X_SCALE) + 2 * SIDE_SPACE}
    glyphs[".notdef"], advances[".notdef"] = outline(NOTDEF)
    for char, drawing in characters.items():
        codepoint = ord(char)
        name = UV2AGL[codepoint]
        cmap[codepoint] = name
        glyphs[name], advances[name] = outline(drawing)

    variants = {}
    for letter, drawing in ALTERNATES.items():
        name = f"{letter}.alt"
        variants[letter] = name
        glyphs[name], advances[name] = outline(drawing)

    builder = FontBuilder(1000)
    builder.font["head"].fontRevision = float(VERSION)
    builder.setupGlyphOrder(sorted(glyphs))
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(
        {name: (advances[name], glyph.xMin) for name, glyph in glyphs.items()}
    )
    ascent, descent = 1020, -430
    builder.setupHorizontalHeader(ascent=ascent, descent=descent)
    builder.setupNameTable(
        {
            "familyName": FAMILY,
            "styleName": "Regular",
            "uniqueFontIdentifier": f"{VERSION};{OUTPUT.stem}",
            "fullName": f"{FAMILY} Regular",
            "psName": OUTPUT.stem,
            "version": f"Version {VERSION}",
        }
    )
    builder.setupOS2(
        version=4,
        fsType=0,
        fsSelection=0xC0,
        ulCodePageRange1=1,
        sTypoAscender=ascent,
        sTypoDescender=descent,
        usWinAscent=ascent,
        usWinDescent=-descent,
        sxHeight=560,
        sCapHeight=790,
        yStrikeoutSize=PEN_WIDTH,
        yStrikeoutPosition=270,
    )
    builder.setupPost(underlinePosition=-125, underlineThickness=PEN_WIDTH)
    builder.addOpenTypeFeatures(features(variants))
    OUTPUT.parent.mkdir(exist_ok=True)
    builder.save(OUTPUT)


if __name__ == "__main__":
    build()
