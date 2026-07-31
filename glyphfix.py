#!/usr/bin/env python3
"""Repair TeX glyph mangling in extracted markdown, resolved per font.

Books typeset in Computer Modern often ship fonts whose ToUnicode CMap is missing
or wrong for the low glyph slots (0x00-0x1F). Those slots hold Greek letters,
ligatures and math operators, and a broken CMap renders them as arrows or
dingbats: "di<U+21B5>erent" for "different", "v<U+21E1>" for "v_pi".

A text-level find/replace cannot fix this, because the same glyph slot means
different things in different fonts. Slot 0x0B is the ff ligature in CMR (roman
text) and alpha in CMMI (math italic) — a global replace of U+21B5 would turn
every alpha in Sutton & Barto into "ff".

So the mapping is derived per font, from the PDF itself:

  1. get_texttrace() gives every drawn character as (unicode, glyph_id) along
     with the font that drew it.
  2. For the low slots, glyph_id == slot + 1 (glyph 0 is .notdef, and these
     Type 1 subsets order the low glyphs by encoding slot).
  3. The font family determines the encoding table, which says what the slot
     should have produced.
  4. A character is only rewritten when it extracted as an arrow/dingbat/symbol
     AND the table has an answer. On a PDF with a sound CMap the extracted
     character already matches the table and nothing changes.

Repairs are collected as whole-token pairs (mangled -> repaired) so they can be
applied to markdown that has lost all font information. A token that resolves
two different ways across fonts is reported, never guessed.
"""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

# TeX encodings, low slots only — that is where the collisions live.
# Cross-checked against this corpus: CMMI 0x0B/0x12/0x19/0x1C and CMSY 0x03 all
# match the characters those books were meant to show.
OT1_TEXT = (
    "ΓΔΘΛΞΠΣΥΦΨΩ"  # 00-0A Greek caps
    "ﬀﬁﬂﬃﬄ"                                      # 0B-0F ff fi fl ffi ffl
    "ıȷ"                                                        # 10-11 dotless i, j
    "`´ˇ˘¯˚¸"                          # 12-18 accents
    "ßæœøÆŒØ"                          # 19-1F ss ae oe o AE OE O
)

CMMI_MATH_ITALIC = (
    "ΓΔΘΛΞΠΣΥΦΨΩ"  # 00-0A Greek caps
    "αβγδεζηθικλ"  # 0B-15 alpha..lambda
    "μνξπρστυφχ"        # 16-1F mu..chi
)

CMSY_MATH_SYMBOL = (
    "−·×∗÷⋄±∓"                    # 00-07
    "⊕⊖⊗⊘⊙○∘•"                    # 08-0F
    "≍≡⊆⊇≤≥⪯⪰"                    # 10-17
    "∼≈⊂⊃≪≫≺≻"                    # 18-1F
)

ENCODINGS = {
    "text": OT1_TEXT,
    "math-italic": CMMI_MATH_ITALIC,
    "math-symbol": CMSY_MATH_SYMBOL,
}

# The encoding tables are typographically honest — slot 0x0B really is the ff
# ligature — but a corpus nobody can grep is no better than a mangled one:
# "di<U+FB00>erent" does not match a search for "different". Expanded by default.
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}

# Font name prefix -> encoding family. Longest prefix wins, so CMMIB beats CMMI
# and CMBSY beats CMB.
FAMILY_PREFIXES = [
    ("CMMIB", "math-italic"),
    ("CMMI", "math-italic"),
    ("CMBSY", "math-symbol"),
    ("CMSY", "math-symbol"),
    ("CMR", "text"),
    ("CMBX", "text"),
    ("CMTI", "text"),
    ("CMSL", "text"),
    ("CMSS", "text"),
    ("CMCSC", "text"),
    ("CMDUNH", "text"),
    ("CMFF", "text"),
    ("CMU", "text"),
    ("CMB", "text"),
    # Deliberately absent: CMTT (typewriter uses a different low-slot layout,
    # arrows and quotes instead of ligatures) and CMEX/MSAM/MSBM/EU* (extensible
    # delimiters and AMS symbol sets). Those get reported, not rewritten.
]

# Unicode blocks a Computer Modern low slot has no business extracting as.
SYMBOL_RANGES = [
    (0x2190, 0x21FF),  # arrows
    (0x2300, 0x23FF),  # misc technical
    (0x2500, 0x25FF),  # box drawing, geometric shapes
    (0x2600, 0x27BF),  # misc symbols, dingbats
    (0x2B00, 0x2BFF),  # misc symbols and arrows
    (0xFFFD, 0xFFFD),  # replacement character
]

MAX_LOW_GID = 0x20


def is_symbolish(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in SYMBOL_RANGES)


def family_of(fontname: str) -> str | None:
    """Map a PDF font name to an encoding family, or None if unhandled.

    Subset fonts arrive as 'ABCDEF+CMR10'; the prefix carries no information.
    """
    name = fontname.split("+")[-1].split("-")[0].upper()
    best = None
    for prefix, family in FAMILY_PREFIXES:
        if name.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, family)
    return best[1] if best else None


def expected_char(family: str, gid: int, expand_ligatures: bool = True) -> str | None:
    table = ENCODINGS.get(family)
    if not table or not 1 <= gid <= MAX_LOW_GID:
        return None
    slot = gid - 1
    if slot >= len(table):
        return None
    ch = table[slot]
    return LIGATURES.get(ch, ch) if expand_ligatures else ch


def learn_font_map(doc, last: int, expand_ligatures: bool = True) -> tuple[dict, Counter, Counter]:
    """Pass A: what does each (font, mangled character) actually mean?

    Uses get_texttrace because it is the only extraction mode that exposes the
    glyph id alongside the unicode the CMap claimed.
    """
    font_map: dict[tuple[str, str], str] = {}
    per_font = Counter()      # (font, mangled, gid, fixed) -> count
    unresolved = Counter()    # (font, mangled, gid) -> count

    for pno in range(last):
        for span in doc[pno].get_texttrace():
            if span.get("type"):  # 1 = stroked, 2 = clipped — not body text
                continue
            font = (span.get("font") or "?").split("+")[-1]
            family = family_of(font)
            for ucs, gid, _origin, _bbox in span["chars"]:
                ch = chr(ucs)
                if not is_symbolish(ch):
                    continue
                want = expected_char(family, gid, expand_ligatures) if family else None
                if want:
                    font_map[(font, ch)] = want
                    per_font[(font, ch, gid, want)] += 1
                else:
                    unresolved[(font, ch, gid)] += 1
    return font_map, per_font, unresolved


def collect_tokens(doc, last: int, font_map: dict) -> dict[str, Counter]:
    """Pass B: whole-token repairs, using MuPDF's own word spacing.

    texttrace cannot be tokenised reliably — its per-character bbox is the ink
    extent, not the advance width, so narrow letters leave phantom gaps that
    split 'di<ff>erent' into three pieces. get_text('dict') hands back a properly
    spaced string per span, and a span has exactly one font, which is all the
    mapping needs.
    """
    repairs: dict[str, Counter] = defaultdict(Counter)
    for pno in range(last):
        page = doc[pno].get_text("dict", flags=0)
        for block in page["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    font = (span.get("font") or "?").split("+")[-1]
                    for token in span.get("text", "").split():
                        if not any(is_symbolish(c) for c in token):
                            continue
                        fixed = "".join(font_map.get((font, c), c) for c in token)
                        if fixed != token:
                            repairs[token][fixed] += 1
    return repairs


def scan(
    pdf_path: Path,
    pages: int | None = None,
    majority: float = 0.9,
    expand_ligatures: bool = True,
) -> dict:
    """Walk the PDF and build the per-font repair plan."""
    import pymupdf

    with pymupdf.open(pdf_path) as doc:
        last = doc.page_count if pages is None else min(pages, doc.page_count)
        font_map, per_font, unresolved = learn_font_map(doc, last, expand_ligatures)
        repairs = collect_tokens(doc, last, font_map)

    plan, conflicts = {}, {}
    for mangled, options in repairs.items():
        if len(options) == 1:
            plan[mangled] = options.most_common(1)[0][0]
            continue
        # A bare symbol can legitimately mean two things (CMMI pi vs CMSY approx).
        # Markdown has no font left to disambiguate with, so take a dominant
        # reading and report anything closer than that.
        top, n = options.most_common(1)[0]
        if n / sum(options.values()) >= majority:
            plan[mangled] = top
            conflicts[mangled] = {"applied": top, "counts": dict(options)}
        else:
            conflicts[mangled] = {"applied": None, "counts": dict(options)}

    # Token matching only reaches text that survived extraction intact. pymupdf4llm
    # rewrites 'v<pi>(s)' as '_v<pi>_ ( _s_ )', so the PDF token never appears
    # verbatim in the markdown. Those leftovers get a character-level pass, decided
    # by how the whole document used the character rather than by one font.
    char_votes: dict[str, Counter] = defaultdict(Counter)
    for (_font, ch, _gid, want), n in per_font.items():
        char_votes[ch][want] += n
    char_plan = {}
    for ch, options in char_votes.items():
        top, n = options.most_common(1)[0]
        if n / sum(options.values()) >= majority:
            char_plan[ch] = top

    return {
        "plan": plan,
        "char_plan": char_plan,
        "char_votes": char_votes,
        "conflicts": conflicts,
        "per_font": per_font,
        "unresolved": unresolved,
        "occurrences": sum(sum(o.values()) for o in repairs.values()),
    }


def apply_plan(
    text: str, plan: dict[str, str], char_plan: dict[str, str] | None = None,
) -> tuple[str, int, int]:
    """Replace mangled tokens, then mop up stragglers character by character.

    Tokens are done longest first so a substring never wins over the word that
    contains it, and bounded by non-alphanumerics rather than \\b — the mangled
    characters are symbols, so a real word boundary lands in the wrong place.
    """
    tokens = 0
    for mangled in sorted(plan, key=len, reverse=True):
        pattern = r"(?<![A-Za-z0-9])" + re.escape(mangled) + r"(?![A-Za-z0-9])"
        text, n = re.subn(pattern, plan[mangled].replace("\\", "\\\\"), text)
        tokens += n

    chars = 0
    for ch, want in (char_plan or {}).items():
        chars += text.count(ch)
        text = text.replace(ch, want)
    return text, tokens, chars


def find_markdown(pdf_path: Path, output_dir: Path, explicit: Path | None) -> list[Path]:
    if explicit:
        return [explicit]
    return sorted((output_dir / pdf_path.stem).rglob("*.md"))


def describe(ch: str) -> str:
    try:
        return unicodedata.name(ch)
    except ValueError:
        return "?"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--output-dir", type=Path, default=Path("outputs"))
    ap.add_argument("--md", type=Path, help="Markdown file to repair (default: every .md under outputs/<stem>/)")
    ap.add_argument("--pages", type=int, help="Only scan the first N pages (faster survey)")
    ap.add_argument("--apply", action="store_true", help="Rewrite the markdown in place (default: report only)")
    ap.add_argument("--json", action="store_true", help="Emit the repair plan as JSON")
    ap.add_argument("--limit", type=int, default=25, help="Rows to show per table (default: 25)")
    ap.add_argument(
        "--majority", type=float, default=0.9,
        help="For tokens that resolve two ways, apply the dominant reading at or above "
             "this share; below it, leave the token alone (default: 0.9)",
    )
    ap.add_argument(
        "--keep-ligatures", action="store_true",
        help="Emit typographic ligatures (ﬀ) instead of expanding them to ASCII (ff)",
    )
    ap.add_argument(
        "--no-residual", action="store_true",
        help="Skip the character-level mop-up pass, repair whole tokens only",
    )
    args = ap.parse_args()

    if not args.pdf.exists():
        print(f"error: {args.pdf} not found", file=sys.stderr)
        return 2

    result = scan(args.pdf, args.pages, args.majority, not args.keep_ligatures)
    plan, per_font = result["plan"], result["per_font"]

    if args.json:
        print(json.dumps({"plan": plan, "conflicts": result["conflicts"]}, ensure_ascii=False, indent=2))
        return 0

    print(f"{args.pdf.name}: {result['occurrences']} mangled occurrences, {len(plan)} distinct tokens")
    print()

    if per_font:
        print("Per-font glyph resolution:")
        print(f"  {'font':<10} {'got':<4} {'gid':>4} {'slot':>5}  {'->':<4} n")
        for (font, ch, gid, want), n in per_font.most_common(args.limit):
            print(f"  {font:<10} {ch:<4} {gid:>4} {gid - 1:>#5x}  {want:<4} {n}")
        print()

    if plan:
        print("Token repairs (most frequent):")
        ranked = sorted(plan.items(), key=lambda kv: -len(kv[0]))[: args.limit]
        for mangled, fixed in ranked:
            print(f"  {mangled}  ->  {fixed}")
        print()

    if result["conflicts"]:
        print("Ambiguous — same token resolves more than one way:")
        for mangled, info in list(result["conflicts"].items())[: args.limit]:
            verdict = f"applied {info['applied']}" if info["applied"] else "left untouched"
            print(f"  {mangled}  ->  {info['counts']}  ({verdict})")
        print()

    if result["char_plan"]:
        residual = "  ".join(f"{ch}->{want}" for ch, want in sorted(result["char_plan"].items()))
        print(f"Residual character pass: {residual}")
        print()

    if result["unresolved"]:
        print("Unresolved (no encoding table for this font):")
        for (font, ch, gid), n in result["unresolved"].most_common(args.limit):
            print(f"  {font:<10} {ch}  gid={gid:<4} slot={gid - 1:#x}  n={n}   {describe(ch)}")
        print()

    if not args.apply:
        print("Report only. Re-run with --apply to rewrite the markdown.")
        return 0

    targets = find_markdown(args.pdf, args.output_dir, args.md)
    if not targets:
        print("No markdown found to repair.", file=sys.stderr)
        return 1

    char_plan = {} if args.no_residual else result["char_plan"]
    for md in targets:
        original = md.read_text(encoding="utf-8")
        repaired, tokens, chars = apply_plan(original, plan, char_plan)
        if tokens or chars:
            md.write_text(repaired, encoding="utf-8")
        tag = "[FIXED]" if tokens or chars else "[CLEAN]"
        print(f"  {tag} {md}: {tokens} tokens, {chars} residual chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
