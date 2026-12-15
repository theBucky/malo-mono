# malo

[fonts](fonts/) contains installable ttf files grouped by family. the monospace families pair a latin design with [wenyuan sans sc](https://github.com/takushun-wu/WenYuanFonts). each cjk character occupies two latin cells. the [specimen](specimens/index.html) shows mixed text, code and tables in four styles.

| family | latin source | adjustments |
| --- | --- | --- |
| malo | [meslo lg m](https://github.com/andreberg/Meslo-Font) | bold uses the regular box drawings |
| malokeley | [berkeley mono](https://usgraphics.com/products/berkeley-mono) | extra bold for bold and bold italic, dots on `i` and `j` at 85% |
| maloist | [geist mono](https://github.com/vercel/geist-font) | weights 420 and 700, coding ligatures removed |
| malople | [maple mono nl](https://github.com/subframe7536/maple-font) | weights 400 and 700, no ligatures |
| maloha | [hack](https://github.com/source-foundry/Hack) | slashed zero from [alt-hack](https://github.com/source-foundry/alt-hack) |
| maloto | [noto sans mono](https://github.com/notofonts/latin-greek-cyrillic) | weights 420 and 700, operators aligned with arrows, selected symbols from berkeley mono |
| malopen | [openmono nerd](https://github.com/anomalyco/openmono) | slashed zero from `cv01`, dots on `i` and `j` at 80%, ligatures removed |
| [malo note mono](specimens/index.html#malonotemono) | malo note | slashed zero, slab-serif `l`, box drawings and blocks from berkeley mono |

## handwriting

malo note is a proportional english text face in [regular](fonts/MaloNote/MaloNote-Regular.ttf) and [bold](fonts/MaloNote/MaloNote-Bold.ttf). contextual alternates vary repeated letters in words such as `coffee` and `balloon`.

malo note mono comes in [regular](fonts/MaloNoteMono/MaloNoteMono-Regular.ttf), [italic](fonts/MaloNoteMono/MaloNoteMono-Italic.ttf), [bold](fonts/MaloNoteMono/MaloNoteMono-Bold.ttf) and [bold italic](fonts/MaloNoteMono/MaloNoteMono-BoldItalic.ttf). italics slant letters and cjk by 11 degrees but keep arrows and operators upright. box drawings retain a small gap between rows. block elements fill the line height.

both designs include arrows, math operators, check marks, geometric shapes and powerline separators. [sources/note](sources/note/) holds the pen strokes, monospace overrides and symbols.

## build

run from the repository root:

```sh
uv sync
uv run -m malo.note
uv run -m malo.build
uv run -m malo.build --family MaloNoteMono
uv run -m malo.build --family Malo --style Regular
uv run -m malo.build --style Bold --clean
uv run -m specimens.compare
```

`malo.note` builds both proportional weights. `malo.build` builds the monospace families. both filters repeat and combine. an unfiltered run or `--clean` clears only `build/cache/`, leaving local specimens, proofing files and packages intact.

local inputs in `sources/upstream/`:

- malokeley: `BerkeleyMono-Regular.ttf`, `BerkeleyMono-Oblique.ttf`, `BerkeleyMono-ExtraBold.ttf` and `BerkeleyMono-ExtraBold-Oblique.ttf`.
- maloto and malo note mono: `BerkeleyMono-Regular.ttf` and `BerkeleyMono-Bold.ttf`. the comparison specimen also needs `BerkeleyMono-Oblique.ttf` and `BerkeleyMono-Bold-Oblique.ttf`.
- malople: `MapleMonoNL[wght].ttf` and `MapleMonoNL-Italic[wght].ttf`.

the build downloads the latest wenyuan, geist mono and hack releases. meslo lg m (`v1.2.1`), noto sans mono (`NotoSansMono-v2.014`), openmono nerd (`v1.002`) and the alt-hack zero use pinned versions.

[specimens](specimens/) contains the preview and comparison template. `specimens.compare` reads all four local berkeley mono and malo note mono pairs and writes `build/specimens/note-specimen.html`. search by character or code point, or filter for missing characters, symbols and double-width text.

## build pipeline

- [latin](malo/latin.py) loads each source or draws [malo note](malo/note.py). maloto uses an 11-degree slant for italics, keeping box drawings, blocks and powerline separators upright.
- [cjk](malo/cjk.py) selects full-width wenyuan glyphs, pins weights 425 and 700 and scales the outlines to 95% of the latin em. the ideographic em centre aligns with the middle of the latin capitals. upright outlines are cached before applying the italic slant.
- [build](malo/build.py) merges the glyphs, sets a line height of 1.36 em and writes the family metadata. underline thickness is 0.1 em because ghostty uses that value to draw box lines.

to change the proportions, adjust `CJK_SCALE` in `malo/cjk.py` or `LINE_HEIGHT` in `malo/styles.py` and rebuild with `--clean`.

## licenses

meslo lg uses the apache license 2.0, derived from menlo and bitstream vera. berkeley mono is a commercial font from u.s. graphics, so malokeley, maloto and malo note mono, which carry its glyphs, can't be shared. geist mono, maple mono, noto sans mono and openmono use the sil open font license 1.1 without reserved font names. the icons in openmono nerd keep the licenses of their icon sets, listed in its [icon notes](https://github.com/anomalyco/openmono/blob/v1.002/fonts/OpenMonoNerd/NERD-FONTS.md). hack and alt-hack use the mit license, and the bitstream vera glyphs under hack use the bitstream vera license, which reserves the names bitstream and vera. wenyuan sans uses the sil open font license 1.1 with reserved font names, which is why this font uses a different name.
