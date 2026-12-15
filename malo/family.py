from dataclasses import dataclass
from pathlib import Path

from fontTools.ttLib import TTFont

from .paths import FONTS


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
class Family:
    name: str
    version: str = "0.1"

    @property
    def slug(self) -> str:
        return self.name.replace(" ", "")

    def path(self, style: Style) -> Path:
        return FONTS / self.slug / f"{self.slug}-{style.slug}.ttf"

    def names(self, style: Style) -> dict[int, str]:
        postscript = self.path(style).stem
        return {
            1: self.name,
            2: style.name,
            3: f"{self.version};{postscript}",
            4: f"{self.name} {style.name}",
            5: f"Version {self.version}",
            6: postscript,
        }

    def save(self, font: TTFont, style: Style) -> Path:
        output = self.path(style)
        output.parent.mkdir(parents=True, exist_ok=True)
        font.save(output)
        return output
