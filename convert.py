#!/usr/bin/env python3
"""
PDF converter wrapper around mineru CLI.

Features:
- Tracks conversion state in converted.json (success/failed/never_attempted)
- Skips PDFs that already have output directories
- Gives a PDF that shares its file name with a different PDF its own
  <stem>-<sha8> output dir; byte-identical copies convert once
- Routes each PDF by whether it has an embedded text layer, then walks a
  cheapest-first ladder of extractors until one produces dense enough markdown
- Processes PDFs sequentially (mineru spawns its own local API server per invocation)
- Uses file-based locking to prevent duplicate work across runs
"""

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

TRACKING_FILE = "converted.json"
PDF_MAGIC = b"%PDF-"

# Average chars/page above which a PDF is treated as having a usable text layer.
# Digital-native books land in the thousands; image-only scans land at ~1.
TEXT_LAYER_MIN_CHARS = 100

# A rung that produces less than this per page probably read an image-only PDF
# and returned page furniture. Treated as a miss so the ladder keeps going.
MIN_MD_CHARS_PER_PAGE = 50

# Pages with pathological vector graphics can stall the markdown writer.
PYMUPDF_GRAPHICS_LIMIT = 5000

# Text only, no image extraction: pymupdf4llm strips spaces out of image_path
# without creating the sanitized directory, so write_images=True blows up on any
# PDF with a space in its name. Figures come from the mineru rungs when needed.
_PYMUPDF_WORKER = """
import pathlib, sys, pymupdf4llm
pdf, out, limit = sys.argv[1], pathlib.Path(sys.argv[2]), int(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
md = pymupdf4llm.to_markdown(
    pdf,
    ignore_images=True,
    graphics_limit=limit,
    show_progress=False,
)
(out / (pathlib.Path(pdf).stem + ".md")).write_text(md, encoding="utf-8")
print(f"chars={len(md)}")
"""


def load_tracking(tracking_path: Path) -> dict:
    if tracking_path.exists():
        return json.loads(tracking_path.read_text())
    return {}


def save_tracking(tracking: dict, tracking_path: Path):
    tracking_path.write_text(json.dumps(tracking, indent=2, ensure_ascii=False))


def find_pdfs(input_dir: Path, recursive: bool = True) -> list[Path]:
    pattern = "**/*.pdf" if recursive else "*.pdf"
    pdfs = sorted(input_dir.glob(pattern))
    pdfs += sorted(input_dir.glob(pattern.replace(".pdf", ".PDF")))
    return pdfs


def is_already_converted(pdf_path: Path, output_dir: Path) -> bool:
    """Check if output directory exists with content (MineRU outputs dirs, not flat files)."""
    out = output_dir / pdf_path.stem
    if not out.is_dir():
        return False
    return any(f.stat().st_size > 0 for f in out.rglob("*") if f.is_file())


def scan_outputs(output_dir: Path) -> set[str]:
    """Return set of stems that have successful output directories."""
    successes = set()
    if not output_dir.is_dir():
        return successes
    for entry in output_dir.iterdir():
        if entry.is_dir() and entry.name not in (".locks",):
            if any(f.stat().st_size > 0 for f in entry.rglob("*") if f.is_file()):
                successes.add(entry.name)
    return successes


def is_valid_pdf(path: Path) -> bool:
    """Check PDF magic bytes (%PDF-)."""
    try:
        with open(path, "rb") as f:
            return f.read(5) == PDF_MAGIC
    except OSError:
        return False


def file_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unique_names(pdfs: list[Path], tracking: dict, alias_dir: Path) -> list[Path]:
    """Give every distinct PDF its own stem, which keys both outputs/ and tracking.

    Without this, a different paper.pdf elsewhere in the tree reads as already
    converted. The file tracking recorded for a stem (else the first one seen)
    keeps its name and byte-identical copies are dropped. Any other valid PDF is
    symlinked in as <stem>-<sha8>.pdf, the name the KB service gives duplicate
    uploads. A link, not just a key: mineru names its output dir after the file.
    """
    owners: dict[str, Path] = {}
    named = []
    for p in pdfs:
        src = (tracking.get(p.stem) or {}).get("source_pdf")
        owner = owners.setdefault(p.stem, Path(src) if src and Path(src).is_file() else p)
        # A non-PDF (e.g. a git-lfs stub) gets no alias: there is nothing to convert.
        if owner == p or not is_valid_pdf(p):
            named.append(p)
            continue
        digest = file_sha256(p)
        alias = alias_dir / f"{p.stem}-{digest[:8]}.pdf"
        if digest != file_sha256(owner) and not alias.is_symlink():
            alias.symlink_to(p)
            named.append(alias)
    return named


def probe_pdf(pdf_path: Path, sample: int = 12) -> tuple[bool | None, int]:
    """Return (has_text_layer, page_count). has_text_layer is None if unreadable.

    Samples pages spread through the document, skipping the first tenth — plenty
    of digital books ship a scanned cover that would drag the average down.
    """
    try:
        import pymupdf
    except ImportError:
        return (None, 0)
    try:
        with pymupdf.open(pdf_path) as doc:
            pages = doc.page_count
            if not pages:
                return (None, 0)
            start = pages // 10
            idxs = sorted({start + (i * (pages - start)) // sample for i in range(sample)})
            idxs = [i for i in idxs if i < pages] or [0]
            avg = sum(len(doc[i].get_text()) for i in idxs) / len(idxs)
            return (avg >= TEXT_LAYER_MIN_CHARS, pages)
    except Exception:
        return (None, 0)


def output_md_chars(pdf_path: Path, output_dir: Path) -> int:
    """Total bytes of markdown produced for this PDF across all extractor subdirs."""
    out = output_dir / pdf_path.stem
    if not out.is_dir():
        return 0
    return sum(f.stat().st_size for f in out.rglob("*.md"))


def is_thin(pdf_path: Path, output_dir: Path, pages: int) -> bool:
    """True if extracted markdown is too sparse to be a real conversion.

    Guards against the silent failure where a text-only extractor runs over an
    image-only PDF, writes a few hundred bytes of headers, and exits zero.
    """
    if not pages:
        return False
    return output_md_chars(pdf_path, output_dir) < pages * MIN_MD_CHARS_PER_PAGE


def parse_error_log(error_log: Path) -> set[str]:
    """Extract failed task names from error.log."""
    failed = set()
    if not error_log.exists():
        return failed
    text = error_log.read_text()
    for m in re.finditer(r"- task#\d+ \(([^)]+)\):", text):
        failed.add(m.group(1))
    return failed


def seed_tracking(
    input_dir: Path, output_dir: Path, error_log: Path, recursive: bool
) -> dict:
    """Build initial tracking state from outputs/ and error.log."""
    tracking: dict = {}
    now = datetime.now(timezone.utc).isoformat()

    successes = scan_outputs(output_dir)
    all_pdfs = find_pdfs(input_dir, recursive)
    pdf_by_stem: dict[str, Path] = {}
    for p in all_pdfs:
        pdf_by_stem[p.stem] = p

    for stem in successes:
        source = pdf_by_stem.get(stem, None)
        tracking[stem] = {
            "status": "success",
            "source_pdf": str(source.relative_to(input_dir)) if source else None,
            "timestamp": now,
        }

    failed_stems = parse_error_log(error_log)
    for stem in failed_stems:
        if stem not in tracking:
            source = pdf_by_stem.get(stem, None)
            tracking[stem] = {
                "status": "failed",
                "source_pdf": str(source.relative_to(input_dir)) if source else None,
                "timestamp": now,
            }

    return tracking


def try_lock(lock_path: Path) -> int | None:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_WRONLY)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.write(fd, str(os.getpid()).encode())
        return fd
    except (OSError, BlockingIOError):
        return None


def release_lock(fd: int, lock_path: Path):
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


def _run(cmd: list[str], timeout: int) -> tuple[int | None, float, str]:
    """Run a subprocess. Returns (returncode or None on timeout, elapsed, detail)."""
    start = time.monotonic()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        elapsed = time.monotonic() - start
        stderr = result.stderr[-500:] if result.stderr else ""
        stdout = result.stdout[-500:] if result.stdout else ""
        detail = (stderr or stdout or f"exit code {result.returncode}").strip()
        return (result.returncode, elapsed, detail)
    except subprocess.TimeoutExpired:
        return (None, time.monotonic() - start, "timeout")


def _run_mineru(
    pdf_path: Path, output_dir: Path, extra_args: list[str], timeout: int,
) -> tuple[bool, float, str]:
    """Run mineru on a single PDF. Returns (success, elapsed, detail)."""
    cmd = [
        "uv", "run", "mineru",
        "-p", str(pdf_path),
        "-o", str(output_dir),
        *extra_args,
    ]
    rc, elapsed, detail = _run(cmd, timeout)
    if rc == 0 and is_already_converted(pdf_path, output_dir):
        return (True, elapsed, "")
    return (False, elapsed, detail)


def _run_pymupdf(
    pdf_path: Path, output_dir: Path, timeout: int,
) -> tuple[bool, float, str]:
    """Extract markdown with pymupdf4llm — the fast path for PDFs with a text layer.

    Roughly 1s/page and no model inference, versus minutes/page for a VLM backend.
    Drops display equations, so formula-heavy books are better served by a
    later mineru rung if this one comes back thin.
    """
    out = output_dir / pdf_path.stem / "pymupdf"
    cmd = [
        sys.executable, "-c", _PYMUPDF_WORKER,
        str(pdf_path), str(out), str(PYMUPDF_GRAPHICS_LIMIT),
    ]
    rc, elapsed, detail = _run(cmd, timeout)
    if rc == 0 and output_md_chars(pdf_path, output_dir) > 0:
        return (True, elapsed, "")
    return (False, elapsed, detail)


def build_ladder(
    pdf_path: Path,
    output_dir: Path,
    mineru_args: list[str],
    lang: str,
    timeout: int,
    has_text: bool | None,
) -> list[tuple[str, object]]:
    """Ordered cheapest-first extractor attempts, routed by text layer.

    An unreadable probe (None) gets the text-layer ladder: its rungs fail fast and
    cheap on a scan, whereas starting with OCR would burn hours on a book that
    only needed pdftotext.
    """
    def mineru(args: list[str]):
        return lambda: _run_mineru(pdf_path, output_dir, args, timeout)

    if has_text is False:
        return [
            ("mineru-ocr", mineru(["-b", "pipeline", "-m", "ocr", "-l", lang])),
            ("mineru-hybrid", mineru(mineru_args)),
        ]
    return [
        ("pymupdf4llm", lambda: _run_pymupdf(pdf_path, output_dir, timeout)),
        ("mineru-txt", mineru(["-b", "pipeline", "-m", "txt", "-l", lang, "-f", "true"])),
        ("mineru-hybrid", mineru(mineru_args)),
    ]


def needs_conversion(
    pdf_path: Path,
    output_dir: Path,
    tracking: dict,
    force: bool,
    retry_failed: bool = False,
    max_attempts: int = 0,
) -> bool:
    """Decide whether to (re)convert. Owns the skip policy for the whole run.

    A previous run that timed out mid-flight can leave partial output behind, so
    tracking status wins over the on-disk check — otherwise failed and thin
    entries would look converted and never get retried.

    Failures are skipped by default: every rung of the ladder already missed, so a
    retry costs the full timeout budget on a 1000-page book to almost certainly
    fail again. Pass --retry-failed after fixing an extractor.
    """
    if force:
        return True
    entry = tracking.get(pdf_path.stem) or {}
    status = entry.get("status")
    if status == "success":
        return False
    if status in ("failed", "thin"):
        if not retry_failed:
            return False
        if max_attempts and entry.get("attempts", 1) >= max_attempts:
            return False
        return True
    # 'invalid' and unknown fall through: re-validating is cheap, and it lets a
    # replaced download heal itself without needing --force.
    return not is_already_converted(pdf_path, output_dir)


def convert_one(
    pdf_path: Path,
    output_dir: Path,
    extra_args: list[str],
    lang: str,
    lock_dir: Path,
    tracking: dict,
    tracking_path: Path,
    timeout: int,
    fallback: bool = True,
    retry: bool = False,
) -> tuple[Path, bool, str]:
    """Convert a single PDF by walking the extractor ladder. Returns (path, success, message)."""
    lock_path = lock_dir / f"{pdf_path.stem}.lock"
    source = str(pdf_path.resolve())  # unique_names aliases are temp symlinks

    if not retry and is_already_converted(pdf_path, output_dir):
        return (pdf_path, True, "skipped (already converted)")

    # Validate PDF magic bytes
    if not is_valid_pdf(pdf_path):
        now = datetime.now(timezone.utc).isoformat()
        tracking[pdf_path.stem] = {
            "status": "invalid",
            "source_pdf": source,
            "timestamp": now,
            "error": "not a valid PDF (bad magic bytes)",
        }
        save_tracking(tracking, tracking_path)
        return (pdf_path, False, "SKIPPED (not a valid PDF)")

    fd = try_lock(lock_path)
    if fd is None:
        return (pdf_path, True, "skipped (locked by another process)")

    try:
        if not retry and is_already_converted(pdf_path, output_dir):
            return (pdf_path, True, "skipped (already converted)")

        has_text, pages = probe_pdf(pdf_path)
        layer = {True: "text", False: "scan", None: "unknown"}[has_text]
        print(f"[START] {pdf_path.name} ({pages}p, {layer})")
        now = datetime.now(timezone.utc).isoformat()

        ladder = build_ladder(pdf_path, output_dir, extra_args, lang, timeout, has_text)
        if not fallback:
            ladder = ladder[:1]

        errors = []
        for name, run in ladder:
            ok, elapsed, detail = run()
            if ok and not is_thin(pdf_path, output_dir, pages):
                tracking[pdf_path.stem] = {
                    "status": "success",
                    "converter": name,
                    "pages": pages,
                    "text_layer": has_text,
                    "source_pdf": source,
                    "timestamp": now,
                }
                save_tracking(tracking, tracking_path)
                return (pdf_path, True, f"done in {elapsed:.1f}s ({name})")

            reason = "output too thin" if ok else detail[:200]
            errors.append(f"{name}: {reason}")
            print(f"  [NEXT] {name} miss ({reason[:80]}), trying next rung...")

        # Every rung missed. Anything on disk is thin rather than absent, so keep it
        # and flag it — a partial extraction is worth reviewing, not discarding.
        chars = output_md_chars(pdf_path, output_dir)
        status = "thin" if chars else "failed"
        prior = (tracking.get(pdf_path.stem) or {}).get("attempts", 0)
        tracking[pdf_path.stem] = {
            "status": status,
            "attempts": prior + 1,
            "pages": pages,
            "text_layer": has_text,
            "md_chars": chars,
            "source_pdf": source,
            "timestamp": now,
            "error": " | ".join(errors)[:400],
        }
        save_tracking(tracking, tracking_path)
        return (pdf_path, False, f"{status.upper()} ({' | '.join(errors)})")

    except Exception as e:
        return (pdf_path, False, f"FAILED ({e})")
    finally:
        release_lock(fd, lock_path)


def main():
    parser = argparse.ArgumentParser(description="PDF conversion wrapper using mineru")
    parser.add_argument("input_dir", help="Directory or PDF file to convert")
    parser.add_argument("--output-dir", "-o", default="outputs/", help="Output directory (default: outputs/)")
    parser.add_argument("--recursive", action="store_true", default=True, help="Recurse into subdirectories")
    parser.add_argument("--no-recursive", action="store_false", dest="recursive")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be converted without doing it")
    parser.add_argument("--force", "-f", action="store_true", help="Ignore tracking state and retry failed/attempted conversions")
    parser.add_argument("--backend", "-b", default="hybrid-auto-engine", help="Backend (default: hybrid-auto-engine)")
    parser.add_argument("--method", "-m", default="auto", help="Method: auto|txt|ocr (default: auto)")
    parser.add_argument("--lang", "-l", default="en", help="Language (default: en)")
    parser.add_argument("--timeout", type=int, default=1200, help="Per-file subprocess timeout in seconds (default: 1200)")
    parser.add_argument("--no-fallback", action="store_true", help="Only try the first ladder rung, no fallbacks")
    parser.add_argument("--retry-failed", action="store_true", help="Re-attempt files marked failed/thin (skipped by default)")
    parser.add_argument("--max-attempts", type=int, default=0, help="With --retry-failed, stop retrying after this many attempts (0 = unlimited)")
    parser.add_argument("--error-log", default="error.log", help="Path to error.log for seeding tracking (default: error.log)")
    parser.add_argument(
        "--seed-tracking", action="store_true",
        help="Seed converted.json from outputs/ and error.log, then exit",
    )

    args = parser.parse_args()

    input_path = Path(args.input_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    lock_dir = output_dir / ".locks"
    error_log = Path(args.error_log).resolve()
    tracking_path = output_dir / TRACKING_FILE

    output_dir.mkdir(parents=True, exist_ok=True)
    lock_dir.mkdir(parents=True, exist_ok=True)

    # Handle single file vs directory
    single_file = None
    if input_path.is_file():
        single_file = input_path
        input_dir = input_path.parent
    else:
        input_dir = input_path

    # Seed tracking if requested or if tracking file doesn't exist
    if args.seed_tracking or not tracking_path.exists():
        print("Seeding tracking file from outputs/ and error.log...")
        tracking = seed_tracking(input_dir, output_dir, error_log, args.recursive)
        save_tracking(tracking, tracking_path)
        success_count = sum(1 for v in tracking.values() if v["status"] == "success")
        failed_count = sum(1 for v in tracking.values() if v["status"] == "failed")
        print(f"Tracking seeded: {success_count} success, {failed_count} failed")
        if args.seed_tracking:
            return

    tracking = load_tracking(tracking_path)

    extra_args = [
        "-b", args.backend,
        "-m", args.method,
        "-l", args.lang,
    ]

    pdfs = [single_file] if single_file else find_pdfs(input_dir, args.recursive)
    aliases = tempfile.TemporaryDirectory(prefix="convert-aliases-")  # removed when main() returns
    all_pdfs = unique_names(pdfs, tracking, Path(aliases.name))
    print(f"Found {len(pdfs)} PDF(s) in {input_dir} ({len(pdfs) - len(all_pdfs)} identical copies)")

    to_convert = [
        p for p in all_pdfs
        if needs_conversion(
            p, output_dir, tracking, args.force,
            retry_failed=args.retry_failed, max_attempts=args.max_attempts,
        )
    ]

    already_done = len(all_pdfs) - len(to_convert)

    retrying = sum(
        1 for p in to_convert
        if tracking.get(p.stem, {}).get("status") in ("failed", "thin")
    )
    never_attempted = len(to_convert) - retrying

    print(f"Already converted: {already_done}")
    print(f"To convert: {len(to_convert)} (retrying {retrying} failed/thin, {never_attempted} new)")
    print()

    if args.dry_run:
        for pdf in to_convert:
            status = tracking.get(pdf.stem, {}).get("status", "new")
            has_text, pages = probe_pdf(pdf)
            ladder = build_ladder(pdf, output_dir, extra_args, args.lang, args.timeout, has_text)
            layer = {True: "text", False: "scan", None: "unknown"}[has_text]
            print(f"  [WOULD CONVERT] {pdf.name} ({status}, {pages}p, {layer} -> {ladder[0][0]})")
        return

    if not to_convert:
        if single_file:
            status = tracking.get(single_file.stem, {}).get("status", "unknown")
            print(f"Nothing to do: {single_file.name} is already converted (status: {status})")
            # Quote the path in case it has spaces
            quoted_path = f'"{args.input_dir}"'
            print(f"Use --force to retry anyway: convert.py --force {quoted_path}")
        else:
            print("Nothing to do.")
        return

    succeeded = 0
    failed = 0
    skipped = 0
    failures = []

    for i, pdf in enumerate(to_convert, 1):
        print(f"\n[{i}/{len(to_convert)}]", end=" ")
        pdf_path, success, message = convert_one(
            pdf, output_dir, extra_args, args.lang, lock_dir, tracking, tracking_path,
            args.timeout,
            fallback=not args.no_fallback,
            retry=tracking.get(pdf.stem, {}).get("status") in ("failed", "thin") or args.force,
        )
        if "skipped" in message:
            skipped += 1
            print(f"  [SKIP] {pdf_path.name}: {message}")
        elif success:
            succeeded += 1
            print(f"  [DONE] {pdf_path.name}: {message}")
        else:
            failed += 1
            failures.append((pdf_path.name, message))
            print(f"  [FAIL] {pdf_path.name}: {message}")

    print()
    print(f"Results: {succeeded} succeeded, {failed} failed, {skipped} skipped")

    if failures:
        print("\nFailed files:")
        for name, msg in failures:
            print(f"  - {name}: {msg}")
        sys.exit(1)


if __name__ == "__main__":
    main()
