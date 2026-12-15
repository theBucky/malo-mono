# malo

malo is a monospace font for mixed chinese and english text. latin glyphs come from [meslo lg m](https://github.com/andreberg/Meslo-Font), a customized version of menlo. cjk glyphs come from [wenyuan sans sc](https://github.com/takushun-wu/WenYuanFonts). every cjk glyph is exactly two latin cells wide, so code and markdown tables stay aligned.

variants swap the latin glyphs:

- malokeley: [berkeley mono](https://usgraphics.com/products/berkeley-mono)
- maloist: [geist mono](https://github.com/vercel/geist-font)
- malople: [maple mono](https://github.com/subframe7536/maple-font) nl, the cut without ligatures
- maloha: [hack](https://github.com/source-foundry/Hack), with the slashed zero from [alt-hack](https://github.com/source-foundry/alt-hack)
- maloto: [noto sans mono](https://github.com/notofonts/latin-greek-cyrillic), with arrows, triangles and powerline symbols from berkeley mono

## malo note

[malo note](fonts/MaloNote-Regular.ttf) is a proportional handwriting font for english. contextual alternates vary repeated letters in words such as `coffee` and `balloon`. `uv run note.py` builds this font from pen strokes.

[malo note mono](specimen.html#malonotemono) pairs the handwriting with wenyuan sans sc. a slashed zero and slab-serif `l` keep code readable. [regular](fonts/MaloNoteMono-Regular.ttf), [italic](fonts/MaloNoteMono-Italic.ttf), [bold](fonts/MaloNoteMono-Bold.ttf) and [bold italic](fonts/MaloNoteMono-BoldItalic.ttf) share the same grid. the italic styles slant latin and cjk by 11 degrees while keeping operators and arrows upright. the box strokes retain berkeley mono's gap between rows. block elements fill the line height.

both fonts include arrows, math operators, check marks, geometric shapes and the four powerline separators (`u+e0b0` to `u+e0b3`).

`uv run compare.py` reads the four local berkeley mono and malo note mono pairs and writes `build/note-specimen.html`. the specimen shows both glyphs for each code point, with filters for missing characters, symbols and double-width text.

## build

```sh
uv sync
uv run build.py                                # clear build/, then every font and style into fonts/
uv run build.py --family MaloNoteMono          # all four styles, reusing the cache
uv run build.py --family Malo --style Regular  # filters repeat and combine
uv run build.py --style Bold --clean           # clear build/ first
```

the build only reads these latin fonts from `sources/upstream/`, so place them there first:

- malokeley: the four berkeley mono files (`BerkeleyMono-Regular.ttf`, `-Oblique`, `-Bold`, `-Bold-Oblique`)
- malople: the two maple mono nl variable fonts (`MapleMonoNL[wght].ttf`, `MapleMonoNL-Italic[wght].ttf`)
- maloto and malo note mono: the two upright berkeley mono files (`BerkeleyMono-Regular.ttf`, `-Bold`)

wenyuan, geist mono and hack are downloaded from their latest github releases into `build/`, beside the intermediate fonts, so clearing `build/` also updates them. meslo lg m (tag `v1.2.1`), noto sans mono (tag `NotoSansMono-v2.014`) and the alt-hack zero (a pinned commit) are downloaded there too. open `specimen.html` in a browser to see every font.

## how the build works

1. cut wenyuan down to its full-width glyphs in the cjk ranges.
2. make a regular (425) and a bold (700) copy. scale the glyphs to 95% of the latin em, put each one in a double cell, and line up the middle of the cjk em box with the middle of the latin capitals. the result is cached in `build/`.
3. for italics, slant the cjk glyphs to the latin italic angle.
4. add the cjk glyphs to the latin font, set the line height to 1.36 em around the same middle, make the underline 0.1 em thick, set the fixed-pitch metrics, and rename the font. ghostty draws box drawing itself as thick as the underline, so every font gets the same box lines as berkeley mono.

latin glyphs stay as they ship, apart from the changes below. meslo bold has no box drawing, so malo bold takes those glyphs from meslo regular, the same ones meslo italic uses. geist mono ships as variable fonts with coding ligatures, which draw several characters in one cell, so maloist pins the weight at 420 and 700 and drops the ligatures. maple mono ships as variable fonts, so malople pins the weight at 400 and 700. maloha swaps in the slashed zero from alt-hack. noto sans mono ships as a variable upright font, so maloto pins the weight at 420 and 700 with default width. noto sans mono also lacks `↖↗↘↙∏∑∫฿` and the powerline symbols, draws `←↑→↓↔↕` thin and small, and sets `△▶▷▽◀◁` and the replacement character two cells wide, so maloto takes those and `■▲▼◊` from berkeley mono, scaled to the noto cell, with the powerline separators stretched to the line height. maloto then aligns the arrows and `-=<>+` between the x-height and cap middle, and slants glyphs 11 degrees for italics, keeping box drawing, block elements and powerline separators upright. the em size, cell width, the capital middle and the italic angle all come from the latin font. to change cjk size or line height, edit `CJK_SCALE` in `build.py` or `LINE_HEIGHT` in `styles.py` and rebuild with `--clean`.

## licenses

meslo lg uses the apache license 2.0, derived from menlo and bitstream vera. berkeley mono is a commercial font from u.s. graphics, so malokeley, maloto and malo note mono, which carry its glyphs, can't be shared. geist mono, maple mono and noto sans mono use the sil open font license 1.1 without reserved font names. hack and alt-hack use the mit license, and the bitstream vera glyphs under hack use the bitstream vera license, which reserves the names bitstream and vera. wenyuan sans uses the sil open font license 1.1 with reserved font names, which is why this font uses a different name.
