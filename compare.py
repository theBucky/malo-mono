"""Generate a local specimen from the actual character maps of both families."""

import json
from pathlib import Path

from fontTools.ttLib import TTFont

from build import CACHE, OUTPUT, ROOT, berkeley_path
from styles import STYLES, unicode_cmap


def face(path: Path) -> dict:
    with TTFont(path) as font:
        cmap = unicode_cmap(font)
        metrics = font["hmtx"]
        double = 2 * metrics[cmap[32]][0]
        ranges = []
        for cp in sorted(cmap):
            wide = metrics[cmap[cp]][0] == double
            if ranges and cp == ranges[-1][1] + 1 and wide == ranges[-1][2]:
                ranges[-1][1] = cp
            else:
                ranges.append([cp, cp, wide])
    return {"url": path.relative_to(CACHE, walk_up=True).as_posix(), "ranges": ranges}


if __name__ == "__main__":
    styles = {}
    for style in STYLES:
        styles[style.name.lower()] = [
            face(berkeley_path(style)),
            face(OUTPUT / f"MaloNoteMono-{style.slug}.ttf"),
        ]
    template = (ROOT / "sources" / "note-specimen.html").read_text()
    CACHE.mkdir(exist_ok=True)
    output = CACHE / "note-specimen.html"
    output.write_text(template.replace("/* fonts */", json.dumps(styles)))
    print(output)
