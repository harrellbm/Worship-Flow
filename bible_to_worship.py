#!/usr/bin/env python3
"""
bible_to_worship.py

Takes Bible references (via CLI arguments, TSV schedule, text file, stdin, or
interactive prompts), pulls the ESV text from BibleGateway, and outputs per
service/date or reference set into <out>/<date>/ (or <out>/undated/):
  * FreeShow show files (.show, JSON)
  * Plain text files (.txt) - the passage as it is printed (natural paragraphs
    and poetry lines, NOT the slide breaks)
  * Self-contained Typst worship documents (.typ, with unused library functions
    and extra library comments/docs stripped, plus optional compiled PDFs with
    --compile)

Examples
--------
    python bible_to_worship.py --file yaag_2026_2027.tsv
    python bible_to_worship.py --file references.txt --compile
    python bible_to_worship.py "John 3:16-18" "Psalm 23" --out ./out
    python bible_to_worship.py --file advent3.txt --type epistle --compile
    python bible_to_worship.py

Install dependencies:
    pip install requests beautifulsoup4
    # Optional for --compile: typst CLI or `pip install typst`
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from itertools import groupby
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# --------------------------------------------------------------------------- #
# Easy-to-edit defaults (change values here to update defaults across CLI & prompts)
# --------------------------------------------------------------------------- #
DEFAULTS = {
    "output_dir": Path.home() / "Downloads",  # Root output folder
    "output_format": "both",                  # "slides" | "typst" | "both"
    "typst_out": None,                        # Custom .typ path or None for <out>/<date>/<date>.typ
    "lib_path": None,                         # Typst library path or None for auto-detect
    "reading_type": None,                     # Force "ot" | "epistle" | "gospel" | "psalm" | "responsive" or None (auto)
    "responsive": False,                      # True = alternating Pastor/People reading for everything
    "font_size": 120,                         # Slide font size in px (FreeShow's own unit, 1920x1080 canvas)
    "max_chars": None,                        # Optional max chars per slide or None (auto-fit to box)
    "per_verse": False,                       # True = one slide per verse; False = passage slides
    "verse_numbers": False,                   # True = include verse numbers
    "verse_per_line": False,                  # True = start each verse on a new line
    "no_ref_line": False,                     # True = hide bottom slide reference label
    "year": None,                             # Starting year for yearless dates or None (auto/prompt)
    "include_optional": False,                # True = include parenthetical optional verses from files
    "compile_pdf": False,                     # True = compile generated .typ files to .pdf
    "overwrite": False,                       # True = regenerate existing .show/.txt files
    "delay": 2.0,                             # Seconds between BibleGateway requests
}

# --------------------------------------------------------------------------- #
# BibleGateway & FreeShow constants
# --------------------------------------------------------------------------- #
BASE_URL = "https://www.biblegateway.com/passage/"
VERSION = "ESV"
ESV_COPYRIGHT = (
    "Scripture quotations are from the ESV\u00ae Bible (The Holy Bible, English "
    "Standard Version\u00ae), \u00a9 2001 by Crossway, a publishing ministry of "
    "Good News Publishers. Used by permission. All rights reserved."
)
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)
GROUP_COLOR = "#5825f5"
SHOW_CATEGORY = "Scripture"

# Visible FreeShow main text box geometry (px, on FreeShow's 1920x1080 canvas)
TEXT_BOX_TOP = 50
TEXT_BOX_LEFT = 100
TEXT_BOX_WIDTH = 1720
TEXT_BOX_HEIGHT = 820
# Typical proportional sans-serif text: ~0.44-0.50 em per character on average
# (Arial/Liberation Sans 0.44, DejaVu Sans 0.50) and ~1.2 em line height.
AVG_CHAR_WIDTH_EM = 0.48
LINE_HEIGHT_EM = 1.2
SLIDE_PENALTY = 1.0  # packing cost per extra slide (prefers fewer, evenly filled slides)

# Recognised TSV reading columns (lower-case header -> service slot)
READING_COLUMNS = {
    "psalm": "psalm",
    "old testament reading": "ot",
    "old testament": "ot",
    "new testament reading": "epistle",
    "new testament": "epistle",
    "epistle": "epistle",
    "gospel": "gospel",
    "gospel reading": "gospel",
}

OUTPUT_FORMATS = ("slides", "typst", "both")

STRIP_SELECTORS = (
    "div.footnotes, div.crossrefs, sup.footnote, sup.crossreference, "
    "sup.versenum, span.chapternum, h1, h2, h3, h4, a.full-chap-link, "
    ".passage-other-trans"
)

SUPERSCRIPT = str.maketrans(
    "0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"
)

# --------------------------------------------------------------------------- #
# Typst & Responsive constants
# --------------------------------------------------------------------------- #
LIB_NAMES = ("worshipPlanning_v2.typ", "worshipPlanning.typ")

# fn:      library function used for a standard reading
# label:   printed reading type
# leader/people: PnC speaker codes
# closing: print the closing "This is the Word of the Lord" / "Thanks be to God"
#          (the library's `resp:` flag). NOT the same thing as a responsive reading.
KINDS = {
    "ot": dict(fn="reading", label="Old Testament", leader="r", people="pe", closing=True),
    "epistle": dict(fn="reading", label="Epistle", leader="r", people="pe", closing=True),
    "gospel": dict(fn="gospel", label="Holy Gospel", leader="pa", people="pe", closing=True),
    "psalm": dict(fn="reading", label="Psalm", leader="r", people="pe", closing=False),
}
PROMPT_READING_TYPES = ("epistle", "gospel", "ot", "psalm", "responsive")

RESPONSIVE_LEADER_CODE = "pa"
RESPONSIVE_PEOPLE_CODE = "pe"
RESPONSIVE_SHOW_PREFIXES = {
    RESPONSIVE_LEADER_CODE: "\u2119:",
    RESPONSIVE_PEOPLE_CODE: "\u03a1eople:",
}
RESPONSIVE_TEXT_PREFIXES = {
    RESPONSIVE_LEADER_CODE: "Pastor:",
    RESPONSIVE_PEOPLE_CODE: "People:",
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
EPISTLE_BOOKS = {
    "acts", "romans", "1 corinthians", "2 corinthians", "galatians", "ephesians",
    "philippians", "colossians", "1 thessalonians", "2 thessalonians", "1 timothy",
    "2 timothy", "titus", "philemon", "hebrews", "james", "1 peter", "2 peter",
    "1 john", "2 john", "3 john", "jude", "revelation",
}

VERSIONS = {"ESV": "English Standard Version"}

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
#set text(font: ("Linux Libertine", "Libertinus Serif"), lang: "en", size: 19pt)
'''

# Header for responsive readings that are not Psalms (the library's own callResp
# header always reads "Responsive Psalm"). Matches the library's header styling, but
# lets a long label wrap instead of the reference.
RESP_HEADER_DEF = r'''#let respHeader(label, title) = grid(
  columns: (1fr, auto), column-gutter: 0.5em, align: (left, right),
  text(size: 1.1em, style: "normal", weight: "bold")[#upper[#label Reading]],
  text(size: 1em, style: "italic", weight: "regular")[#title],
)
'''

HEADER_RE = re.compile(
    r"^(?:(?P<date>\d{4}-\d{2}-\d{2})\s+)?(?P<ref>.*?)(?:\s*\((?P<ver>[^)]+)\))?\s*$"
)
FILENAME_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<seq>\d+)_")
COPYRIGHT_RE = re.compile(r"^\s*Scripture quotations", re.IGNORECASE)
SPEAKER_PREFIX_RE = re.compile(r"^(?:Pastor|People):\s*")
GUIDE_RE = re.compile(r"(?ms)^// >>> USER GUIDE BEGIN.*?^// <<< USER GUIDE END[^\n]*\n?")
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
LINE_COMMENT_RE = re.compile(r"(?m)^[ \t]*//[^\n]*\n?")
_SPECIAL = re.compile(r"([\\#$*_`@<>\[\]~])")


# --------------------------------------------------------------------------- #
# Data model
# --------------------------------------------------------------------------- #
@dataclass
class Piece:
    """A run of verse text plus where it sits in the printed passage."""
    ch: int
    v: int
    text: str
    block: int      # paragraph / stanza number
    line: int       # source line number (meaningful for poetry)
    poetry: bool


@dataclass
class Seg:
    """A slide fragment: a whole verse, or one piece of a long verse."""
    ch: int
    v: int
    num: str | None
    text: str
    speaker: str | None = None   # responsive reading speaker code, else None


@dataclass
class Passage:
    path: Path
    date: str
    seq: int
    ref: str
    version: str
    paragraphs: list[str] = field(default_factory=list)  # lines inside one are separated by "\n"
    responsive: bool = False
    kind: str | None = None

    @property
    def book(self) -> str:
        return book_name(self.ref)


@dataclass
class RefItem:
    date: str | None
    ref: str
    reading_type: str | None = None   # explicit choice: ot/epistle/gospel/psalm/responsive
    slot: str | None = None           # service slot taken from a TSV column
    output_format: str = DEFAULTS["output_format"]


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


# --------------------------------------------------------------------------- #
# Reference helpers
# --------------------------------------------------------------------------- #
def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def book_name(reference: str) -> str:
    m = re.match(r"^((?:[123]\s)?[A-Za-z][A-Za-z\s.]*?)\s+\d", reference.strip())
    return m.group(1).strip() if m else reference.strip()


def display_ref(ref: str) -> str:
    """Typographic form used everywhere a reference is shown: 61:1-4 -> 61:1\u20134."""
    return re.sub(r"(?<=\d)\s*-\s*(?=\d)", "\u2013", clean(ref))


def format_reference(book: str, verse_keys) -> str:
    by_chapter: dict[int, list[int]] = {}
    for ch, v in sorted(set(verse_keys)):
        by_chapter.setdefault(ch, []).append(v)
    parts = []
    for ch, vs in by_chapter.items():
        runs, start, prev = [], vs[0], vs[0]
        for v in vs[1:] + [None]:
            if v is not None and v == prev + 1:
                prev = v
                continue
            runs.append(str(start) if start == prev else f"{start}\u2013{prev}")
            start = prev = v
        parts.append(f"{ch}:{', '.join(runs)}")
    return f"{book} " + "; ".join(parts)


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


def resolve_reading_type(raw_type: str | None) -> tuple[str | None, bool | None]:
    """
    Convert a reading type string ('epistle', 'gospel', 'ot', 'psalm', 'responsive',
    or None) into `(kind_override, responsive_override)`.
    """
    if not raw_type or raw_type == "auto":
        return None, None
    val = raw_type.strip().lower()
    if val in ("responsive", "resp", "r"):
        return None, True
    if val in KINDS:
        return val, None
    return None, None


# --------------------------------------------------------------------------- #
# Fetching / parsing
# --------------------------------------------------------------------------- #
def verse_key(span) -> tuple[int, int] | None:
    for cls in span.get("class", []):
        m = re.match(r"^[\w-]+?-(\d+)-(\d+)$", cls)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def _nearest_poetry_div(span, container):
    for parent in span.parents:
        if parent is container:
            return None
        if parent.name == "div" and "poetry" in (parent.get("class") or []):
            return parent
    return None


def fetch_passage(session: requests.Session, reference: str):
    """
    Returns `(canonical_reference, pieces)`. `pieces` are the verse-text runs in
    reading order, each tagged with the paragraph/stanza and poetry line it came
    from, so the printed layout can follow the Bible text rather than the slides.
    """
    resp = session.get(
        BASE_URL, params={"search": reference, "version": VERSION}, timeout=30
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    containers = soup.select("div.passage-text")
    if not containers:
        raise ValueError("no passage found (check the spelling of the reference)")

    canonical = reference
    for sel in (".passage-display-bcv", ".dropdown-display-text"):
        el = soup.select_one(sel)
        if el and clean(el.get_text()):
            canonical = clean(el.get_text())
            break

    pieces: list[Piece] = []
    seen_keys: set[tuple[int, int]] = set()
    block_no = line_no = -1
    last_block_key = last_para = None

    for container in containers:
        for el in container.select(STRIP_SELECTORS):
            el.extract()
        for br in container.find_all("br"):
            br.replace_with(" ")
        for el in container.select(".small-caps"):
            el.replace_with(el.get_text().upper())

        keys_this_container: set[tuple[int, int]] = set()
        for span in container.select("span.text"):
            key = verse_key(span)
            if key is None or key in seen_keys:
                continue
            # a verse span nested inside another verse span would be counted twice
            if any(
                p.name == "span" and "text" in (p.get("class") or []) and verse_key(p)
                for p in span.parents
            ):
                continue
            text = clean(span.get_text())
            if not text:
                continue
            keys_this_container.add(key)

            poetry_div = _nearest_poetry_div(span, container)
            para = span.find_parent("p")
            classes = (para.get("class") or []) if para is not None else []
            is_line = poetry_div is not None or "line" in classes
            if poetry_div is not None:
                block_key = ("div", id(poetry_div))
            elif is_line:
                block_key = ("lines", id(container))
            elif para is not None:
                block_key = ("p", id(para))
            else:
                block_key = ("c", id(container))
            stanza_start = (
                is_line and para is not last_para and any(c.startswith("top-") for c in classes)
            )
            if block_key != last_block_key or stanza_start:
                block_no += 1
            if para is None or para is not last_para:
                line_no += 1
            last_block_key, last_para = block_key, para

            pieces.append(Piece(key[0], key[1], text, block_no, line_no, is_line))
        seen_keys |= keys_this_container

    if not pieces:
        raise ValueError("passage page contained no verses")
    return canonical, pieces


def verses_from_pieces(pieces: list[Piece]) -> list[tuple[int, int, str]]:
    """Pieces -> [(chapter, verse, text)] in reading order (for slides)."""
    verses: dict[tuple[int, int], list[str]] = {}
    for p in pieces:
        verses.setdefault((p.ch, p.v), []).append(p.text)
    return [(ch, v, " ".join(parts)) for (ch, v), parts in verses.items()]


# --------------------------------------------------------------------------- #
# Printed / plain-text layout (independent of slide breaks)
# --------------------------------------------------------------------------- #
def sup(n) -> str:
    return str(n).translate(SUPERSCRIPT)


def passage_paragraphs(pieces: list[Piece], show_numbers: bool, verse_per_line: bool) -> list[str]:
    """
    Natural layout of a standard reading: one paragraph per Bible-text paragraph
    or stanza. Inside a paragraph, "\\n" is a hard line break - used for poetry
    lines, and for each verse when `verse_per_line` is on.
    """
    paragraphs: list[str] = []
    seen: set[tuple[int, int]] = set()
    for _, group in groupby(pieces, key=lambda p: p.block):
        lines: list[str] = []
        cur, cur_line = "", None
        for p in group:
            first = (p.ch, p.v) not in seen
            seen.add((p.ch, p.v))
            token = (sup(p.v) + " " if show_numbers and first else "") + p.text
            starts_line = bool(cur) and (
                (p.poetry and p.line != cur_line) or (verse_per_line and first)
            )
            if starts_line:
                lines.append(cur)
                cur = ""
            cur = f"{cur} {token}" if cur else token
            cur_line = p.line
        if cur:
            lines.append(cur)
        if lines:
            paragraphs.append("\n".join(lines))
    return paragraphs


def responsive_paragraphs(pieces: list[Piece], show_numbers: bool) -> list[str]:
    """One line per verse (the speaker alternates per verse); a blank line wherever
    the Bible text starts a new paragraph/stanza."""
    order: list[tuple[int, int]] = []
    text_of: dict[tuple[int, int], list[str]] = {}
    block_of: dict[tuple[int, int], int] = {}
    for p in pieces:
        k = (p.ch, p.v)
        if k not in text_of:
            order.append(k)
            text_of[k] = []
            block_of[k] = p.block
        text_of[k].append(p.text)
    paragraphs: list[str] = []
    for _, group in groupby(order, key=lambda k: block_of[k]):
        lines = [
            (sup(v) + " " if show_numbers else "") + " ".join(text_of[(ch, v)])
            for ch, v in group
        ]
        paragraphs.append("\n".join(lines))
    return paragraphs


def build_paragraphs(pieces: list[Piece], show_numbers: bool, verse_per_line: bool,
                     responsive: bool) -> list[str]:
    if responsive:
        return responsive_paragraphs(pieces, show_numbers)
    return passage_paragraphs(pieces, show_numbers, verse_per_line)


# --------------------------------------------------------------------------- #
# Slide building & visible-box overflow fitting
# --------------------------------------------------------------------------- #
def slide_capacity(font_size: int, max_chars: int | None) -> tuple[int, int, int]:
    """
    Estimate what fits in the visible box (TEXT_BOX_WIDTH x TEXT_BOX_HEIGHT) at
    `font_size` px. Returns `(max_lines, chars_per_line, max_slide_chars)`.
    """
    font = max(font_size, 12)
    max_lines = max(1, int(TEXT_BOX_HEIGHT // (font * LINE_HEIGHT_EM)))
    chars_per_line = max(8, int(TEXT_BOX_WIDTH // (font * AVG_CHAR_WIDTH_EM)))
    box_budget = max_lines * chars_per_line
    limit = min(max_chars, box_budget) if max_chars and max_chars > 0 else box_budget
    return max_lines, chars_per_line, limit


def wrap_line_count(text: str, width: int) -> int:
    """How many lines `text` takes with greedy word wrapping at `width` chars."""
    words = text.split()
    if not words:
        return 0
    lines, cur = 1, 0
    for word in words:
        n = len(word)
        if cur == 0:
            cur = n
        elif cur + 1 + n <= width:
            cur += 1 + n
        else:
            lines += 1
            cur = n
        while cur > width:  # a single over-long word is broken by the renderer
            lines += 1
            cur -= width
    return lines


def seg_display(seg: Seg) -> str:
    parts = []
    if seg.speaker:
        parts.append(RESPONSIVE_SHOW_PREFIXES[seg.speaker])
    if seg.num:
        parts.append(seg.num)
    parts.append(seg.text)
    return " ".join(parts)


class Fitter:
    """Decides whether a group of segments fits inside the visible text box."""

    def __init__(self, font_size: int, max_chars: int | None, per_line: bool):
        self.max_lines, self.cpl, self.char_cap = slide_capacity(font_size, max_chars)
        self.per_line = per_line  # every segment starts a new line

    def lines(self, segs: list[Seg]) -> int:
        if not segs:
            return 0
        if self.per_line:
            return sum(wrap_line_count(seg_display(s), self.cpl) for s in segs)
        return wrap_line_count(" ".join(seg_display(s) for s in segs), self.cpl)

    def chars(self, segs: list[Seg]) -> int:
        return sum(len(seg_display(s)) for s in segs) + max(0, len(segs) - 1)

    def fits(self, segs: list[Seg]) -> bool:
        return self.lines(segs) <= self.max_lines and self.chars(segs) <= self.char_cap

    def cost(self, segs: list[Seg]) -> float:
        slack = self.max_lines - self.lines(segs)
        fill = 1.0 - min(1.0, self.chars(segs) / max(self.char_cap, 1))
        return SLIDE_PENALTY + slack * slack + 0.01 * fill


def bisect_text(text: str) -> tuple[str, str] | None:
    """Split `text` in two at the most natural break nearest the middle."""
    length = len(text)
    best = None
    for m in re.finditer(r"\s+", text):
        pos, end = m.start(), m.end()
        if pos < 1 or end >= length:
            continue
        prev, prev2 = text[pos - 1], text[pos - 2] if pos >= 2 else ""
        if prev in ".!?" or (prev in "\u201d\u2019\"'" and prev2 in ".!?"):
            penalty = 0.0   # sentence end
        elif prev in ";:":
            penalty = 0.05
        elif prev == ",":
            penalty = 0.12
        else:
            penalty = 0.30  # plain word boundary
        cost = abs(pos / length - 0.5) + penalty
        if best is None or cost < best[0]:
            best = (cost, pos, end)
    if best is None:
        return None
    _, pos, end = best
    return text[:pos], text[end:]


def split_to_fit(seg: Seg, fitter: Fitter) -> list[Seg]:
    """Cut a verse that is too big for one slide into balanced pieces that each fit."""
    if fitter.fits([seg]):
        return [seg]
    halves = bisect_text(seg.text)
    if halves is None:
        return [seg]  # a single unbreakable word; nothing more can be done
    left, right = halves
    return split_to_fit(Seg(seg.ch, seg.v, seg.num, left, seg.speaker), fitter) + split_to_fit(
        Seg(seg.ch, seg.v, None, right, seg.speaker), fitter
    )


def pack_slides(atoms: list[Seg], fitter: Fitter, per_verse: bool) -> list[list[Seg]]:
    """
    Distribute segments over slides in order, minimising how empty the slides
    are (squared unused lines) so text is spread evenly rather than leaving a
    stub on the last slide. Slides never exceed the box unless one unbreakable
    segment is bigger than the box on its own.
    """
    n = len(atoms)
    inf = float("inf")
    best = [inf] * (n + 1)
    prev = [0] * (n + 1)
    best[0] = 0.0
    for end in range(1, n + 1):
        for start in range(end - 1, -1, -1):
            group = atoms[start:end]
            if per_verse and (group[0].ch, group[0].v) != (group[-1].ch, group[-1].v):
                break
            if start < end - 1 and not fitter.fits(group):
                break
            cand = best[start] + fitter.cost(group)
            if cand < best[end]:
                best[end], prev[end] = cand, start
    slides, end = [], n
    while end > 0:
        start = prev[end]
        slides.append(atoms[start:end])
        end = start
    return slides[::-1]


def _rejoin_same_verse_fragments(segs: list[Seg]) -> list[Seg]:
    """Re-merge neighbouring pieces of one verse that ended up on the same slide."""
    merged: list[Seg] = []
    for s in segs:
        if merged and (merged[-1].ch, merged[-1].v) == (s.ch, s.v) and s.num is None \
                and merged[-1].speaker == s.speaker:
            last = merged[-1]
            merged[-1] = Seg(last.ch, last.v, last.num, f"{last.text} {s.text}".strip(), last.speaker)
        else:
            merged.append(s)
    return merged


def responsive_speaker_for_index(idx: int) -> str:
    """Alternating speaker code ('p' then 'pe') for the idx-th verse of a responsive reading."""
    return RESPONSIVE_LEADER_CODE if idx % 2 == 0 else RESPONSIVE_PEOPLE_CODE


def build_slides(
    book: str,
    verses,
    show_numbers: bool,
    font_size: int = DEFAULTS["font_size"],
    max_chars: int | None = DEFAULTS["max_chars"],
    per_verse: bool = DEFAULTS["per_verse"],
    verse_per_line: bool = DEFAULTS["verse_per_line"],
    responsive: bool = False,
) -> list[dict]:
    """
    Build slides that stay inside the visible FreeShow text box. A verse that is
    too big for one slide is cut into balanced pieces at natural breaks. In a
    responsive reading each verse is its own line, spoken alternately by the
    pastor and the people, and the speaker label is repeated on every slide.
    Returns `[{"label": str, "segs": [Seg, ...]}, ...]`.
    """
    fitter = Fitter(font_size, max_chars, per_line=verse_per_line or responsive)
    atoms: list[Seg] = []
    for idx, (ch, v, text) in enumerate(verses):
        seg = Seg(
            ch,
            v,
            str(v) if show_numbers else None,
            text,
            responsive_speaker_for_index(idx) if responsive else None,
        )
        atoms.extend(split_to_fit(seg, fitter))

    slides = []
    for group in pack_slides(atoms, fitter, per_verse):
        segs = _rejoin_same_verse_fragments(group)
        slides.append(
            {"label": format_reference(book, [(s.ch, s.v) for s in segs]), "segs": segs}
        )
    return slides


# --------------------------------------------------------------------------- #
# FreeShow & plain text output
# --------------------------------------------------------------------------- #
def new_id() -> str:
    return uuid.uuid4().hex[:11]


def make_lines(segs: list[Seg], font_size: int, verse_per_line: bool, responsive: bool):
    """FreeShow text lines for one slide."""
    num_style = f"font-size:{round(font_size * 0.55)}px;vertical-align:super;"
    txt_style = f"font-size:{font_size}px;"
    bold_style = txt_style + "font-weight:bold;"

    if responsive:
        lines = []
        for s in segs:
            people = s.speaker == RESPONSIVE_PEOPLE_CODE
            style = bold_style if people else txt_style  # people's lines are bold, as in print
            runs = [{"value": RESPONSIVE_SHOW_PREFIXES[s.speaker] + " ", "style": style}]
            if s.num:
                runs.append({"value": s.num + " ", "style": num_style})
            runs.append({"value": s.text, "style": style})
            lines.append({"align": "text-align:left;", "text": runs})
        return lines

    groups = [[s] for s in segs] if verse_per_line else [segs]
    lines = []
    for group in groups:
        runs = []
        for i, s in enumerate(group):
            if s.num:
                runs.append({"value": s.num + " ", "style": num_style})
            tail = " " if i < len(group) - 1 else ""
            runs.append({"value": s.text + tail, "style": txt_style})
        lines.append({"align": "text-align:center;", "text": runs})
    return lines


def build_show(name: str, slides, args, responsive: bool = False):
    now = int(time.time() * 1000)
    slide_defs, layout_slides = {}, []
    ref_font_size = min(round(args.font_size * 0.6), 80)  # the label box is 120 px high
    main_box_style = (
        f"top:{TEXT_BOX_TOP}px;left:{TEXT_BOX_LEFT}px;"
        f"height:{TEXT_BOX_HEIGHT}px;width:{TEXT_BOX_WIDTH}px;"
    )

    for s in slides:
        items = [
            {
                "type": "text",
                "lines": make_lines(s["segs"], args.font_size, args.verse_per_line, responsive),
                "style": main_box_style,
                "align": "align-items:center;",
            }
        ]
        if not args.no_ref_line:
            items.append(
                {
                    "type": "text",
                    "lines": [
                        {
                            "align": "text-align:right;",
                            "text": [
                                {
                                    "value": f"{s['label']} ({VERSION})",
                                    "style": f"font-size:{ref_font_size}px;",
                                }
                            ],
                        }
                    ],
                    "style": "top:900px;left:100px;height:120px;width:1720px;",
                    "align": "align-items:center;",
                }
            )
        sid = new_id()
        slide_defs[sid] = {
            "group": s["label"],
            "color": GROUP_COLOR,
            "settings": {},
            "notes": "",
            "items": items,
        }
        layout_slides.append({"id": sid})

    layout_id = new_id()
    return {
        "name": name,
        "category": SHOW_CATEGORY,
        "settings": {"activeLayout": layout_id, "template": None},
        "timestamps": {"created": now, "modified": now, "used": None},
        "meta": {"title": name, "copyright": ESV_COPYRIGHT},
        "slides": slide_defs,
        "layouts": {
            layout_id: {"name": "Default", "notes": "", "slides": layout_slides}
        },
        "media": {},
    }


def build_text(name: str, paragraphs: list[str], responsive: bool = False) -> str:
    """
    The plain-text file. Besides being a deliverable it is what a later run
    reads back to rebuild the Typst document, so it round-trips through
    `parse_passage_file`.
    """
    blocks = []
    verse_idx = 0
    for para in paragraphs:
        if responsive:
            lines = []
            for line in para.split("\n"):
                prefix = RESPONSIVE_TEXT_PREFIXES[responsive_speaker_for_index(verse_idx)]
                lines.append(f"{prefix} {line}")
                verse_idx += 1
            blocks.append("\n".join(lines))
        else:
            blocks.append(para)
    body = "\n\n".join(blocks)
    return f"{name} ({VERSION})\n\n{body}\n\n{ESV_COPYRIGHT}\n"


# --------------------------------------------------------------------------- #
# Typst parsing, pruning & generation
# --------------------------------------------------------------------------- #
def parse_passage_file(path: Path) -> Passage:
    """Read back a .txt written by `build_text`."""
    raw = path.read_text(encoding="utf-8-sig")
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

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

    body = "\n".join(lines[idx + 1 :])
    paragraphs: list[str] = []
    responsive = False
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        if COPYRIGHT_RE.match(block):
            break
        cleaned_lines = []
        for l in block.split("\n"):
            s = l.strip()
            if not s:
                continue
            stripped = SPEAKER_PREFIX_RE.sub("", s)
            if stripped != s:
                responsive = True
            cleaned_lines.append(stripped)
        if cleaned_lines:
            paragraphs.append("\n".join(cleaned_lines))
    if not paragraphs:
        raise ValueError("no scripture text found after the first line")

    return Passage(
        path=path, date=date, seq=seq, ref=m.group("ref").strip(), version=version,
        paragraphs=paragraphs, responsive=responsive,
    )


def resolve_kind(explicit: str | None, forced: str | None, slot: str | None, *refs: str) -> str:
    """
    Which reading type a passage is printed as. Precedence: a per-reading choice,
    then --type, then the service slot (TSV column), then the book of the Bible.
    """
    kind = explicit or forced or slot
    for ref in refs:
        if kind:
            break
        kind = classify(book_name(ref))
    if kind is None:
        warn(f"unrecognised book in {refs[-1] if refs else '?'!r}; using Old Testament (override with --type)")
        kind = "ot"
    return kind


def esc(line: str) -> str:
    line = _SPECIAL.sub(r"\\\1", line)
    line = line.replace("//", "/\\/")
    line = re.sub(r"^(\s*)([=+\-/])", r"\1\\\2", line)
    line = re.sub(r"^(\d+)\.", r"\1\\.", line)
    return line


def ref_markup(ref: str) -> str:
    m = re.match(r"^(?P<bc>.+?\s\d+)(?P<rest>.*)$", ref)
    if not m:
        return esc(ref) + "#h(0pt)#h(0pt)"
    bc, rest = esc(m.group("bc")), m.group("rest").strip()
    if not rest:
        return f"{bc}#h(0pt)#h(0pt)"
    if rest.startswith(":"):
        return f"{bc}:#[{esc(rest[1:].strip())}]"
    return f"{bc}#[{esc(rest)}]#h(0pt)"


def bool_(b: bool) -> str:
    return "true" if b else "false"


def typ_str(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _raw_safe(text: str) -> str:
    return text.replace("```", "`\u200b``")


def _render_responsive_typst_block(p: Passage, last: bool) -> str:
    k = KINDS[p.kind]
    body_lines: list[str] = []
    for idx, para in enumerate(p.paragraphs):
        for line in para.split("\n"):
            if line.strip():
                body_lines.append(_raw_safe(line.strip()))
        if idx < len(p.paragraphs) - 1:
            body_lines.append("")

    if p.kind == "psalm":
        # the library's own header ("Responsive Psalm") reads the reference from the block
        pre = ""
        form = "Responsive Psalm"
        raw_lines = [p.ref, "", VERSIONS["ESV"]] + body_lines
    else:
        pre = f'#respHeader({typ_str("Responsive " + k["label"])}, {typ_str(p.ref)})\n'
        form = "Responsive Reading"
        raw_lines = body_lines

    call = (
        f'{pre}#callResp(form: "{form}", leader: "{RESPONSIVE_LEADER_CODE}", '
        f'people: "{RESPONSIVE_PEOPLE_CODE}", space: {bool_(not last)}, ```\n'
        + "\n".join(raw_lines)
        + "\n```)"
    )
    tail = "\n#pagebreak(weak: true)\n" if not last else "\n"
    return f"{call}{tail}"


def render_block(p: Passage, last: bool) -> str:
    if p.responsive:
        return _render_responsive_typst_block(p, last)

    k = KINDS[p.kind]
    page_bk = bool_(not last)
    closing = bool_(k["closing"])

    if k["fn"] == "gospel":
        call = (
            f'#gospel(type:"{k["label"]}", intro:true, leader:"{k["leader"]}", '
            f'people:"{k["people"]}", resp:{closing}, pageBk: {page_bk})['
        )
    else:
        call = (
            f'#reading(type: "{k["label"]}", intro: true, resp: {closing}, '
            f'leader:"{k["leader"]}", people:"{k["people"]}", pageBk:{page_bk})['
        )

    # a "\n" inside a paragraph is a hard line break (poetry / verse-per-line);
    # a bare newline would just be a space in Typst
    body = "\n\n".join(
        " \\\n".join(esc(l) for l in para.split("\n")) for para in p.paragraphs
    )
    return f"{call}\n{ref_markup(p.ref)}\n \n{VERSIONS['ESV']}\n{body}\n]\n"


# ---- library pruning -------------------------------------------------------- #
def strip_extra_comments(src: str) -> str:
    """Remove the user guide, whole-line comments and block comments."""
    cleaned = GUIDE_RE.sub("", src)
    cleaned = LINE_COMMENT_RE.sub("", cleaned)
    cleaned = BLOCK_COMMENT_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_let_blocks(src: str) -> list[tuple[str | None, str]]:
    """
    Split `src` into ordered chunks `(defined_name_or_None, chunk_text)`.
    Top-level `#let <name>` definitions run until the next top-level `#let`
    or top-level `#set` / `#show` / `#import` / `#include` directive.
    """
    chunks: list[tuple[str | None, str]] = []
    cur_name: str | None = None
    cur_lines: list[str] = []

    def flush() -> None:
        if cur_lines:
            chunks.append((cur_name, "".join(cur_lines)))

    for line in src.splitlines(keepends=True):
        is_top_directive = (
            not line.startswith((" ", "\t"))
            and re.match(r"^#(?:let|set|show|import|include)\b", line) is not None
        )
        if is_top_directive:
            flush()
            cur_lines = [line]
            m = re.match(r"^#let\s+([A-Za-z_][A-Za-z0-9_-]*)\b", line)
            cur_name = m.group(1) if m else None
        else:
            cur_lines.append(line)
    flush()
    return chunks


_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")


def referenced_names(src: str, markup: bool = False) -> set[str]:
    """
    Identifiers that `src` actually *uses* as Typst code. Ignores string
    literals, math, raw text, plain words in markup (so the word "reading" in
    an announcement is not a call to reading()), named-argument keys and
    field access. `markup=True` if `src` starts in markup mode (a document body)
    rather than in code (a `#let` definition).
    """
    found: set[str] = set()
    stack: list[tuple[str, str | None]] = [("markup" if markup else "code", None)]
    i, n = 0, len(src)

    def skip_raw(i: int) -> int:
        run = len(src[i:]) - len(src[i:].lstrip("`"))
        j = src.find("`" * run, i + run)
        return n if j == -1 else j + run

    while i < n:
        c = src[i]
        mode, closer = stack[-1]
        if c == "`":
            i = skip_raw(i)
            continue
        if c == "$":
            j = src.find("$", i + 1)
            i = n if j == -1 else j + 1
            continue
        if mode == "markup":
            if c == "\\":
                i += 2
            elif c == "#":
                m = _IDENT.match(src, i + 1)
                if m:
                    found.add(m.group())
                    i = m.end()
                    if i < n and src[i] == "(":
                        stack.append(("code", ")"))
                        i += 1
                else:
                    i += 1
            elif c == "[":
                stack.append(("markup", "]"))
                i += 1
            elif c == "]" and closer == "]":
                stack.pop()
                i += 1
            else:
                i += 1
            continue
        # code mode
        if c == '"':
            i += 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == "\\" else 1
            i += 1
        elif c in "({":
            stack.append(("code", ")" if c == "(" else "}"))
            i += 1
        elif c == "[":
            stack.append(("markup", "]"))
            i += 1
        elif closer is not None and c == closer:
            stack.pop()
            i += 1
        elif c.isalpha() or c == "_":
            m = _IDENT.match(src, i)
            name, end = m.group(), m.end()
            prev = src[i - 1] if i else " "
            nxt = src[end:].lstrip(" \t")[:1]
            if prev not in "0123456789." and nxt != ":":
                found.add(name)
            i = end
        else:
            i += 1
    return found


def prune_typst_library(lib_text: str, seed_body: str) -> str:
    """
    Strip comments/docs from `lib_text` and keep only the `#let` definitions that
    `seed_body` uses, directly or through other kept definitions.
    """
    cleaned_lib = strip_extra_comments(lib_text)
    chunks = _extract_let_blocks(cleaned_lib)
    defs = {name: block for name, block in chunks if name is not None}
    if not defs:
        return cleaned_lib

    used: set[str] = set()
    queue: list[str] = []
    for name in referenced_names(seed_body, markup=True) & defs.keys():
        used.add(name)
        queue.append(defs[name])
    while queue:
        for name in referenced_names(queue.pop()) & defs.keys():
            if name not in used:
                used.add(name)
                queue.append(defs[name])

    kept = [
        block.strip("\n")
        for name, block in chunks
        if (name is None or name in used) and block.strip()
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(kept)).strip()


def build_document(passages: list[Passage], lib_name: str, lib_text: str) -> str:
    rendered_blocks: list[str] = []
    needs_resp_header = False
    for i, p in enumerate(passages):
        if p.version != "ESV":
            warn(
                f"{p.path.name}: version {p.version} - the library only recognises "
                "'English Standard Version', so the title line may render oddly"
            )
        if p.responsive and p.kind != "psalm":
            needs_resp_header = True
        tag = "Responsive " + KINDS[p.kind]["label"] if p.responsive else KINDS[p.kind]["label"]
        rendered_blocks.append(
            f"// {p.ref}  [{tag}]\n" + render_block(p, last=(i == len(passages) - 1))
        )

    seed_body = (
        PAGE_SETUP
        + (RESP_HEADER_DEF if needs_resp_header else "")
        + "\n"
        + "\n".join(rendered_blocks)
    )
    pruned_lib = prune_typst_library(lib_text, seed_body)

    out = [
        f"// Generated by bible_to_worship.py - service date {passages[0].date}",
        "// Readings: " + "; ".join(p.ref for p in passages),
        "",
        f"// ===== {lib_name} (pruned & inlined) =====",
        pruned_lib,
        f"// ===== end {lib_name} =====",
        "",
        seed_body.rstrip("\n"),
    ]
    return "\n".join(out) + "\n"


def find_lib(arg: str | None) -> Path:
    here = Path(__file__).resolve().parent
    candidates = (
        [Path(arg).expanduser()]
        if arg
        else [d / n for n in LIB_NAMES for d in (here, Path.cwd())]
    )
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError(
        f"can't find {' or '.join(LIB_NAMES)} (looked next to the script and in "
        "the current folder); pass --lib PATH"
    )


def compile_typst(typ: Path) -> None:
    exe = shutil.which("typst")
    if exe:
        subprocess.run([exe, "compile", str(typ)], check=True)
        return
    try:
        import typst  # type: ignore
    except ImportError:
        raise RuntimeError(
            "--compile needs the typst CLI or `pip install typst`"
        ) from None
    typst.compile(str(typ), output=str(typ.with_suffix(".pdf")))


# --------------------------------------------------------------------------- #
# Date, TSV, text & lectionary cleanup
# --------------------------------------------------------------------------- #
def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]+", "_", text).strip("_-") or "passage"


MONTHS: dict[str, int] = {}
for _i, _name in enumerate(
    (
        "january", "february", "march", "april", "may", "june", "july",
        "august", "september", "october", "november", "december",
    ),
    1,
):
    MONTHS[_name] = MONTHS[_name[:3]] = _i
MONTHS["sept"] = 9

DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m-%d-%Y", "%m/%d/%y",
    "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y",
    "%d %B %Y", "%d %b %Y", "%b. %d, %Y",
)
DAY_FIRST = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?[-/\s]+([A-Za-z]+)\.?$")
MONTH_FIRST = re.compile(r"^([A-Za-z]+)\.?[-/\s]+(\d{1,2})(?:st|nd|rd|th)?$")
LOOKS_NUMERIC_DATE = re.compile(r"^\d{1,4}[/.-]\d{1,2}([/.-]\d{1,4})?$")


def parse_date(line: str):
    text = re.sub(r"\s+", " ", line.strip().rstrip(","))
    for fmt in DATE_FORMATS:
        try:
            return ("full", datetime.strptime(text, fmt).strftime("%Y-%m-%d"))
        except ValueError:
            continue
    m = DAY_FIRST.match(text)
    if m:
        day, word = int(m.group(1)), m.group(2)
    else:
        m = MONTH_FIRST.match(text)
        word, day = (m.group(1), int(m.group(2))) if m else (None, None)
    if word and word.lower() in MONTHS:
        return ("partial", MONTHS[word.lower()], day)
    if LOOKS_NUMERIC_DATE.match(text):
        raise ValueError(f"unrecognized date: {line.strip()!r} (try YYYY-MM-DD)")
    return None


def prompt_start_year(context_label: str) -> int:
    while True:
        raw = input(
            f"No year found for {context_label}. Enter the starting year (e.g. {datetime.now().year}): "
        ).strip()
        if re.fullmatch(r"(?:19|20)\d{2}", raw):
            return int(raw)
        print("Please enter a valid 4-digit year (e.g. 2026).")


class DateTracker:
    """Turns yearless dates (28-Nov) into full dates, rolling the year over in January."""

    def __init__(self, start_year: int | None, source: str, interactive: bool):
        self.year, self.prev = start_year, None
        self.source, self.interactive = source, interactive

    def resolve(self, parsed, raw: str) -> str:
        if parsed[0] == "full":
            date = parsed[1]
            y, m, d = map(int, date.split("-"))
            self.year, self.prev = y, (m, d)
            return date
        _, month, day = parsed
        if self.year is None:
            if self.interactive and sys.stdin.isatty():
                self.year = prompt_start_year(f"{self.source} (date {raw!r})")
            else:
                raise ValueError(
                    f"date {raw!r} has no year (use --year, or put the year in the file name)"
                )
        if self.prev is not None and (month, day) < self.prev:
            self.year += 1
        self.prev = (month, day)
        return datetime(self.year, month, day).strftime("%Y-%m-%d")


def parse_reference_lines(
    lines,
    source: str = "input",
    start_year: int | None = None,
    interactive_year: bool = False,
    output_format: str = DEFAULTS["output_format"],
) -> list[RefItem]:
    items: list[RefItem] = []
    current_date = None
    dates = DateTracker(start_year, source, interactive_year)
    for n, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            parsed = parse_date(line)
            if parsed:
                current_date = dates.resolve(parsed, line)
        except ValueError as exc:
            raise ValueError(f"{source}, line {n}: {exc}") from None
        if not parsed:
            items.append(RefItem(current_date, line, output_format=output_format))
    return items


def is_tsv_content(path: str, text: str) -> bool:
    if Path(path).suffix.lower() == ".tsv":
        return True
    first_line = next(
        (ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")), ""
    )
    if "\t" not in first_line:
        return False
    headers = {h.strip().lower() for h in first_line.split("\t")}
    return "date" in headers and any(col in headers for col in READING_COLUMNS)


def parse_reference_tsv(
    text: str,
    source: str = "input",
    start_year: int | None = None,
    interactive_year: bool = False,
    output_format: str = DEFAULTS["output_format"],
) -> list[RefItem]:
    non_comment_lines = [
        ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")
    ]
    if not non_comment_lines:
        return []

    reader = csv.DictReader(io.StringIO("\n".join(non_comment_lines)), delimiter="\t")
    if not reader.fieldnames:
        raise ValueError(f"{source}: missing TSV header row")

    normalized = {(fn or "").strip().lower(): fn for fn in reader.fieldnames}
    if "date" not in normalized:
        raise ValueError(f"{source}: TSV file must include a 'date' column")

    # reading columns, in the order they appear in the file
    reading_cols = [
        (fn, READING_COLUMNS[(fn or "").strip().lower()])
        for fn in reader.fieldnames
        if (fn or "").strip().lower() in READING_COLUMNS
    ]
    if not reading_cols:
        raise ValueError(
            f"{source}: TSV file must include at least one reading column "
            f"({', '.join(READING_COLUMNS)})"
        )

    items: list[RefItem] = []
    dates = DateTracker(start_year, source, interactive_year)
    for row_num, row in enumerate(reader, 2):
        raw_date = (row.get(normalized["date"]) or "").strip()
        row_date = None
        if raw_date:
            try:
                parsed = parse_date(raw_date)
                if parsed is None:
                    raise ValueError(f"unrecognized date: {raw_date!r}")
                row_date = dates.resolve(parsed, raw_date)
            except ValueError as exc:
                raise ValueError(f"{source}, row {row_num}: {exc}") from None

        for col_name, slot in reading_cols:
            cell = (row.get(col_name) or "").strip()
            if not cell:
                continue
            if row_date is None:
                warn(f"{source}, row {row_num}: no date; its readings go to 'undated'")
            for part in re.split(r"\s*/\s*", cell):
                ref = part.strip()
                if ref:
                    items.append(RefItem(row_date, ref, slot=slot, output_format=output_format))
    return items


BOOK_REST = re.compile(r"^((?:[1-3]\s)?[A-Za-z][A-Za-z\s]*?)\s+(\d.*)$")
PAREN = re.compile(r"\(([^)]*)\)")
TOKEN_FIRST = re.compile(r"^(\d+):(\d+)(?:-(\d+))?$")
TOKEN_NEXT = re.compile(r"^(\d+)(?:-(\d+))?$")


def _antiphon_start(book: str, rest: str, groups) -> int | None:
    if book.lower() not in ("psalm", "psalms") or not groups:
        return None
    last = groups[-1]
    if rest[last.end() :].strip():
        return None
    prefix = rest[: last.start()]
    if len(groups) > 1 or ":" not in prefix:
        return last.start()
    first = re.match(r"\d+", last.group(1).strip())
    if first and int(first.group()) == int(re.findall(r"\d+", prefix)[-1]) + 1:
        return None
    return last.start()


def _merge_ranges(tokens: list[str]) -> str | None:
    m = TOKEN_FIRST.match(tokens[0])
    if not m:
        return None
    chapter = m.group(1)
    ranges = [(int(m.group(2)), int(m.group(3) or m.group(2)))]
    for tok in tokens[1:]:
        m = TOKEN_NEXT.match(tok)
        if not m:
            return None
        ranges.append((int(m.group(1)), int(m.group(2) or m.group(1))))
    merged = [ranges[0]]
    for start, end in ranges[1:]:
        if start <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return chapter + ":" + ", ".join(
        str(a) if a == b else f"{a}-{b}" for a, b in merged
    )


def clean_reference(ref: str, include_optional: bool = DEFAULTS["include_optional"]) -> str:
    ref = ref.replace("\u00a0", " ")
    ref = re.sub(r"[\u2010-\u2015\u2212]", "-", ref)  # any dash -> hyphen
    ref = re.sub(r"\s+", " ", ref).strip()
    m = BOOK_REST.match(ref)
    if not m:
        return ref
    book, rest = m.groups()

    antiphon = _antiphon_start(book, rest, list(PAREN.finditer(rest)))

    def repl(mo):
        if mo.start() == antiphon or not include_optional:
            return " "
        return f" {mo.group(1)} "

    rest = PAREN.sub(repl, rest)
    rest = re.sub(r"(?<=\d)[a-d](?![A-Za-z])", "", rest)
    rest = re.sub(r"\s*-+\s*", "-", rest)
    rest = re.sub(r"(\d+):\s+(?=\d+:)", "", rest)
    rest = re.sub(r":\s+", ":", rest)
    tokens = [t for t in re.split(r"[,;\s]+", rest.strip(" :;,")) if t]
    if not tokens:
        return book

    groups: list[list[str]] = []
    for tok in tokens:
        if ":" in tok or not groups:
            groups.append([tok])
        else:
            groups[-1].append(tok)
    parts = [_merge_ranges(g) or ", ".join(g) for g in groups]
    return f"{book} " + "; ".join(parts)


def infer_year(path: str) -> int | None:
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", Path(path).stem)
    return int(m.group(1)) if m else None


def collect_references(args) -> list[RefItem]:
    fmt = args.output_format
    items: list[RefItem] = list(getattr(args, "_prompted_items", []))
    items += [RefItem(None, ref, output_format=fmt) for ref in args.references]

    start_year = args.year
    if args.file:
        if start_year is None:
            start_year = infer_year(args.file)
            if start_year:
                print(
                    f"Using {start_year} as the year of the first date "
                    "(from the file name; override with --year)."
                )
        text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
        if is_tsv_content(args.file, text):
            file_items = parse_reference_tsv(
                text, args.file, start_year, interactive_year=True, output_format=fmt
            )
        else:
            file_items = parse_reference_lines(
                text.splitlines(), args.file, start_year, interactive_year=True, output_format=fmt
            )
        print(f"Read {len(file_items)} references from {args.file}")
        if file_items:
            print(f"First: {file_items[0].date or 'undated'}  {file_items[0].ref}")
            print(f"Last:  {file_items[-1].date or 'undated'}  {file_items[-1].ref}")
        items += file_items
    if not items and not sys.stdin.isatty():
        stdin_text = sys.stdin.read()
        if is_tsv_content("stdin", stdin_text):
            items += parse_reference_tsv(stdin_text, "stdin", start_year, output_format=fmt)
        else:
            items += parse_reference_lines(
                stdin_text.splitlines(), "stdin", start_year, output_format=fmt
            )
    return items


# --------------------------------------------------------------------------- #
# Interactive setup
# --------------------------------------------------------------------------- #
def _ask_yes_no(prompt: str, default: bool = False) -> bool:
    hint = "y/N" if not default else "Y/n"
    default_label = "Yes" if default else "No"
    while True:
        raw = input(f"{prompt} [{hint}, default: {default_label}]: ").strip().lower()
        if not raw:
            print(f"  -> {default_label}")
            return default
        if raw in ("y", "yes", "true", "1"):
            return True
        if raw in ("n", "no", "false", "0"):
            return False
        print("Please enter 'y' or 'n' (or press Enter for default).")


def _ask_choice(prompt: str, options: list[tuple[str, str, object]], default_key: str):
    menu = " / ".join(f"[{k}] {label}" for k, label, _ in options)
    default_label = next(
        (label for k, label, _ in options if k.lower() == default_key.lower()),
        default_key,
    )
    lookup: dict[str, tuple[str, object]] = {}
    for k, label, val in options:
        lookup[k.lower()] = (label, val)
        lookup[label.lower()] = (label, val)
    while True:
        raw = input(f"{prompt} {menu} [default: {default_key} {default_label}]: ").strip().lower()
        if not raw:
            chosen_label, chosen_val = lookup[default_key.lower()]
            print(f"  -> {chosen_label}")
            return chosen_val
        if raw in lookup:
            return lookup[raw][1]
        print(f"Please choose one of: {', '.join(k for k, _, _ in options)}.")


def _prompt_reading_type(prompt: str, default_value: str | None = None) -> str | None:
    choices_str = "/".join(PROMPT_READING_TYPES)
    default_label = default_value or "auto"
    while True:
        raw = input(f"{prompt} ({choices_str}) [default: {default_label}]: ").strip().lower()
        if not raw:
            print(f"  -> {default_label}")
            return None if default_label == "auto" else default_label
        if raw == "auto":
            return None
        if raw in ("resp", "r"):
            return "responsive"
        if raw in PROMPT_READING_TYPES:
            return raw
        print(f"Please enter 'auto' or one of: {choices_str}.")


def prompt_user_setup(args) -> None:
    print("\n=== FreeShow + Typst Bible Setup ===")
    print("Press Enter to accept the default in brackets.\n")

    # 1. Input Source
    print("--- 1. Input Source ---")
    typing_refs = bool(
        _ask_choice(
            "Source:",
            [("1", "Type references (default)", True), ("2", "Load TSV/text file", False)],
            "1",
        )
    )

    # 2. Output Type & Reading Options
    print("\n--- 2. Output Type & Reading Options ---")
    out_input = input(f"Output folder [{args.out}]: ").strip().strip('"').strip("'")
    if out_input:
        args.out = out_input
    else:
        print(f"  -> {args.out}")

    args.overwrite = _ask_yes_no("Overwrite existing files", default=args.overwrite)

    fmt_default_key = {"slides": "1", "typst": "2", "both": "3"}.get(args.output_format, "3")
    default_fmt = str(
        _ask_choice(
            "Output type",
            [
                ("1", "Slides (.show/.txt)", "slides"),
                ("2", "Typst (.typ)", "typst"),
                ("3", "Both", "both"),
            ],
            fmt_default_key,
        )
    )
    args.output_format = default_fmt

    per_reading_mode = False
    if typing_refs:
        per_reading_mode = bool(
            _ask_choice(
                "Apply defaults automatically or customize each reading",
                [
                    ("1", "Auto (same defaults for all)", False),
                    ("2", "Per reading (set reading individually)", True),
                ],
                "1",
            )
        )
    if not per_reading_mode:
        args.kind = _prompt_reading_type("Reading type", default_value=args.kind)

    # 3. References & Dates
    print("\n--- 3. References & Dates ---")
    configured_items: list[RefItem] = []

    if not typing_refs:
        while True:
            file_path = input("Path to TSV or text file: ").strip().strip('"').strip("'")
            if file_path and Path(file_path).expanduser().is_file():
                args.file = file_path
                break
            print("File not found. Please enter a valid path.")

        inferred = args.year or infer_year(args.file)
        yr_default = str(inferred) if inferred else "none"
        year_input = input(f"Starting year for yearless dates [{yr_default}]: ").strip()
        if year_input:
            if not re.fullmatch(r"(?:19|20)\d{2}", year_input):
                raise ValueError("Starting year must be a 4-digit year (e.g. 2026).")
            args.year = int(year_input)
        else:
            print(f"  -> {yr_default}")

        args.include_optional = _ask_yes_no(
            "Include optional parenthetical verses (e.g. Luke 3:1-14 (15-20))",
            default=args.include_optional,
        )
    else:
        date_input = input("Service date (e.g. 2026-12-13 or 13-Dec) [undated]: ").strip()
        active_date = None
        if date_input:
            parsed_d = parse_date(date_input)
            if parsed_d is None:
                raise ValueError(
                    f"Could not parse date {date_input!r} (try YYYY-MM-DD or 13-Dec)."
                )
            if parsed_d[0] == "full":
                active_date = parsed_d[1]
            else:
                _, month, day = parsed_d
                yr = args.year or prompt_start_year(f"date {date_input!r}")
                active_date = datetime(yr, month, day).strftime("%Y-%m-%d")
        else:
            print("  -> undated")

        if per_reading_mode:
            print("Enter each reference (blank line when done); you will set reading after each one.")
        else:
            print("Enter each reference (blank line when done);")

        while True:
            ref_line = input("  Reference: ").strip()
            if not ref_line:
                break
            item_type = None
            if per_reading_mode:
                item_type = _prompt_reading_type(
                    f"  Reading Type for '{ref_line}'", default_value=args.kind
                )
            configured_items.append(
                RefItem(active_date, ref_line, reading_type=item_type, output_format=default_fmt)
            )

    args._prompted_items = configured_items

    any_slides = default_fmt in ("slides", "both")
    any_typst = default_fmt in ("typst", "both")

    # 4. Slide Layout
    if any_slides:
        print("\n--- 4. Slide Layout ---")
        mode_default = "2" if args.per_verse else "1"
        args.per_verse = bool(
            _ask_choice(
                "Slide grouping:",
                [("1", "Passage slides", False), ("2", "One verse per slide", True)],
                mode_default,
            )
        )

        fs_input = input(f"Font size in px [{args.font_size}]: ").strip()
        if fs_input:
            if not fs_input.isdigit() or int(fs_input) <= 0:
                raise ValueError("Font size must be a positive integer.")
            args.font_size = int(fs_input)
        else:
            print(f"  -> {args.font_size}")

        cap_default = str(args.max_chars) if args.max_chars else "auto-fit to box"
        cap_input = input(f"Max characters per slide [{cap_default}]: ").strip().lower()
        if cap_input:
            if cap_input in ("auto", "auto-fit", "none"):
                args.max_chars = None
            elif cap_input.isdigit() and int(cap_input) > 0:
                args.max_chars = int(cap_input)
            else:
                raise ValueError("Max characters must be a positive integer or 'auto'.")
        else:
            print(f"  -> {cap_default}")

        args.verse_numbers = _ask_yes_no("Show verse numbers", default=args.verse_numbers)
        args.verse_per_line = _ask_yes_no(
            "Start each verse on a new line", default=args.verse_per_line
        )
        args.no_ref_line = _ask_yes_no("Hide bottom reference label", default=args.no_ref_line)

    # 5. Typst & Output Files
    print("\n--- 5. Typst & Output Files ---")
    if any_typst:
        if _ask_yes_no("Customize Typst library or .typ output path", default=False):
            lib_default = args.lib or "auto"
            lib_input = input(f"Typst library path [{lib_default}]: ").strip().strip('"').strip("'")
            if lib_input:
                args.lib = lib_input
            else:
                print(f"  -> {lib_default}")

            if typing_refs:
                typst_out_default = args.typst_out or "<out>/<date>/<date>.typ"
                typst_out_input = input(
                    f"Custom .typ output path [{typst_out_default}]: "
                ).strip().strip('"').strip("'")
                if typst_out_input:
                    args.typst_out = typst_out_input
                else:
                    print(f"  -> {typst_out_default}")

        args.compile = _ask_yes_no("Compile Typst files to PDF", default=args.compile)
    else:
        print("  -> No Typst files selected")

    print("====================================\n")


# --------------------------------------------------------------------------- #
# Main workflow
# --------------------------------------------------------------------------- #
def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Bible references -> FreeShow shows + text files + Typst documents (ESV via BibleGateway)"
    )
    p.add_argument("references", nargs="*", help='e.g. "John 3:16-18" "Psalm 23"')
    p.add_argument(
        "-f", "--file",
        help="TSV schedule file or text file with dates and Bible references (# for comments)",
    )
    p.add_argument(
        "-o", "--out",
        default=str(DEFAULTS["output_dir"]),
        help=f"output root folder (default: {DEFAULTS['output_dir']})",
    )
    p.add_argument(
        "--output-format", choices=OUTPUT_FORMATS, default=DEFAULTS["output_format"],
        help=f"default output format: slides, typst, or both (default: {DEFAULTS['output_format']})",
    )
    p.add_argument(
        "--responsive", action="store_true", default=DEFAULTS["responsive"],
        help="format every reading as an alternating Pastor/People responsive reading",
    )
    p.add_argument(
        "--typst-out", default=DEFAULTS["typst_out"],
        help="custom output .typ path (only when all inputs share one service date or 'undated')",
    )
    p.add_argument(
        "--lib", default=DEFAULTS["lib_path"],
        help="path to the Typst library (default: worshipPlanning_v2.typ next to this script, else worshipPlanning.typ)",
    )
    p.add_argument(
        "--type", choices=PROMPT_READING_TYPES, default=DEFAULTS["reading_type"], dest="kind",
        help="force the reading type for every passage ('responsive' = Pastor/People alternating)",
    )
    p.add_argument(
        "--compile", action="store_true", default=DEFAULTS["compile_pdf"],
        help="compile generated Typst files to PDF",
    )
    p.add_argument(
        "--font-size", type=int, default=DEFAULTS["font_size"],
        help=f"slide font size in px (default: {DEFAULTS['font_size']})",
    )
    p.add_argument(
        "--max-chars", type=int, default=DEFAULTS["max_chars"],
        help="optional max character cap per slide (default: auto-fit to visible box)",
    )
    p.add_argument(
        "--per-verse", action="store_true", default=DEFAULTS["per_verse"],
        help="create an individual slide for each verse",
    )
    p.add_argument(
        "--verse-numbers", action="store_true", default=DEFAULTS["verse_numbers"],
        help="include verse numbers (omitted by default)",
    )
    p.add_argument(
        "--verse-per-line", action="store_true", default=DEFAULTS["verse_per_line"],
        help="put each verse on its own line (slides, text and Typst)",
    )
    p.add_argument(
        "--no-ref-line", action="store_true", default=DEFAULTS["no_ref_line"],
        help="omit the reference label on each slide",
    )
    p.add_argument(
        "--year", type=int, default=DEFAULTS["year"],
        help="year of the FIRST date in the file, for dates like 28-Nov (default: taken from file name)",
    )
    p.add_argument(
        "--include-optional", action="store_true", default=DEFAULTS["include_optional"],
        help="include optional verses written in parentheses, e.g. Luke 3:1-14 (15-20)",
    )
    p.add_argument(
        "--delay", type=float, default=DEFAULTS["delay"],
        help=f"seconds to wait between requests (default: {DEFAULTS['delay']})",
    )
    p.add_argument(
        "--overwrite", action="store_true", default=DEFAULTS["overwrite"],
        help="regenerate existing .show and .txt files (default: skip them to resume)",
    )
    return p


def main() -> None:
    p = build_arg_parser()
    args = p.parse_args()
    if args.font_size <= 0:
        p.error("--font-size must be a positive number")

    try:
        if sys.stdin.isatty() and not args.file and not args.references:
            prompt_user_setup(args)
        items = collect_references(args)
        if not items:
            p.error("no references given")
        needs_typst = any(it.output_format in ("typst", "both") for it in items)
        if args.typst_out and needs_typst and len({it.date or "undated" for it in items}) > 1:
            p.error(
                "inputs span several dates/sets; drop --typst-out to write one <date>.typ per set"
            )
        lib_path = find_lib(args.lib) if needs_typst else None
        lib_text = lib_path.read_text(encoding="utf-8-sig") if lib_path else ""
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        sys.exit(130)
    except (ValueError, OSError) as exc:
        p.error(str(exc))

    forced_kind, forced_resp = resolve_reading_type(args.kind)

    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})

    failures: list[str] = []
    used_stems: set[str] = set()
    seq_counts: dict[str | None, int] = {}
    fetched = False
    passages_by_group: dict[str, list[Passage]] = defaultdict(list)

    for item in items:
        date, raw_ref = item.date, item.ref
        ref = clean_reference(raw_ref, args.include_optional)
        item_kind, item_resp = resolve_reading_type(item.reading_type)
        # "responsive" is only a layout choice; it does not decide the reading type
        effective_resp = bool(item_resp or forced_resp or args.responsive)
        item_fmt = item.output_format

        mode_tag = "responsive" if effective_resp else "standard"
        label = f"{date} {ref} [{mode_tag}, {item_fmt}]" if date else f"{ref} [{mode_tag}, {item_fmt}]"
        if ref != raw_ref:
            label += f"   [from: {raw_ref}]"

        group_key = date or "undated"
        group_dir = out / group_key

        seq_counts[date] = seq_counts.get(date, 0) + 1
        seq_num = seq_counts[date]
        stem = "_".join([date, f"{seq_num:02d}", slugify(ref)] if date else [slugify(ref)])
        base, n = stem, 2
        while stem in used_stems:
            stem, n = f"{base}_{n}", n + 1
        used_stems.add(stem)

        show_path = group_dir / f"{stem}.show"
        text_path = group_dir / f"{stem}.txt"
        wants_slides = item_fmt in ("slides", "both")
        wants_typst = item_fmt in ("typst", "both")

        # Resume: reuse existing files, unless they were made in the other reading mode
        if wants_slides and show_path.exists() and text_path.exists() and not args.overwrite:
            cached = None
            try:
                cached = parse_passage_file(text_path)
            except Exception as exc:
                warn(f"could not read existing {text_path.name} ({exc}); regenerating")
            if cached is not None and cached.responsive != effective_resp:
                print(
                    f"- {label}: existing files are "
                    f"{'responsive' if cached.responsive else 'standard'}; regenerating"
                )
            elif cached is not None:
                print(f"- {label}: already exists, skipped")
                if wants_typst:
                    cached.date, cached.seq = group_key, seq_num
                    cached.kind = resolve_kind(item_kind, forced_kind, item.slot, cached.ref)
                    passages_by_group[group_key].append(cached)
                continue

        if fetched:
            time.sleep(args.delay)
        fetched = True

        try:
            canonical, pieces = fetch_passage(session, ref)
            shown_ref = display_ref(ref if re.search(r"[,;]", ref) else canonical)
            kind = resolve_kind(item_kind, forced_kind, item.slot, canonical, ref)
            title = f"{date} {shown_ref}" if date else shown_ref
            paragraphs = build_paragraphs(
                pieces, args.verse_numbers, args.verse_per_line, effective_resp
            )
            summary_parts: list[str] = []
            n_verses = len(verses_from_pieces(pieces))

            if wants_slides:
                slides = build_slides(
                    book_name(shown_ref),
                    verses_from_pieces(pieces),
                    args.verse_numbers,
                    font_size=args.font_size,
                    max_chars=args.max_chars,
                    per_verse=args.per_verse,
                    verse_per_line=args.verse_per_line,
                    responsive=effective_resp,
                )
                group_dir.mkdir(parents=True, exist_ok=True)
                show = build_show(title, slides, args, responsive=effective_resp)
                with open(show_path, "w", encoding="utf-8") as fh:
                    json.dump(show, fh, ensure_ascii=False, indent=2)
                text_path.write_text(
                    build_text(title, paragraphs, responsive=effective_resp), encoding="utf-8"
                )
                summary_parts.append(f"{len(slides)} slides")

            if wants_typst:
                passages_by_group[group_key].append(
                    Passage(
                        path=text_path, date=group_key, seq=seq_num, ref=shown_ref,
                        version=VERSION, paragraphs=paragraphs,
                        responsive=effective_resp, kind=kind,
                    )
                )
                summary_parts.append("typst")

            print(
                f"\u2713 {label}: {n_verses} verses -> "
                f"{', '.join(summary_parts) or 'done'} ({group_key}/{stem})"
            )
        except Exception as exc:
            failures.append(label)
            print(f"\u2717 {label}: {exc}", file=sys.stderr)

    for group_key, group_passages in passages_by_group.items():
        group_passages.sort(key=lambda item: (item.seq, item.path.name))
        group_dir = out / group_key
        typ_target = (
            Path(args.typst_out).expanduser()
            if args.typst_out
            else group_dir / f"{group_key}.typ"
        )
        typ_target.parent.mkdir(parents=True, exist_ok=True)
        typ_target.write_text(
            build_document(group_passages, lib_path.name, lib_text), encoding="utf-8"
        )
        refs_summary = "; ".join(item.ref for item in group_passages)
        print(
            f"wrote {typ_target}  ({len(group_passages)} reading"
            f"{'s' if len(group_passages) != 1 else ''}: {refs_summary})"
        )
        if args.compile:
            try:
                compile_typst(typ_target)
                print(f"compiled {typ_target.with_suffix('.pdf')}")
            except Exception as exc:
                failures.append(f"compile {typ_target.name}")
                print(f"\u2717 compile {typ_target.name}: {exc}", file=sys.stderr)

    print(f"\nDone. Output in {out.resolve()}")
    if failures:
        print("Failed: " + "; ".join(failures), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()