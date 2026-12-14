import math
from dataclasses import dataclass
from typing import Self

from fontTools.misc.transform import Transform
from fontTools.ttLib import TTFont

LINE_HEIGHT = 1.36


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


STYLES = (Style(), Style(italic=True), Style(bold=True), Style(bold=True, italic=True))


def unicode_cmap(font: TTFont) -> dict[int, str]:
    cmap = font.getBestCmap()
    assert cmap is not None, "every source font maps unicode"
    return cmap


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
