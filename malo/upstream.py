import json
import urllib.request
from pathlib import Path
from typing import Literal

from .family import Style
from .paths import CACHE, UPSTREAM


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
