"""Compare local berkeley mono and malo note mono character maps."""

import json
from pathlib import Path
from typing import TypedDict

from fontTools.ttLib import TTFont

from malo.files import BUILD, NOTE_MONO, berkeley_path
from malo.glyphs import unicode_cmap
from malo.styles import STYLES

OUTPUT = BUILD / "specimens" / "note-specimen.html"


class Face(TypedDict):
    url: str
    ranges: list[tuple[int, int, bool]]


def face(path: Path) -> Face:
    ranges: list[tuple[int, int, bool]] = []
    with TTFont(path) as font:
        cmap = unicode_cmap(font)
        metrics = font["hmtx"]
        double = 2 * metrics[cmap[32]][0]
        for cp, name in sorted(cmap.items()):
            wide = metrics[name][0] == double
            if ranges:
                start, end, previous_wide = ranges[-1]
                if cp == end + 1 and wide == previous_wide:
                    ranges[-1] = start, cp, wide
                    continue
            ranges.append((cp, cp, wide))
    return {"url": path.relative_to(OUTPUT.parent, walk_up=True).as_posix(), "ranges": ranges}


if __name__ == "__main__":
    styles = {
        style.name.lower(): {"ref": face(berkeley_path(style)), "note": face(NOTE_MONO.path(style))}
        for style in STYLES
    }
    template = Path(__file__).with_suffix(".template.html").read_text()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(template.replace("/* fonts */", json.dumps(styles)))
    print(OUTPUT)
