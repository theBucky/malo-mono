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
