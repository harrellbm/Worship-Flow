#!/usr/bin/env python3
"""
bible_to_freeshow.py

Takes Bible references (CLI arguments, TSV schedule, text file, stdin, or an
interactive prompt), pulls the ESV text from BibleGateway, and writes FreeShow
show files (.show) into <out>/<date>/ (or <out>/undated/).

Examples
--------
    python bible_to_freeshow.py "John 3:16-18" "Psalm 23" --out ./out
    python bible_to_freeshow.py --file schedule.tsv
    python bible_to_freeshow.py --file references.txt --responsive
    python bible_to_freeshow.py

Install dependencies:
    pip install requests beautifulsoup4
"""


from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup


# --------------------------------------------------------------------------- #
# Defaults
# --------------------------------------------------------------------------- #
DEFAULTS = {
    "output_dir": Path.home() / "Downloads",  # Root output folder
    "responsive": False,                      # True = alternating Pastor/People reading for everything
    "font_size": 120,                         # Slide font size in px (FreeShow's own unit, 1920x1080 canvas)
    "max_chars": None,                        # Optional max chars per slide or None (auto-fit to box)
    "per_verse": False,                       # True = one slide per verse; False = passage slides
    "verse_numbers": False,                   # True = include verse numbers
    "verse_per_line": False,                  # True = start each verse on a new line
    "no_ref_line": False,                     # True = hide bottom slide reference label
    "year": None,                             # Starting year for yearless dates or None (auto/prompt)
    "include_optional": False,                # True = include parenthetical optional verses from files
    "overwrite": False,                       # True = regenerate existing .show files
    "delay": 2.0,                             # Seconds between BibleGateway requests
}


# --------------------------------------------------------------------------- #
# Constants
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
STRIP_SELECTORS = (
    "div.footnotes, div.crossrefs, sup.footnote, sup.crossreference, "
    "sup.versenum, span.chapternum, h1, h2, h3, h4, a.full-chap-link, "
    ".passage-other-trans"
)
RESPONSIVE_LEADER_CODE = "pa"
RESPONSIVE_PEOPLE_CODE = "pe"
RESPONSIVE_SHOW_PREFIXES = {
    RESPONSIVE_LEADER_CODE: "\u2119:",
    RESPONSIVE_PEOPLE_CODE: "\u03a1eople:",
}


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
class RefItem:
    date: str | None
    ref: str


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


# --------------------------------------------------------------------------- #
# Fetching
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
# Slide building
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
# FreeShow output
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


def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]+", "_", text).strip("_-") or "passage"


# --------------------------------------------------------------------------- #
# Input: dates, text files, TSV
# --------------------------------------------------------------------------- #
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
            items.append(RefItem(current_date, line))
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
        fn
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

        for col_name in reading_cols:
            cell = (row.get(col_name) or "").strip()
            if not cell:
                continue
            if row_date is None:
                warn(f"{source}, row {row_num}: no date; its readings go to 'undated'")
            for part in re.split(r"\s*/\s*", cell):
                ref = part.strip()
                if ref:
                    items.append(RefItem(row_date, ref))
    return items


def infer_year(path: str) -> int | None:
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", Path(path).stem)
    return int(m.group(1)) if m else None


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def prompt_service_date(year: int | None) -> str | None:
    """Ask for the service date; blank means undated."""
    while True:
        raw = input("Service date (e.g. 2026-12-13 or 13-Dec) [undated]: ").strip()
        if not raw:
            print("  -> undated")
            return None
        try:
            parsed = parse_date(raw)
            if parsed is None:
                raise ValueError(f"could not parse date {raw!r} (try YYYY-MM-DD or 13-Dec)")
            if parsed[0] == "full":
                return parsed[1]
            _, month, day = parsed
            yr = year or prompt_start_year(f"date {raw!r}")
            return datetime(yr, month, day).strftime("%Y-%m-%d")
        except ValueError as exc:
            print(f"Invalid date: {exc}")


def collect_references(args) -> list[RefItem]:
    items = [RefItem(None, ref) for ref in args.references]
    start_year = args.year

    if args.file:
        if start_year is None:
            start_year = infer_year(args.file)
            if start_year:
                print(f"Using {start_year} as the year of the first date (override with --year).")
        text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
        if is_tsv_content(args.file, text):
            items += parse_reference_tsv(text, args.file, start_year, interactive_year=True)
        else:
            items += parse_reference_lines(
                text.splitlines(), args.file, start_year, interactive_year=True
            )
    elif not items and not sys.stdin.isatty():
        text = sys.stdin.read()
        if is_tsv_content("stdin", text):
            items += parse_reference_tsv(text, "stdin", start_year)
        else:
            items += parse_reference_lines(text.splitlines(), "stdin", start_year)
    elif not items:
        service_date = prompt_service_date(start_year)
        print("Enter each reference (blank line when done).")
        typed = []
        while line := input("  Reference: ").strip():
            typed.append(line)
        # Lead with the service date so a later "3-Jan" rolls over to the next year
        lines = ([service_date] if service_date else []) + typed
        items += parse_reference_lines(lines, "prompt", start_year, interactive_year=True)
    return items


def is_responsive_show(path: Path) -> bool | None:
    """Reading mode of an existing show, or None if it can't be read."""
    try:
        show = json.loads(path.read_text(encoding="utf-8"))
        first = next(iter(show["slides"].values()))
        value = first["items"][0]["lines"][0]["text"][0]["value"]
    except (OSError, ValueError, LookupError, StopIteration):
        return None
    return value.strip() in RESPONSIVE_SHOW_PREFIXES.values()


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Bible references -> FreeShow shows (ESV via BibleGateway)"
    )
    p.add_argument("references", nargs="*", help='e.g. "John 3:16-18" "Psalm 23"')
    p.add_argument("-f", "--file", help="TSV schedule or text file (# for comments)")
    p.add_argument("-o", "--out", default=str(DEFAULTS["output_dir"]),
                   help="output root folder (default: %(default)s)")
    p.add_argument(
        "--responsive", action="store_true", default=DEFAULTS["responsive"],
        help="format every reading as an alternating Pastor/People responsive reading",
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
        help="put each verse on its own line",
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
        help="regenerate existing .show files (default: skip them to resume)",
    )
    return p


def main() -> None:
    p = build_arg_parser()
    args = p.parse_args()
    if args.font_size <= 0:
        p.error("--font-size must be a positive number")

    try:
        items = collect_references(args)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        sys.exit(130)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    if not items:
        p.error("no references given")

    out = Path(args.out).expanduser()
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})

    failures: list[str] = []
    used_stems: set[str] = set()
    seq_counts: dict[str | None, int] = {}
    fetched = False

    for item in items:
        date = item.date
        ref = clean_reference(item.ref, args.include_optional)
        label = f"{date} {ref}" if date else ref
        group_dir = out / (date or "undated")

        seq_counts[date] = seq_counts.get(date, 0) + 1
        stem = "_".join([date, f"{seq_counts[date]:02d}", slugify(ref)] if date else [slugify(ref)])
        base, n = stem, 2
        while stem in used_stems:
            stem, n = f"{base}_{n}", n + 1
        used_stems.add(stem)
        show_path = group_dir / f"{stem}.show"

        # Resume: keep existing shows unless they were made in the other reading mode
        if (not args.overwrite and show_path.exists()
                and is_responsive_show(show_path) == args.responsive):
            print(f"- {label}: already exists, skipped")
            continue

        if fetched:
            time.sleep(args.delay)
        fetched = True

        try:
            canonical, pieces = fetch_passage(session, ref)
            shown_ref = display_ref(ref if re.search(r"[,;]", ref) else canonical)
            title = f"{date} {shown_ref}" if date else shown_ref
            verses = verses_from_pieces(pieces)
            slides = build_slides(
                book_name(shown_ref),
                verses,
                args.verse_numbers,
                font_size=args.font_size,
                max_chars=args.max_chars,
                per_verse=args.per_verse,
                verse_per_line=args.verse_per_line,
                responsive=args.responsive,
            )
            show = build_show(title, slides, args, responsive=args.responsive)
            group_dir.mkdir(parents=True, exist_ok=True)
            with open(show_path, "w", encoding="utf-8") as fh:
                json.dump(show, fh, ensure_ascii=False, indent=2)
            print(f"\u2713 {label}: {len(verses)} verses -> {len(slides)} slides ({show_path})")
        except Exception as exc:
            failures.append(label)
            print(f"\u2717 {label}: {exc}", file=sys.stderr)

    print(f"\nDone. Output in {out.resolve()}")
    if failures:
        print("Failed: " + "; ".join(failures), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()