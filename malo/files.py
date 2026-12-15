import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from fontTools.ttLib import TTFont

from .styles import Style

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "sources" / "upstream"
BUILD = ROOT / "build"
CACHE = BUILD / "cache"


@dataclass(frozen=True)
class Family:
    name: str
    version: str = "0.1"

    @property
    def slug(self) -> str:
        return self.name.replace(" ", "")

    def path(self, style: Style) -> Path:
        return ROOT / "fonts" / self.slug / f"{self.slug}-{style.slug}.ttf"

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


NOTE = Family("Malo Note", "1.400")
NOTE_MONO = Family("Malo Note Mono", "0.511")


def berkeley_path(style: Style, *, bold_variant: Literal["Bold", "ExtraBold"] = "Bold") -> Path:
    if style.bold:
        variant = f"{bold_variant}-Oblique" if style.italic else bold_variant
    else:
        variant = "Oblique" if style.italic else "Regular"
    return UPSTREAM / f"BerkeleyMono-{variant}.ttf"


def download(url: str, name: str) -> Path:
    dest = CACHE / name
    if not dest.exists():
        print(f"download {url}")
        CACHE.mkdir(parents=True, exist_ok=True)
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
