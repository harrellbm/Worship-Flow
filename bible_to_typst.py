#!/usr/bin/env python3
"""
bible_to_typst.py - turn exported Bible passages into a flat Typst worship document.

Each input file looks like this (Logos / ESV export):

    2026-12-14 Matthew 3:2-6 (ESV)

    "Repent, for the kingdom of heaven is at hand."

    For this is he who was spoken of by ...

    Scripture quotations are from the ESV(R) Bible ...      <- dropped

The output is ONE self-contained .typ file: the contents of worshipPlanning.typ
of the library (worshipPlanning_v2.typ, or worshipPlanning.typ if that's all you have)
are inlined at the top (no #import), followed by the page setup and one
#reading(...) / #gospel(...) block per input file.

Usage
-----
    python bible_to_typst.py 2026-12-14_02_Matthew_3_2-6.txt
    python bible_to_typst.py readings/                    # every *.txt in a folder
    python bible_to_typst.py a.txt b.txt c.txt -o advent3.typ --compile

Files are ordered by (date, sequence number, filename), where the sequence
number is the "_02_" part of names like 2026-12-14_02_Matthew_3_2-6.txt.
Files with different dates are written to separate documents, <date>.typ.

Reading type (Old Testament / Epistle / Holy Gospel / Psalm) is guessed from the
book name; use --type to override.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

LIB_NAMES = ("worshipPlanning_v2.typ", "worshipPlanning.typ")   # first one found wins

# --------------------------------------------------------------------------
# Reading kinds. These mirror the calls in the example document exactly.
# --------------------------------------------------------------------------
KINDS = {
    "ot":      dict(fn="reading", label="Old Testament", leader="r",  people="pe", resp=True),
    "epistle": dict(fn="reading", label="Epistle",       leader="r",  people="pe", resp=True),
    "gospel":  dict(fn="gospel",  label="Holy Gospel",   leader="pa", people="pe", resp=True),
    "psalm":   dict(fn="reading", label="Psalm",         leader="r",  people="pe", resp=False),
}

OT_BOOKS = {
    "genesis", "exodus", "leviticus", "numbers", "deuteronomy", "joshua", "judges",
    "ruth", "1 samuel", "2 samuel", "1 kings", "2 kings", "1 chronicles",
    "2 chronicles", "ezra", "nehemiah", "esther", "job", "proverbs", "ecclesiastes",
    "song of solomon", "song of songs", "isaiah", "jeremiah", "lamentations",
    "ezekiel", "daniel", "hosea", "joel", "amos", "obadiah", "jonah", "micah",
    "nahum", "habakkuk", "zephaniah", "haggai", "zechariah", "malachi",
}
GOSPEL_BOOKS = {"matthew", "mark", "luke", "john"}
PSALM_BOOKS = {"psalm", "psalms"}
EPISTLE_BOOKS = {  # everything else in the NT (Acts and Revelation included)
    "acts", "romans", "1 corinthians", "2 corinthians", "galatians", "ephesians",
    "philippians", "colossians", "1 thessalonians", "2 thessalonians", "1 timothy",
    "2 timothy", "titus", "philemon", "hebrews", "james", "1 peter", "2 peter",
    "1 john", "2 john", "3 john", "jude", "revelation",
}

VERSIONS = {"ESV": "English Standard Version"}

# Verbatim from the example document (page numbering with the cross ornaments).
PAGE_SETUP = r'''#set page(
        paper: "us-letter", 
        numbering: (..nums) => 
                  text(size: 11pt, baseline: -1.5pt, "\u{2720}  ") 
                  + nums
                    .pos()
                    .map(str)
                    .join(" of ") 
                  + text(size: 11pt, baseline: -1.5pt, "  \u{2720}"),
                )
#set text(font: "Linux Libertine", lang: "en", size: 19pt)
'''

HEADER_RE = re.compile(
    r"^(?:(?P<date>\d{4}-\d{2}-\d{2})\s+)?(?P<ref>.*?)(?:\s*\((?P<ver>[^)]+)\))?\s*$"
)
FILENAME_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<seq>\d+)_")
COPYRIGHT_RE = re.compile(r"^\s*Scripture quotations", re.IGNORECASE)


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
@dataclass
class Passage:
    path: Path
    date: str
    seq: int
    ref: str            # e.g. "Matthew 3:2-6"
    version: str        # e.g. "ESV"
    paragraphs: list[str] = field(default_factory=list)

    @property
    def book(self) -> str:
        m = re.match(r"^(.+?)\s+\d", self.ref)
        return m.group(1) if m else self.ref


def parse_passage(path: Path) -> Passage:
    raw = path.read_text(encoding="utf-8-sig")
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    # first non-empty line is the header
    idx = next((i for i, l in enumerate(lines) if l.strip()), None)
    if idx is None:
        raise ValueError("file is empty")
    m = HEADER_RE.match(lines[idx].strip())
    if not m or not m.group("ref") or not re.search(r"\d", m.group("ref")):
        raise ValueError(
            f"can't read the first line {lines[idx]!r}; expected "
            "'YYYY-MM-DD Book Chapter:Verses (ESV)'"
        )

    fm = FILENAME_RE.match(path.name)
    date = m.group("date") or (fm.group("date") if fm else "undated")
    seq = int(fm.group("seq")) if fm else 0
    version = (m.group("ver") or "ESV").strip().upper()

    # body: paragraphs separated by blank lines, stop at the copyright notice
    body = "\n".join(lines[idx + 1:])
    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        if COPYRIGHT_RE.match(block):
            break
        paragraphs.append("\n".join(l.strip() for l in block.split("\n") if l.strip()))
    if not paragraphs:
        raise ValueError("no scripture text found after the first line")

    return Passage(path, date, seq, m.group("ref").strip(), version, paragraphs)


def classify(book: str) -> str | None:
    key = re.sub(r"[.\s]+", " ", book).strip().lower()
    if key in GOSPEL_BOOKS:
        return "gospel"
    if key in PSALM_BOOKS:
        return "psalm"
    if key in EPISTLE_BOOKS:
        return "epistle"
    if key in OT_BOOKS:
        return "ot"
    return None


# --------------------------------------------------------------------------
# Typst generation
# --------------------------------------------------------------------------
_SPECIAL = re.compile(r"([\\#$*_`@<>\[\]~])")


def esc(line: str) -> str:
    """Escape one line of plain text so Typst markup shows it literally."""
    line = _SPECIAL.sub(r"\\\1", line)
    line = line.replace("//", "/\\/")
    line = re.sub(r"^(\s*)([=+\-/])", r"\1\\\2", line)   # heading / list markers
    line = re.sub(r"^(\d+)\.", r"\1\\.", line)           # "1." numbered list
    return line


def ref_markup(ref: str) -> str:
    """
    The library reads the reference line by *position* in Typst's token stream
    and needs exactly three tokens: "Book Chapter", ":", "verses".  Build them
    explicitly so unusual references (a whole psalm, 3:2-4:11, ...) still work.
    """
    m = re.match(r"^(?P<bc>.+?\s\d+)(?P<rest>.*)$", ref)
    if not m:
        return esc(ref) + "#h(0pt)#h(0pt)"
    bc, rest = esc(m.group("bc")), m.group("rest").strip()
    if not rest:                                   # "Psalm 23"
        return f"{bc}#h(0pt)#h(0pt)"
    if rest.startswith(":"):                       # "Matthew 3:2-6", "Matthew 3:2-4:11"
        return f"{bc}:#[{esc(rest[1:].strip())}]"
    return f"{bc}#[{esc(rest)}]#h(0pt)"            # "Isaiah 40-42"


def bool_(b: bool) -> str:
    return "true" if b else "false"


def render_block(p: Passage, kind: str, last: bool) -> str:
    k = KINDS[kind]
    page_bk = bool_(not last)      # no trailing blank page after the final reading
    if k["fn"] == "gospel":
        call = (f'#gospel(type:"{k["label"]}", intro:true, leader:"{k["leader"]}", '
                f'people:"{k["people"]}", resp:{bool_(k["resp"])}, pageBk: {page_bk})[')
    else:
        call = (f'#reading(type: "{k["label"]}", intro: true, resp: {bool_(k["resp"])}, '
                f'leader:"{k["leader"]}", people:"{k["people"]}", pageBk:{page_bk})[')

    body = "\n\n".join("\n".join(esc(l) for l in para.split("\n")) for para in p.paragraphs)
    # reference line, a blank (space-only) line, version line, then the text
    return f"{call}\n{ref_markup(p.ref)}\n \n{VERSIONS['ESV']}\n{body}\n]\n"


GUIDE_RE = re.compile(r"(?ms)^// >>> USER GUIDE BEGIN.*?^// <<< USER GUIDE END[^\n]*\n?")


def build_document(passages: list[Passage], lib_name: str, lib_text: str,
                   kind_override: str | None) -> str:
    lib_text = GUIDE_RE.sub("", lib_text).lstrip("\n")   # the user guide stays out of generated files
    out = [
        f"// Generated by bible_to_typst.py - service date {passages[0].date}",
        "// Sources: " + ", ".join(p.path.name for p in passages),
        "",
        f"// ===== {lib_name} (inlined) =====",
        lib_text.rstrip("\n"),
        f"// ===== end {lib_name} =====",
        "",
        PAGE_SETUP,
    ]
    for i, p in enumerate(passages):
        kind = kind_override or classify(p.book)
        if kind is None:
            warn(f"{p.path.name}: unrecognised book {p.book!r}; using Old Testament "
                 "(override with --type)")
            kind = "ot"
        if p.version != "ESV":
            warn(f"{p.path.name}: version {p.version} - the library only recognises "
                 "'English Standard Version', so the title line may render oddly")
        out.append(f"// {p.ref}  [{KINDS[kind]['label']}]")
        out.append(render_block(p, kind, last=(i == len(passages) - 1)))
    return "\n".join(out)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def find_lib(arg: str | None) -> Path:
    here = Path(__file__).resolve().parent
    candidates = [Path(arg)] if arg else [d / n for n in LIB_NAMES for d in (here, Path.cwd())]
    for c in candidates:
        if c.is_file():
            return c
    sys.exit(f"error: can't find {' or '.join(LIB_NAMES)} (looked next to the script and in "
             "the current folder); pass --lib PATH")


def collect_inputs(items: list[str]) -> list[Path]:
    files: list[Path] = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            files.extend(sorted(p.glob("*.txt")))
        elif p.is_file():
            files.append(p)
        else:
            sys.exit(f"error: no such file or folder: {item}")
    if not files:
        sys.exit("error: no input files")
    return files


def compile_typst(typ: Path) -> None:
    exe = shutil.which("typst")
    if exe:
        subprocess.run([exe, "compile", str(typ)], check=True)
        return
    try:
        import typst  # pip install typst
    except ImportError:
        sys.exit("error: --compile needs the typst CLI or `pip install typst`")
    typst.compile(str(typ), output=str(typ.with_suffix(".pdf")))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("inputs", nargs="+", help="passage .txt files or folders of them")
    ap.add_argument("-o", "--out", help="output .typ (only when all inputs share one date)")
    ap.add_argument("--lib", help="path to the Typst library (default: worshipPlanning_v2.typ "
                                  "next to this script, else worshipPlanning.typ)")
    ap.add_argument("--type", choices=sorted(KINDS), dest="kind",
                    help="force the reading type for every input")
    ap.add_argument("--compile", action="store_true", help="also compile the result to PDF")
    args = ap.parse_args()

    lib_path = find_lib(args.lib)
    lib_text = lib_path.read_text(encoding="utf-8-sig")

    passages = []
    for f in collect_inputs(args.inputs):
        try:
            passages.append(parse_passage(f))
        except ValueError as e:
            sys.exit(f"error: {f}: {e}")
    passages.sort(key=lambda p: (p.date, p.seq, p.path.name))

    by_date: dict[str, list[Passage]] = defaultdict(list)
    for p in passages:
        by_date[p.date].append(p)
    if args.out and len(by_date) > 1:
        sys.exit("error: inputs span several dates; drop -o to get one <date>.typ per date")

    for date, group in by_date.items():
        target = Path(args.out) if args.out else Path(f"{date}.typ")
        target.write_text(build_document(group, lib_path.name, lib_text, args.kind), encoding="utf-8")
        refs = "; ".join(p.ref for p in group)
        print(f"wrote {target}  ({len(group)} reading{'s' if len(group) != 1 else ''}: {refs})")
        if args.compile:
            compile_typst(target)


if __name__ == "__main__":
    main()