#!/usr/bin/env python3
"""
bible_to_worship.py

Takes Bible references (via CLI arguments, TSV schedule, text file, stdin, or
interactive prompts), pulls the ESV text from BibleGateway, and outputs per
service/date or reference set into <out>/<date>/ (or <out>/undated/):
  * FreeShow show files (.show, JSON)
  * Plain text files (.txt)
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
import math
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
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
    "reading_type": None,                     # Force "ot" | "epistle" | "gospel" | "psalm" or None (auto)
    "responsive": False,                      # True = responsive reading by default; False = standard
    "font_size": 120,                         # Slide font size in pt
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

# Visible FreeShow main text box geometry (px)
TEXT_BOX_TOP = 50
TEXT_BOX_LEFT = 100
TEXT_BOX_WIDTH = 1720
TEXT_BOX_HEIGHT = 820
MIN_LINES_PER_SLIDE = 5
MIN_TAIL_CHARS = 10

READING_COLUMNS = (
    "psalm",
    "old testament reading",
    "new testament reading",
    "gospel",
)

OUTPUT_FORMATS = ("slides", "typst", "both")

STRIP_SELECTORS = (
    "div.footnotes, div.crossrefs, sup.footnote, sup.crossreference, "
    "sup.versenum, span.chapternum, h1, h2, h3, h4, a.full-chap-link, "
    ".passage-other-trans"
)

SUPERSCRIPT = str.maketrans(
    "0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"
)

SPLITTERS = (
    r"(?:(?<=[.!?])|(?<=[.!?][\u201d\u2019]))\s+",
    r"(?<=[;:])\s+",
    r"(?<=,)\s+",
    r"\s+",
)

# --------------------------------------------------------------------------- #
# Typst constants
# --------------------------------------------------------------------------- #
LIB_NAMES = ("worshipPlanning_v2.typ", "worshipPlanning.typ")

KINDS = {
    "ot": dict(fn="reading", label="Old Testament", leader="r", people="pe", resp=True),
    "epistle": dict(fn="reading", label="Epistle", leader="r", people="pe", resp=True),
    "gospel": dict(fn="gospel", label="Holy Gospel", leader="pa", people="pe", resp=True),
    "psalm": dict(fn="reading", label="Psalm", leader="r", people="pe", resp=False),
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
#set text(font: "Linux Libertine", lang: "en", size: 19pt)
'''

HEADER_RE = re.compile(
    r"^(?:(?P<date>\d{4}-\d{2}-\d{2})\s+)?(?P<ref>.*?)(?:\s*\((?P<ver>[^)]+)\))?\s*$"
)
FILENAME_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<seq>\d+)_")
COPYRIGHT_RE = re.compile(r"^\s*Scripture quotations", re.IGNORECASE)
GUIDE_RE = re.compile(r"(?ms)^// >>> USER GUIDE BEGIN.*?^// <<< USER GUIDE END[^\n]*\n?")
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
DOC_COMMENT_RE = re.compile(r"(?m)^[ \t]*///[^\n]*\n?")
LINE_COMMENT_RE = re.compile(r"(?m)^[ \t]*//(?!\s*={4,})[^\n]*\n?")
_SPECIAL = re.compile(r"([\\#$*_`@<>\[\]~])")


@dataclass
class Passage:
    path: Path
    date: str
    seq: int
    ref: str
    version: str
    paragraphs: list[str] = field(default_factory=list)
    responsive: bool | None = None

    @property
    def book(self) -> str:
        m = re.match(r"^(.+?)\s+\d", self.ref)
        return m.group(1) if m else self.ref


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


# --------------------------------------------------------------------------- #
# Fetching / parsing
# --------------------------------------------------------------------------- #
def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verse_key(span) -> tuple[int, int] | None:
    for cls in span.get("class", []):
        m = re.match(r"^[\w-]+?-(\d+)-(\d+)$", cls)
        if m and cls != "text":
            return int(m.group(1)), int(m.group(2))
    return None


def fetch_passage(session: requests.Session, reference: str):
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

    verses: dict[tuple[int, int], list[str]] = {}
    for container in containers:
        for el in container.select(STRIP_SELECTORS):
            el.extract()
        for br in container.find_all("br"):
            br.replace_with(" ")
        for el in container.select(".small-caps"):
            el.replace_with(el.get_text().upper())

        local: dict[tuple[int, int], list[str]] = {}
        for span in container.select("span.text"):
            key = verse_key(span)
            if key is None:
                continue
            text = clean(span.get_text())
            if text:
                local.setdefault(key, []).append(text)
        for key, parts in local.items():
            verses.setdefault(key, parts)

    if not verses:
        raise ValueError("passage page contained no verses")

    return canonical, [(ch, v, " ".join(parts)) for (ch, v), parts in verses.items()]


# --------------------------------------------------------------------------- #
# Slide building & visible-box overflow fitting
# --------------------------------------------------------------------------- #
def split_text(text: str, limit: int, level: int = 0) -> list[str]:
    if len(text) <= limit or level >= len(SPLITTERS):
        return [text]
    parts = re.split(SPLITTERS[level], text)
    if len(parts) == 1:
        return split_text(text, limit, level + 1)
    out, cur = [], ""
    for part in parts:
        for piece in split_text(part, limit, level + 1):
            candidate = f"{cur} {piece}" if cur else piece
            if len(candidate) <= limit:
                cur = candidate
            else:
                if cur:
                    out.append(cur)
                cur = piece
    if cur:
        out.append(cur)
    return out


def book_name(reference: str) -> str:
    m = re.match(r"^((?:[123]\s)?[A-Za-z][A-Za-z\s]*?)\s+\d", reference)
    return m.group(1) if m else reference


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


def slide_capacity(font_size: int, max_chars: int | None) -> tuple[int, int, int]:
    """
    Estimate visible box capacity for `font_size` inside TEXT_BOX_WIDTH x TEXT_BOX_HEIGHT.
    Returns `(max_lines, chars_per_line, max_slide_chars)`.
    """
    safe_font = max(font_size, 12)
    px_per_pt = 96.0 / 72.0
    line_height_px = safe_font * px_per_pt * 1.05
    max_lines = max(MIN_LINES_PER_SLIDE, int(TEXT_BOX_HEIGHT // line_height_px))

    avg_char_width_px = safe_font * px_per_pt * 0.31
    chars_per_line = max(24, int(TEXT_BOX_WIDTH // avg_char_width_px))

    box_char_budget = max_lines * chars_per_line
    effective_limit = (
        min(max_chars, box_char_budget) if max_chars and max_chars > 0 else box_char_budget
    )
    return max_lines, chars_per_line, effective_limit


def _segment_display_len(seg) -> int:
    _, _, num, text = seg
    return len(text) + (len(num) + 1 if num else 0)


def _segment_lines_needed(seg, chars_per_line: int) -> int:
    return max(1, math.ceil(_segment_display_len(seg) / max(chars_per_line, 1)))


def _segments_lines_used(segs: list, chars_per_line: int, verse_per_line: bool) -> int:
    if not segs:
        return 0
    if verse_per_line:
        return sum(_segment_lines_needed(s, chars_per_line) for s in segs)
    total_chars = sum(_segment_display_len(s) for s in segs) + max(0, len(segs) - 1)
    return max(1, math.ceil(total_chars / max(chars_per_line, 1)))


def _split_segment_to_limit(seg, max_slide_chars: int):
    ch, v, num, text = seg
    reserve = len(num) + 1 if num else 0
    piece_limit = max(max_slide_chars - reserve, 24)
    if _segment_display_len(seg) <= max_slide_chars:
        return [seg]
    pieces = split_text(text, piece_limit)
    if len(pieces) > 1 and len(pieces[-1]) < MIN_TAIL_CHARS:
        combined_last = f"{pieces[-2]} {pieces[-1]}"
        if len(combined_last) <= piece_limit:
            pieces = pieces[:-2] + [combined_last]
    return [
        (ch, v, num if i == 0 else None, piece)
        for i, piece in enumerate(pieces)
    ]


def _fits_in_slide(
    current_segs: list,
    candidate_seg,
    max_lines: int,
    chars_per_line: int,
    max_slide_chars: int,
    verse_per_line: bool,
    per_verse: bool,
) -> bool:
    if per_verse and current_segs:
        if (current_segs[0][0], current_segs[0][1]) != (candidate_seg[0], candidate_seg[1]):
            return False

    trial = current_segs + [candidate_seg]
    total_chars = sum(_segment_display_len(s) for s in trial) + max(0, len(trial) - 1)
    if total_chars > max_slide_chars:
        return False

    lines_used = _segments_lines_used(trial, chars_per_line, verse_per_line)
    return lines_used <= max_lines


def _rejoin_same_verse_fragments(segs: list) -> list:
    """
    Re-merge consecutive pieces of the same `(chapter, verse)` that were split
    across slides so the end of a verse flows naturally with the rest of the text
    instead of remaining a detached orphan fragment.
    """
    if not segs:
        return []
    merged: list = []
    for seg in segs:
        ch, v, num, txt = seg
        if (
            merged
            and merged[-1][0] == ch
            and merged[-1][1] == v
            and num is None
        ):
            prev_ch, prev_v, prev_num, prev_txt = merged[-1]
            merged[-1] = (prev_ch, prev_v, prev_num, f"{prev_txt} {txt}".strip())
        else:
            merged.append(seg)
    return merged


def build_slides(
    book: str,
    verses,
    show_numbers: bool,
    font_size: int = DEFAULTS["font_size"],
    max_chars: int | None = DEFAULTS["max_chars"],
    per_verse: bool = DEFAULTS["per_verse"],
    verse_per_line: bool = DEFAULTS["verse_per_line"],
) -> list[dict]:
    """
    Build slides that target at least MIN_LINES_PER_SLIDE (5) lines when text is
    available, stay strictly inside the visible FreeShow text box, and cascade
    any overflow down subsequent slides without leaving orphan verse ends.
    """
    max_lines, chars_per_line, max_slide_chars = slide_capacity(font_size, max_chars)
    target_min_lines = min(MIN_LINES_PER_SLIDE, max_lines)

    queue = []
    for ch, v, text in verses:
        num = str(v) if show_numbers else None
        queue.extend(_split_segment_to_limit((ch, v, num, text), max_slide_chars))

    chunks: list[list] = []
    cur: list = []

    while queue:
        seg = queue.pop(0)
        if _fits_in_slide(
            cur, seg, max_lines, chars_per_line, max_slide_chars, verse_per_line, per_verse
        ):
            cur.append(seg)
        else:
            if cur:
                chunks.append(cur)
                cur = []
            if _fits_in_slide(
                [], seg, max_lines, chars_per_line, max_slide_chars, verse_per_line, per_verse
            ):
                cur.append(seg)
            else:
                halved = max(24, len(seg[3]) // 2)
                sub_pieces = split_text(seg[3], halved)
                if len(sub_pieces) > 1:
                    ch, v, num, _ = seg
                    queue = [
                        (ch, v, num if idx == 0 else None, p_txt)
                        for idx, p_txt in enumerate(sub_pieces)
                    ] + queue
                else:
                    cur.append(seg)

    if cur:
        chunks.append(cur)

    # Cascading verification & minimum-line rebalance pass down all slides
    idx = 0
    while idx < len(chunks):
        kept: list = []
        overflow: list = []
        for seg in chunks[idx]:
            if not overflow and _fits_in_slide(
                kept, seg, max_lines, chars_per_line, max_slide_chars, verse_per_line, per_verse
            ):
                kept.append(seg)
            else:
                overflow.append(seg)
        if overflow:
            chunks[idx] = kept
            if idx + 1 < len(chunks):
                chunks[idx + 1] = overflow + chunks[idx + 1]
            else:
                chunks.append(overflow)

        # Pull segments from the next slide if current slide has < target_min_lines
        while (
            not per_verse
            and idx + 1 < len(chunks)
            and chunks[idx + 1]
            and _segments_lines_used(chunks[idx], chars_per_line, verse_per_line) < target_min_lines
        ):
            nxt = chunks[idx + 1][0]
            if _fits_in_slide(
                chunks[idx], nxt, max_lines, chars_per_line, max_slide_chars, verse_per_line, False
            ):
                chunks[idx].append(chunks[idx + 1].pop(0))
                if not chunks[idx + 1]:
                    chunks.pop(idx + 1)
            else:
                break

        idx += 1

    # Merge a trailing short slide or orphan end into the previous slide if it fits
    if not per_verse and len(chunks) >= 2:
        last_lines = _segments_lines_used(chunks[-1], chars_per_line, verse_per_line)
        last_chars = sum(_segment_display_len(s) for s in chunks[-1])
        if last_lines < target_min_lines or last_chars < MIN_TAIL_CHARS * 2:
            merged = list(chunks[-2])
            rem = list(chunks[-1])
            while rem and _fits_in_slide(
                merged, rem[0], max_lines, chars_per_line, max_slide_chars, verse_per_line, False
            ):
                merged.append(rem.pop(0))
            if not rem:
                chunks[-2] = merged
                chunks.pop()
            else:
                chunks[-2] = merged
                chunks[-1] = rem

    # Rejoin same-verse fragments within each slide before formatting
    for i, c in enumerate(chunks):
        chunks[i] = _rejoin_same_verse_fragments(c)

    return [
        {"label": format_reference(book, [(s[0], s[1]) for s in c]), "segments": c}
        for c in chunks
        if c
    ]


# --------------------------------------------------------------------------- #
# FreeShow & plain text output
# --------------------------------------------------------------------------- #
def new_id() -> str:
    return uuid.uuid4().hex[:11]


def make_lines(segments, font_size: int, verse_per_line: bool):
    num_style = f"font-size:{round(font_size * 0.55)}pt;vertical-align:super;"
    txt_style = f"font-size:{font_size}pt;"
    groups = [[s] for s in segments] if verse_per_line else [segments]
    lines = []
    for group in groups:
        runs = []
        for i, (_, _, num, text) in enumerate(group):
            if num:
                runs.append({"value": num + " ", "style": num_style})
            tail = " " if i < len(group) - 1 else ""
            runs.append({"value": text + tail, "style": txt_style})
        lines.append({"align": "text-align:center;", "text": runs})
    return lines


def build_show(name: str, slides, args):
    now = int(time.time() * 1000)
    slide_defs, layout_slides = {}, []
    ref_font_size = round(args.font_size * 0.6)
    main_box_style = (
        f"top:{TEXT_BOX_TOP}px;left:{TEXT_BOX_LEFT}px;"
        f"height:{TEXT_BOX_HEIGHT}px;width:{TEXT_BOX_WIDTH}px;"
    )

    for s in slides:
        items = [
            {
                "type": "text",
                "lines": make_lines(s["segments"], args.font_size, args.verse_per_line),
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
                                    "style": f"font-size:{ref_font_size}pt;",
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


def build_text(name: str, slides, verse_per_line: bool) -> str:
    blocks = []
    for s in slides:
        pieces = [
            f"{num.translate(SUPERSCRIPT)} {text}" if num else text
            for _, _, num, text in s["segments"]
        ]
        blocks.append(("\n" if verse_per_line else " ").join(pieces))
    body = "\n\n".join(blocks)
    return f"{name} ({VERSION})\n\n{body}\n\n{ESV_COPYRIGHT}\n"


def passage_from_slides(
    path: Path,
    date_key: str,
    seq: int,
    shown_ref: str,
    slides,
    verse_per_line: bool,
    responsive: bool | None = None,
) -> Passage:
    paragraphs = [
        ("\n" if verse_per_line else " ").join(
            f"{num.translate(SUPERSCRIPT)} {text}" if num else text
            for _, _, num, text in s["segments"]
        )
        for s in slides
    ]
    return Passage(
        path=path,
        date=date_key,
        seq=seq,
        ref=shown_ref,
        version=VERSION,
        paragraphs=paragraphs,
        responsive=responsive,
    )


# --------------------------------------------------------------------------- #
# Typst parsing, pruning & generation
# --------------------------------------------------------------------------- #
def parse_passage_file(path: Path) -> Passage:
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


def render_block(p: Passage, kind: str, last: bool) -> str:
    k = KINDS[kind]
    page_bk = bool_(not last)
    resp_flag = p.responsive if p.responsive is not None else bool(k["resp"])
    if k["fn"] == "gospel":
        call = (
            f'#gospel(type:"{k["label"]}", intro:true, leader:"{k["leader"]}", '
            f'people:"{k["people"]}", resp:{bool_(resp_flag)}, pageBk: {page_bk})['
        )
    else:
        call = (
            f'#reading(type: "{k["label"]}", intro: true, resp: {bool_(resp_flag)}, '
            f'leader:"{k["leader"]}", people:"{k["people"]}", pageBk:{page_bk})['
        )

    body = "\n\n".join(
        "\n".join(esc(l) for l in para.split("\n")) for para in p.paragraphs
    )
    return f"{call}\n{ref_markup(p.ref)}\n \n{VERSIONS['ESV']}\n{body}\n]\n"


def strip_extra_comments(src: str) -> str:
    """Remove user guide blocks, doc comments, block comments, and extra line comments."""
    cleaned = GUIDE_RE.sub("", src)
    cleaned = BLOCK_COMMENT_RE.sub("", cleaned)
    cleaned = DOC_COMMENT_RE.sub("", cleaned)
    cleaned = LINE_COMMENT_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_let_blocks(src: str) -> list[tuple[str | None, str]]:
    """
    Split `src` into ordered chunks `(defined_name_or_None, chunk_text)`.
    Top-level `#let <name>` definitions run until the next top-level `#let`
    or top-level `#set` / `#show` / `#import` / `#include` directive.
    """
    lines = src.splitlines(keepends=True)
    chunks: list[tuple[str | None, str]] = []
    cur_name: str | None = None
    cur_lines: list[str] = []

    def flush() -> None:
        if cur_lines:
            chunks.append((cur_name, "".join(cur_lines)))

    for line in lines:
        stripped = line.lstrip()
        is_top_directive = (
            not line.startswith((" ", "\t"))
            and re.match(r"^#(?:let|set|show|import|include)\b", stripped) is not None
        )
        if is_top_directive:
            flush()
            cur_lines = [line]
            m = re.match(r"^#let\s+([A-Za-z_][A-Za-z0-9_-]*)\b", stripped)
            cur_name = m.group(1) if m else None
        else:
            cur_lines.append(line)

    flush()
    return chunks


def prune_typst_library(lib_text: str, seed_body: str) -> str:
    """
    Strip comments/docs from `lib_text` and drop `#let` definitions that are
    neither used in `seed_body` nor transitively required by used definitions.
    """
    cleaned_lib = strip_extra_comments(lib_text)
    chunks = _extract_let_blocks(cleaned_lib)

    defs: dict[str, str] = {
        name: block for name, block in chunks if name is not None
    }
    if not defs:
        return cleaned_lib

    used_names: set[str] = set()
    queue: list[str] = [seed_body]

    for entry in ("reading", "gospel"):
        if entry in defs and entry not in used_names:
            used_names.add(entry)
            queue.append(defs[entry])

    while queue:
        text = queue.pop()
        for name, block in defs.items():
            if name in used_names:
                continue
            if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(name)}(?![A-Za-z0-9_-])", text):
                used_names.add(name)
                queue.append(block)

    pruned_chunks: list[str] = []
    for name, block in chunks:
        if name is not None and name not in used_names:
            continue
        pruned_chunks.append(block.strip("\n"))

    result = "\n\n".join(part for part in pruned_chunks if part.strip())
    return re.sub(r"\n{3,}", "\n\n", result).strip()


def build_document(
    passages: list[Passage], lib_name: str, lib_text: str, kind_override: str | None
) -> str:
    rendered_blocks: list[str] = []
    for i, p in enumerate(passages):
        kind = kind_override or classify(p.book)
        if kind is None:
            warn(
                f"{p.path.name}: unrecognised book {p.book!r}; using Old Testament "
                "(override with --type)"
            )
            kind = "ot"
        if p.version != "ESV":
            warn(
                f"{p.path.name}: version {p.version} - the library only recognises "
                "'English Standard Version', so the title line may render oddly"
            )
        rendered_blocks.append(
            f"// {p.ref}  [{KINDS[kind]['label']}]\n"
            + render_block(p, kind, last=(i == len(passages) - 1))
        )

    seed_body = PAGE_SETUP + "\n" + "\n".join(rendered_blocks)
    pruned_lib = prune_typst_library(lib_text, seed_body)

    out = [
        f"// Generated by bible_to_worship.py - service date {passages[0].date}",
        "// Sources: " + ", ".join(p.path.name for p in passages),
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


def parse_reference_lines(
    lines,
    source: str = "input",
    start_year: int | None = None,
    interactive_year: bool = False,
    default_responsive: bool = DEFAULTS["responsive"],
    default_format: str = DEFAULTS["output_format"],
):
    items, current_date, year, prev = [], None, start_year, None
    for n, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            parsed = parse_date(line)
            if parsed and parsed[0] == "full":
                current_date = parsed[1]
                year, month, day = map(int, current_date.split("-"))
                prev = (month, day)
            elif parsed:
                _, month, day = parsed
                if year is None:
                    if interactive_year and sys.stdin.isatty():
                        year = prompt_start_year(f"{source} (date {line!r})")
                    else:
                        raise ValueError(
                            f"date {line!r} has no year (use --year, or put the year in the file name)"
                        )
                if prev is not None and (month, day) < prev:
                    year += 1
                prev = (month, day)
                current_date = datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"{source}, line {n}: {exc}") from None
        if not parsed:
            items.append((current_date, line, default_responsive, default_format))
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
    default_responsive: bool = DEFAULTS["responsive"],
    default_format: str = DEFAULTS["output_format"],
):
    non_comment_lines = [
        ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")
    ]
    if not non_comment_lines:
        return []

    reader = csv.DictReader(io.StringIO("\n".join(non_comment_lines)), delimiter="\t")
    if not reader.fieldnames:
        raise ValueError(f"{source}: missing TSV header row")

    normalized_fields = {(fn or "").strip().lower(): fn for fn in reader.fieldnames}
    if "date" not in normalized_fields:
        raise ValueError(f"{source}: TSV file must include a 'date' column")

    available_reading_cols = [
        normalized_fields[col] for col in READING_COLUMNS if col in normalized_fields
    ]
    if not available_reading_cols:
        raise ValueError(
            f"{source}: TSV file must include at least one reading column "
            f"({', '.join(READING_COLUMNS)})"
        )

    items, year, prev = [], start_year, None
    for row_num, row in enumerate(reader, 2):
        raw_date = (row.get(normalized_fields["date"]) or "").strip()
        row_date = None
        if raw_date:
            try:
                parsed = parse_date(raw_date)
                if parsed is None:
                    raise ValueError(f"unrecognized date: {raw_date!r}")
                if parsed[0] == "full":
                    row_date = parsed[1]
                    y, m, d = map(int, row_date.split("-"))
                    year, prev = y, (m, d)
                else:
                    _, m, d = parsed
                    if year is None:
                        if interactive_year and sys.stdin.isatty():
                            year = prompt_start_year(f"{source} (date {raw_date!r})")
                        else:
                            raise ValueError(
                                f"date {raw_date!r} has no year (use --year, or put the year in the file name)"
                            )
                    if prev is not None and (m, d) < prev:
                        year += 1
                    prev = (m, d)
                    row_date = datetime(year, m, d).strftime("%Y-%m-%d")
            except ValueError as exc:
                raise ValueError(f"{source}, row {row_num}: {exc}") from None

        for col_name in available_reading_cols:
            cell = (row.get(col_name) or "").strip()
            if not cell:
                continue
            for part in re.split(r"\s*/\s*", cell):
                ref = part.strip()
                if ref:
                    items.append((row_date, ref, default_responsive, default_format))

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


def _normalize_item(entry, default_resp: bool, default_fmt: str):
    if isinstance(entry, tuple) and len(entry) == 4:
        return entry
    if isinstance(entry, tuple) and len(entry) == 2:
        d, r = entry
        return (d, r, default_resp, default_fmt)
    return (None, str(entry), default_resp, default_fmt)


def collect_references(args) -> list[tuple[str | None, str, bool, str]]:
    default_resp = bool(getattr(args, "responsive", DEFAULTS["responsive"]))
    default_fmt = getattr(args, "output_format", DEFAULTS["output_format"])

    items: list[tuple[str | None, str, bool, str]] = [
        _normalize_item(entry, default_resp, default_fmt)
        for entry in getattr(args, "_prompted_items", [])
    ]
    items += [(None, ref, default_resp, default_fmt) for ref in args.references]

    start_year = args.year
    if args.file and not getattr(args, "_file_already_loaded", False):
        if start_year is None:
            start_year = infer_year(args.file)
            if start_year:
                print(
                    f"Using {start_year} as the year of the first date "
                    "(from the file name; override with --year)."
                )
        text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
        before = len(items)
        if is_tsv_content(args.file, text):
            items += parse_reference_tsv(
                text,
                args.file,
                start_year,
                interactive_year=True,
                default_responsive=default_resp,
                default_format=default_fmt,
            )
        else:
            items += parse_reference_lines(
                text.splitlines(),
                args.file,
                start_year,
                interactive_year=True,
                default_responsive=default_resp,
                default_format=default_fmt,
            )
        print(f"Read {len(items) - before} references from {args.file}")
        print(
            f"First date: {items[0][0] if items else 'none'} "
            f"First reference: {items[0][1] if items else 'none'}"
        )
        print(
            f"Last date: {items[-1][0] if items else 'none'} "
            f"Last reference: {items[-1][1] if items else 'none'}"
        )
    if not items and not sys.stdin.isatty():
        stdin_text = sys.stdin.read()
        if is_tsv_content("stdin", stdin_text):
            items += parse_reference_tsv(
                stdin_text,
                "stdin",
                start_year,
                default_responsive=default_resp,
                default_format=default_fmt,
            )
        else:
            items += parse_reference_lines(
                stdin_text.splitlines(),
                "stdin",
                start_year,
                default_responsive=default_resp,
                default_format=default_fmt,
            )
    return items


def _ask_yes_no(prompt: str, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        raw = input(f"{prompt} [{hint}]: ").strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes", "true", "1"):
            return True
        if raw in ("n", "no", "false", "0"):
            return False
        print("Please enter 'y' or 'n' (or press Enter for default).")


def _ask_choice(prompt: str, options: list[tuple[str, str, object]], default_key: str):
    menu = " / ".join(f"[{k}] {label}" for k, label, _ in options)
    lookup: dict[str, object] = {}
    for k, label, val in options:
        lookup[k.lower()] = val
        lookup[label.lower()] = val
    while True:
        raw = input(f"{prompt} {menu} [{default_key}]: ").strip().lower()
        if not raw:
            raw = default_key.lower()
        if raw in lookup:
            return lookup[raw]
        print(f"Please choose one of: {', '.join(k for k, _, _ in options)}.")


def _parse_inline_modifiers(
    raw_line: str, default_responsive: bool, default_format: str
) -> tuple[str, bool | None, str | None]:
    """
    Allow optional inline suffix tokens on a typed reference, e.g.:
      'Psalm 110:1-4 r' -> ('Psalm 110:1-4', True, None)
      'Isaiah 7:10-14 s typst' -> ('Isaiah 7:10-14', False, 'typst')
    """
    tokens = raw_line.strip().split()
    if len(tokens) < 2:
        return raw_line.strip(), None, None

    resp_override: bool | None = None
    fmt_override: str | None = None
    consumed_tail = False

    tail_start = len(tokens)
    for i in range(len(tokens) - 1, 0, -1):
        tok = tokens[i].lower().strip(",|[]()")
        if tok in ("r", "resp", "responsive"):
            resp_override = True
            tail_start = i
            consumed_tail = True
        elif tok in ("std", "standard", "plain", "normal"):
            resp_override = False
            tail_start = i
            consumed_tail = True
        elif tok in ("1", "slides", "slide", "freeshow"):
            fmt_override = "slides"
            tail_start = i
            consumed_tail = True
        elif tok in ("2", "typ", "typst"):
            fmt_override = "typst"
            tail_start = i
            consumed_tail = True
        elif tok in ("3", "both"):
            fmt_override = "both"
            tail_start = i
            consumed_tail = True
        else:
            if consumed_tail:
                break
            return raw_line.strip(), None, None

    kept = tokens[:tail_start]
    cleaned = " ".join(kept).strip()
    return (cleaned or raw_line.strip()), resp_override, fmt_override


def _prompt_single_reading_options(
    ref_label: str,
    default_responsive: bool,
    default_format: str,
    last_format: str,
    preset_resp: bool | None = None,
    preset_fmt: str | None = None,
) -> tuple[bool, str, str]:
    """Return `(is_responsive, item_format, next_last_format)`."""
    resp_key = "2" if default_responsive else "1"
    if preset_resp is not None:
        is_resp = preset_resp
    else:
        is_resp = bool(
            _ask_choice(
                f"  Reading mode for '{ref_label}'",
                [("1", "Standard", False), ("2", "Responsive", True)],
                resp_key,
            )
        )

    fmt_default = preset_fmt or last_format or default_format
    fmt_key_map = {"slides": "1", "typst": "2", "both": "3"}
    if preset_fmt is not None:
        item_fmt = preset_fmt
    else:
        item_fmt = str(
            _ask_choice(
                f"  Output type for '{ref_label}'",
                [
                    ("1", "Slides (.show/.txt)", "slides"),
                    ("2", "Typst (.typ)", "typst"),
                    ("3", "Both", "both"),
                ],
                fmt_key_map.get(fmt_default, "3"),
            )
        )
    return is_resp, item_fmt, item_fmt


def _configure_file_readings_individually(
    raw_readings: list[tuple[str | None, str]],
    default_responsive: bool,
    default_format: str,
) -> list[tuple[str | None, str, bool, str]]:
    print("\n--- Configure File Readings Individually ---")
    configured: list[tuple[str | None, str, bool, str]] = []
    last_fmt = default_format
    for idx, (dt, ref) in enumerate(raw_readings, start=1):
        header = f"{dt} — {ref}" if dt else ref
        print(f"[{idx}/{len(raw_readings)}] {header}")
        is_resp, item_fmt, last_fmt = _prompt_single_reading_options(
            ref, default_responsive, default_format, last_fmt
        )
        configured.append((dt, ref, is_resp, item_fmt))
    print("--------------------------------------------")
    return configured


def prompt_user_setup(args) -> None:
    print("\n=== FreeShow + Typst Bible Setup ===")
    print("Press Enter to accept the default in brackets.\n")

    # 1. Input source (input type)
    print("--- 1. Input Source ---")
    src_choice = input(
        "Source: [1] Type references (default) or [2] Load TSV/text file [1/2]: "
    ).strip()
    is_single_set = src_choice != "2"

    # 2. Output type, reading mode & Typst reading type (asked right after input type)
    print("\n--- 2. Output Type & Reading Options ---")
    fmt_default_key = {"slides": "1", "typst": "2", "both": "3"}.get(
        args.output_format, "3"
    )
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

    resp_default_key = "2" if args.responsive else "1"
    default_resp = bool(
        _ask_choice(
            "Default reading format",
            [("1", "Standard", False), ("2", "Responsive", True)],
            resp_default_key,
        )
    )
    args.responsive = default_resp

    if default_fmt in ("typst", "both"):
        kind_choices = "/".join(sorted(KINDS))
        while True:
            kind_input = input(
                f"Typst reading type ({kind_choices}) [{args.kind or 'auto'}]: "
            ).strip().lower()
            if not kind_input or kind_input == "auto":
                args.kind = None
                break
            if kind_input in KINDS:
                args.kind = kind_input
                break
            print(f"Please enter 'auto' or one of: {kind_choices}.")

    per_reading_mode = _ask_choice(
        "Apply defaults automatically or customize each reading",
        [
            ("1", "Auto (same defaults for all)", False),
            ("2", "Per reading (set reading & output individually)", True),
        ],
        "1",
    )

    # 3. References & dates
    print("\n--- 3. References & Dates ---")
    configured_items: list[tuple[str | None, str, bool, str]] = []
    last_fmt = default_fmt

    if not is_single_set:
        while True:
            file_path = (
                input("Path to TSV or text file: ").strip().strip('"').strip("'")
            )
            if file_path and Path(file_path).expanduser().is_file():
                args.file = file_path
                break
            print("File not found. Please enter a valid path.")

        inferred = args.year or infer_year(args.file)
        yr_hint = str(inferred) if inferred else "prompt if needed"
        year_input = input(f"Starting year for yearless dates [{yr_hint}]: ").strip()
        if year_input:
            if not re.fullmatch(r"(?:19|20)\d{2}", year_input):
                raise ValueError("Starting year must be a 4-digit year (e.g. 2026).")
            args.year = int(year_input)

        args.include_optional = _ask_yes_no(
            "Include optional parenthetical verses (e.g. Luke 3:1-14 (15-20))",
            default=args.include_optional,
        )

        if per_reading_mode:
            start_yr = args.year or infer_year(args.file)
            if start_yr and args.year is None:
                print(
                    f"Using {start_yr} as the year of the first date "
                    "(from the file name; override with --year)."
                )
            text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
            if is_tsv_content(args.file, text):
                parsed_file = parse_reference_tsv(
                    text,
                    args.file,
                    start_yr,
                    interactive_year=True,
                    default_responsive=default_resp,
                    default_format=default_fmt,
                )
            else:
                parsed_file = parse_reference_lines(
                    text.splitlines(),
                    args.file,
                    start_yr,
                    interactive_year=True,
                    default_responsive=default_resp,
                    default_format=default_fmt,
                )
            print(f"Read {len(parsed_file)} references from {args.file}")
            configured_items = _configure_file_readings_individually(
                [(dt, ref) for dt, ref, _, _ in parsed_file],
                default_resp,
                default_fmt,
            )
            args._file_already_loaded = True
    else:
        date_input = input(
            "Service date (e.g. 2026-12-13 or 13-Dec) [undated]: "
        ).strip()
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

        if per_reading_mode:
            print(
                'Enter each reference (blank line when done); you will set reading & output right after each one.\n'
                'Optional shortcut on same line: append "r"/"std" and "slides"/"typst"/"both" (e.g. "Psalm 23 r typst").'
            )
        else:
            print('Enter Bible references one per line (e.g. "John 3:16-18"; blank line to finish):')

        while True:
            ref_line = input("  Reference: ").strip()
            if not ref_line:
                break
            if per_reading_mode:
                clean_ref_in, preset_r, preset_f = _parse_inline_modifiers(
                    ref_line, default_resp, default_fmt
                )
                is_resp, item_fmt, last_fmt = _prompt_single_reading_options(
                    clean_ref_in,
                    default_resp,
                    default_fmt,
                    last_fmt,
                    preset_resp=preset_r,
                    preset_fmt=preset_f,
                )
                configured_items.append((active_date, clean_ref_in, is_resp, item_fmt))
            else:
                configured_items.append((active_date, ref_line, default_resp, default_fmt))

    args._prompted_items = configured_items

    any_slides = default_fmt in ("slides", "both") or any(
        fmt in ("slides", "both") for _, _, _, fmt in configured_items
    )
    any_typst = default_fmt in ("typst", "both") or any(
        fmt in ("typst", "both") for _, _, _, fmt in configured_items
    )

    # 4. Slide layout
    if any_slides:
        print("\n--- 4. Slide Layout ---")
        mode_default = "2" if args.per_verse else "1"
        choice = input(
            f"Slide grouping: [1] Passage slides or [2] One verse per slide [{mode_default}]: "
        ).strip()
        if choice == "2":
            args.per_verse = True
        elif choice == "1":
            args.per_verse = False

        fs_input = input(f"Font size in pt [{args.font_size}]: ").strip()
        if fs_input:
            if not fs_input.isdigit() or int(fs_input) <= 0:
                raise ValueError("Font size must be a positive integer.")
            args.font_size = int(fs_input)

        cap_default = str(args.max_chars) if args.max_chars else "auto-fit to box"
        cap_input = input(f"Max characters per slide [{cap_default}]: ").strip().lower()
        if cap_input:
            if cap_input in ("auto", "auto-fit", "none"):
                args.max_chars = None
            elif cap_input.isdigit() and int(cap_input) > 0:
                args.max_chars = int(cap_input)
            else:
                raise ValueError("Max characters must be a positive integer or 'auto'.")

        args.verse_numbers = _ask_yes_no("Show verse numbers", default=args.verse_numbers)
        args.verse_per_line = _ask_yes_no(
            "Start each verse on a new line", default=args.verse_per_line
        )
        args.no_ref_line = _ask_yes_no(
            "Hide bottom reference label", default=args.no_ref_line
        )

    # 5. Typst & output files
    print("\n--- 5. Typst & Output Files ---")
    if any_typst:
        if _ask_yes_no("Customize Typst library or .typ output path", default=False):
            lib_input = input(
                f"Typst library path [{args.lib or 'auto'}]: "
            ).strip().strip('"').strip("'")
            if lib_input:
                args.lib = lib_input

            if is_single_set:
                typst_out_input = input(
                    f"Custom .typ output path [{args.typst_out or '<out>/<date>/<date>.typ'}]: "
                ).strip().strip('"').strip("'")
                if typst_out_input:
                    args.typst_out = typst_out_input

        args.compile = _ask_yes_no("Compile Typst files to PDF", default=args.compile)

    out_input = input(f"Output folder [{args.out}]: ").strip().strip('"').strip("'")
    if out_input:
        args.out = out_input

    args.overwrite = _ask_yes_no(
        "Overwrite existing files", default=args.overwrite
    )

    delay_input = input(f"Request delay in seconds [{args.delay}]: ").strip()
    if delay_input:
        try:
            delay_val = float(delay_input)
        except ValueError:
            raise ValueError("Delay must be a number (e.g. 2.0).") from None
        if delay_val < 0:
            raise ValueError("Delay cannot be negative.")
        args.delay = delay_val

    print("====================================\n")


# --------------------------------------------------------------------------- #
# Main workflow
# --------------------------------------------------------------------------- #
def main() -> None:
    p = argparse.ArgumentParser(
        description="Bible references -> FreeShow shows + text files + Typst documents (ESV via BibleGateway)"
    )
    p.add_argument("references", nargs="*", help='e.g. "John 3:16-18" "Psalm 23"')
    p.add_argument(
        "-f",
        "--file",
        help="TSV schedule file or text file with dates and Bible references (# for comments)",
    )
    p.add_argument(
        "-o",
        "--out",
        default=str(DEFAULTS["output_dir"]),
        help=f"output root folder (default: {DEFAULTS['output_dir']})",
    )
    p.add_argument(
        "--output-format",
        choices=OUTPUT_FORMATS,
        default=DEFAULTS["output_format"],
        help=f"default output format: slides, typst, or both (default: {DEFAULTS['output_format']})",
    )
    p.add_argument(
        "--responsive",
        action="store_true",
        default=DEFAULTS["responsive"],
        help="format readings as responsive readings by default",
    )
    p.add_argument(
        "--typst-out",
        default=DEFAULTS["typst_out"],
        help="custom output .typ path (only when all inputs share one service date or 'undated')",
    )
    p.add_argument(
        "--lib",
        default=DEFAULTS["lib_path"],
        help="path to the Typst library (default: worshipPlanning_v2.typ next to this script, else worshipPlanning.typ)",
    )
    p.add_argument(
        "--type",
        choices=sorted(KINDS),
        default=DEFAULTS["reading_type"],
        dest="kind",
        help="force the Typst reading type for every passage",
    )
    p.add_argument(
        "--compile",
        action="store_true",
        default=DEFAULTS["compile_pdf"],
        help="compile generated Typst files to PDF",
    )
    p.add_argument(
        "--font-size",
        type=int,
        default=DEFAULTS["font_size"],
        help=f"slide font size in pt (default: {DEFAULTS['font_size']})",
    )
    p.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULTS["max_chars"],
        help="optional max character cap per slide (default: auto-fit to visible box)",
    )
    p.add_argument(
        "--per-verse",
        action="store_true",
        default=DEFAULTS["per_verse"],
        help="create an individual slide for each verse",
    )
    p.add_argument(
        "--verse-numbers",
        action="store_true",
        default=DEFAULTS["verse_numbers"],
        help="include verse numbers (omitted by default)",
    )
    p.add_argument(
        "--verse-per-line",
        action="store_true",
        default=DEFAULTS["verse_per_line"],
        help="put each verse on its own line",
    )
    p.add_argument(
        "--no-ref-line",
        action="store_true",
        default=DEFAULTS["no_ref_line"],
        help="omit the reference label on each slide",
    )
    p.add_argument(
        "--year",
        type=int,
        default=DEFAULTS["year"],
        help="year of the FIRST date in the file, for dates like 28-Nov (default: taken from file name)",
    )
    p.add_argument(
        "--include-optional",
        action="store_true",
        default=DEFAULTS["include_optional"],
        help="include optional verses written in parentheses, e.g. Luke 3:1-14 (15-20)",
    )
    p.add_argument(
        "--delay",
        type=float,
        default=DEFAULTS["delay"],
        help=f"seconds to wait between requests (default: {DEFAULTS['delay']})",
    )
    p.add_argument(
        "--overwrite",
        action="store_true",
        default=DEFAULTS["overwrite"],
        help="regenerate existing .show and .txt files (default: skip them to resume)",
    )
    args = p.parse_args()

    try:
        if sys.stdin.isatty() and not args.file and not args.references:
            prompt_user_setup(args)
        items = collect_references(args)
        if not items:
            p.error("no references given")
        needs_typst = any(fmt in ("typst", "both") for _, _, _, fmt in items)
        lib_path = find_lib(args.lib) if needs_typst else None
        lib_text = lib_path.read_text(encoding="utf-8-sig") if lib_path else ""
    except (ValueError, OSError, FileNotFoundError) as exc:
        p.error(str(exc))

    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update(
        {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
    )

    failures: list[str] = []
    used_stems: set[str] = set()
    seq_counts: dict[str | None, int] = {}
    fetched = False
    passages_by_group: dict[str, list[Passage]] = defaultdict(list)

    for date, raw_ref, is_responsive, item_fmt in items:
        ref = clean_reference(raw_ref, args.include_optional)
        mode_tag = "responsive" if is_responsive else "standard"
        label = f"{date} {ref} [{mode_tag}, {item_fmt}]" if date else f"{ref} [{mode_tag}, {item_fmt}]"
        if ref != raw_ref:
            label += f"   [from: {raw_ref}]"

        group_key = date or "undated"
        group_dir = out / group_key
        group_dir.mkdir(parents=True, exist_ok=True)

        seq_counts[date] = seq_counts.get(date, 0) + 1
        seq_num = seq_counts[date]
        stem = "_".join(
            [date, f"{seq_num:02d}", slugify(ref)] if date else [slugify(ref)]
        )
        base, n = stem, 2
        while stem in used_stems:
            stem, n = f"{base}_{n}", n + 1
        used_stems.add(stem)

        show_path = group_dir / f"{stem}.show"
        text_path = group_dir / f"{stem}.txt"
        wants_slides = item_fmt in ("slides", "both")
        wants_typst = item_fmt in ("typst", "both")

        if wants_slides and show_path.exists() and text_path.exists() and not args.overwrite:
            print(f"- {label}: already exists, skipped")
            if wants_typst:
                try:
                    p_item = parse_passage_file(text_path)
                    p_item.date = group_key
                    p_item.seq = seq_num
                    p_item.responsive = is_responsive
                    passages_by_group[group_key].append(p_item)
                except Exception as exc:
                    warn(f"could not parse existing {text_path.name} for Typst: {exc}")
            continue

        if fetched:
            time.sleep(args.delay)
        fetched = True

        try:
            canonical, verses = fetch_passage(session, ref)
            shown_ref = ref if re.search(r"[,;]", ref) else canonical
            slides = build_slides(
                book_name(shown_ref),
                verses,
                args.verse_numbers,
                font_size=args.font_size,
                max_chars=args.max_chars,
                per_verse=args.per_verse,
                verse_per_line=args.verse_per_line,
            )
            title = f"{date} {shown_ref}" if date else shown_ref
            summary_parts: list[str] = []

            if wants_slides:
                show = build_show(title, slides, args)
                with open(show_path, "w", encoding="utf-8") as fh:
                    json.dump(show, fh, ensure_ascii=False, indent=2)

                text = build_text(title, slides, args.verse_per_line)
                text_path.write_text(text, encoding="utf-8")
                summary_parts.append(f"{len(slides)} slides")

            if wants_typst:
                p_item = passage_from_slides(
                    text_path,
                    group_key,
                    seq_num,
                    shown_ref,
                    slides,
                    args.verse_per_line,
                    responsive=is_responsive,
                )
                passages_by_group[group_key].append(p_item)
                summary_parts.append("typst")

            print(
                f"\u2713 {label}: {len(verses)} verses -> "
                f"{', '.join(summary_parts) or 'done'} ({group_key}/{stem})"
            )
        except Exception as exc:
            failures.append(label)
            print(f"\u2717 {label}: {exc}", file=sys.stderr)

    if args.typst_out and len(passages_by_group) > 1:
        p.error(
            "inputs span several dates/sets; drop --typst-out to write one <date>.typ per set"
        )

    for group_key, group_passages in passages_by_group.items():
        group_passages.sort(key=lambda item: (item.seq, item.path.name))
        group_dir = out / group_key
        group_dir.mkdir(parents=True, exist_ok=True)
        typ_target = (
            Path(args.typst_out).expanduser()
            if args.typst_out
            else group_dir / f"{group_key}.typ"
        )
        typ_target.parent.mkdir(parents=True, exist_ok=True)
        typ_target.write_text(
            build_document(group_passages, lib_path.name, lib_text, args.kind),
            encoding="utf-8",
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