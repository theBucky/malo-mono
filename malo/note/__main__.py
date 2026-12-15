from ..family import Style
from .font import NOTE, build

for style in (Style(), Style(bold=True)):
    NOTE.save(build(style, monospace=False), style)
