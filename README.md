# PDF to markdown

Two command-line tools. `convert.py` makes markdown from PDF files. `glyphfix.py`
corrects wrong characters in the markdown.

Both tools need `uv`. Install the dependencies first:

```bash
uv sync
```

## convert.py

`convert.py` reads each PDF and writes markdown to `outputs/<name>/`. It records
the result of each file in `outputs/converted.json`.

Two PDFs in different directories can have the same name but different content.
The PDF that the tool converted first keeps `outputs/<name>/`. Each other PDF goes
to `outputs/<name>-<hash>/`, where `<hash>` is the first 8 characters of the
SHA-256 of the file. The tool converts a copy that is identical byte for byte only
one time.

The tool first looks at the text layer of the PDF. Then it selects the extractors
to use, from the least costly to the most costly:

| Text layer | Order of extractors |
|---|---|
| Present | `pymupdf4llm` → `mineru` (txt) → `mineru` (hybrid) |
| Absent | `mineru` (ocr) → `mineru` (hybrid) |

This order is important. A book of 1000 pages that has a text layer needs
approximately 50 seconds with `pymupdf4llm`. The same book needs more than 20
minutes with a vision model, and usually stops at the time limit.

If an extractor writes less markdown than 50 characters for each page, the tool
does not accept the result. It then tries the next extractor.

```bash
# Convert one file
uv run convert.py book.pdf

# Convert a directory and its subdirectories
uv run convert.py ~/Documents/pdfs --recursive

# Show the plan, but do not convert
uv run convert.py ~/Documents/pdfs --dry-run
```

Files that failed before are not tried again. Use `--retry-failed` after you
correct an extractor. Use `--max-attempts N` to stop after N attempts.

## glyphfix.py

Books that use Computer Modern fonts often have a wrong or missing ToUnicode map.
The extracted markdown then shows arrows and symbols in place of letters. For
example, `di↵erent` in place of `different`.

You cannot correct this with a find and replace operation, because one glyph
position has more than one meaning. Position `0x0B` is the `ff` ligature in a text
font, but it is the letter alpha in a math font. If you replace all `↵`
characters with `ff`, you damage each alpha in the document.

`glyphfix.py` reads the glyph number and the font of each character from the PDF.
Then it finds the correct character in the encoding table of that font family.

The tool only changes a character if the character is an arrow or a symbol, and
the table gives an answer. If the PDF has a correct ToUnicode map, the tool
changes nothing.

```bash
# Show the corrections, but do not write
uv run glyphfix.py book.pdf

# Write the corrections to the markdown
uv run glyphfix.py book.pdf --apply
```

The tool shows you three groups:

- **Token repairs** — whole words it corrected.
- **Ambiguous** — words with more than one possible correction. The tool uses the
  most frequent correction if it is 90% or more of the occurrences. If not, the
  tool makes no change. Use `--majority` to change this limit.
- **Unresolved** — characters in a font family that has no encoding table, for
  example `CMEX` or `MSAM`. The tool does not change these characters. Add the
  table to `ENCODINGS` if you need them.

Ligatures become ASCII characters, because `di<U+FB00>erent` does not match a
search for `different`. Use `--keep-ligatures` to keep the typographic form.
