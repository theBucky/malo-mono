import math
from dataclasses import dataclass
from typing import Self

from fontTools.misc.transform import Transform
from fontTools.ttLib import TTFont

from .glyphs import unicode_cmap

LINE_HEIGHT = 1.36
ITALIC_ANGLE = 11


@dataclass(frozen=True)
class Style:
    bold: bool = False
    italic: bool = False

    @property
    def name(self) -> str:
        if self.italic:
            return "Bold Italic" if self.bold else "Italic"
        return "Bold" if self.bold else "Regular"

    @property
    def slug(self) -> str:
        return self.name.replace(" ", "")

    @property
    def weight(self) -> int:
        return 700 if self.bold else 400

    @property
    def cjk_weight(self) -> int:
        return 700 if self.bold else 425

    def apply(self, font: TTFont) -> None:
        os2 = font["OS/2"]
        os2.usWeightClass = self.weight
        regular = not (self.bold or self.italic)
        os2.fsSelection = os2.fsSelection & ~0b1100001 | self.bold << 5 | self.italic | regular << 6
        font["head"].macStyle = self.bold | self.italic << 1


STYLES = (Style(), Style(italic=True), Style(bold=True), Style(bold=True, italic=True))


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

    def set_caret(self, font: TTFont) -> None:
        font["hhea"].caretSlopeRise = self.upem
        font["hhea"].caretSlopeRun = round(self.upem * self.slant)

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
