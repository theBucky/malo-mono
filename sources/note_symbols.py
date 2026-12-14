"""Symbol centerlines in font units, relative to the operator axis."""

import pathops
from fontTools.svgLib.path import parse_path


def path_from(strokes: str) -> pathops.Path:
    path = pathops.Path()
    parse_path(strokes, path.getPen())
    return path


def ink(path: pathops.Path, width: float) -> pathops.Path:
    path.stroke(width, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 1)
    path.convertConicsToQuads()
    path.simplify(clockwise=True)
    return path


def symbols(pen: int, *, bold: bool) -> dict[str, pathops.Path]:
    paths: dict[str, pathops.Path] = {}

    def draw(char: str, strokes: str, width: float | None = None) -> None:
        if width is not None and bold:
            width *= 1.2
        paths[char] = ink(path_from(strokes), width or pen)

    draw("→", "M-221 -5 Q-45 5 221 1 M66 157 Q144 70 221 1 L62 -154")
    draw("↗", "M-165 -166 Q13 6 164 165 M-47 163 L164 165 Q160 73 164 -45")
    draw("↔", "M-235 -3 L235 3 M-107 130 L-235 -3 L-105 -132 M106 133 L235 3 L105 -128")
    for right, up, left, down in ("→↑←↓", "↗↖↙↘"):
        paths[up] = paths[right].transform(0, 1, -1, 0)
        paths[left] = paths[right].transform(-1, 0, 0, -1)
        paths[down] = paths[right].transform(0, -1, 1, 0)
    paths["↕"] = paths["↔"].transform(0, 1, -1, 0)
    draw("⇒", "M-221 82 L77 86 L76 171 L229 1 L79 -170 L78 -83 L-221 -87", 61)
    paths["⇐"] = paths["⇒"].transform(-1, 0, 0, -1)
    draw("⇔", "M-232 0 L-99 161 V78 L98 81 V164 L232 2 L99 -162 V-78 L-100 -81 V-164 Z", 57)
    draw("≠", "M-192 85 L192 89 M-192 -87 L192 -83 M-91 -211 L93 211")
    draw("≤", "M164 222 Q-9 151 -164 64 L162 -63 M-164 -215 L164 -211")
    paths["≥"] = paths["≤"].transform(-1, 0, 0, 1)
    paths["≥"].reverse()
    draw("≈", "M-185 48 C-110 248 101 -49 185 137 M-185 -137 C-108 57 105 -230 185 -48")
    draw(
        "∞",
        "M0 0 C-115 174 -237 129 -237 0 C-237 -130 -117 -173 0 0 C110 176 237 128 237 0 C237 -133 111 -172 0 0 Z",
    )
    draw("±", f"M-165 64 L165 69 M-4 242 Q-4 62 4 {-70 if bold else -106} M-168 -228 L168 -223")
    draw("×", "M-148 149 Q-14 7 149 -148 M-152 -147 L145 150")
    draw("÷", "M-191 -2 L191 2 M-15 171 L15 169 M-15 -169 L15 -171")

    check = "M-213 -3 Q-149 -81 -68 -188 Q93 70 212 197"
    cross = "M-160 164 Q-32 22 168 -169 M155 175 Q-8 31 -168 -157"
    draw("✓", check)
    draw("✔", check, 121)
    draw("✗", cross)
    draw("✘", cross, 124)
    box = "M-220 222 Q-10 218 215 224 L220 -215 Q-27 -215 -217 -221 Z"
    draw("☐", box, 57)
    draw("☑", box + " M-120 4 L-42 -88 Q31 21 128 111", 57)

    draw("○", "M0 208 C-279 208 -278 -207 0 -207 C274 -207 281 208 0 208 Z", 65)
    draw("□", box, 67)
    draw("◇", "M0 236 L233 0 L0 -236 L-233 0 Z", 66)
    draw("▷", "M-207 218 L219 0 L-207 -218 Z", 65)
    draw(
        "☆",
        "M0 245 L67 80 L242 71 L108 -44 L148 -218 L0 -120 L-148 -218 L-108 -44 L-242 71 L-67 80 Z",
        54,
    )
    for hollow, solid in zip("○□◇▷☆", "●■◆▶★", strict=True):
        paths[solid] = next(contour for contour in paths[hollow].contours if contour.clockwise)
    paths["▲"] = paths["▶"].transform(0, 1, -1, 0)
    paths["▼"] = paths["▶"].transform(0, -1, 1, 0)
    for char, diameter in (("•", 250), ("·", 132)):
        paths[char] = paths["●"].transform(diameter / 480, 0, 0, diameter / 480)

    return paths


def separators(pen: int, cell: int, ascent: int, descent: int) -> dict[str, pathops.Path]:
    middle = (ascent + descent) // 2
    wedge = path_from(f"M0 {ascent} L{cell} {middle} L0 {descent} Z")
    edge = path_from(
        f"M0 {ascent} H{pen} L{cell} {middle} L{pen} {descent} H0 L{cell - pen} {middle} Z"
    )
    return {
        "\ue0b0": wedge,
        "\ue0b1": edge,
        "\ue0b2": wedge.transform(-1, 0, 0, -1, cell, ascent + descent),
        "\ue0b3": edge.transform(-1, 0, 0, -1, cell, ascent + descent),
    }
