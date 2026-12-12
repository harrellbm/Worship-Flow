#!/usr/bin/env python3
"""
bible_to_freeshow.py

Takes Bible references, pulls the ESV text from BibleGateway, and writes:
  * one FreeShow show (.show, JSON) per reference
  * one plain text (.txt) file per reference

Examples
--------
    python bible_to_freeshow.py --file yaag_2026_2027.tsv --out ./services
    python bible_to_freeshow.py --file references.txt --out ./services
    python bible_to_freeshow.py "John 3:16-18" "Psalm 23"      (undated)
    python bible_to_freeshow.py "John 3:16-18" --per-verse
    python bible_to_freeshow.py "Romans 8:28-39" --max-chars 220 --font-size 120
    python bible_to_freeshow.py                                 (interactive prompts)

TSV file format
---------------
Expected columns include:
    date | day of week | season | color | service | psalm | old testament reading | new testament reading | gospel

Each non-empty reading cell is processed in order (psalm, old testament
reading, new testament reading, gospel). Slash-separated options (e.g.
"Mark 11:1-10 / Mark 13:24-37") are split into separate references.

Text file format (also supported)
---------------------------------
A date line starts each set of references; every reference goes on its own
line. Blank lines and lines starting with # are ignored.

    28-Nov                          <- no year: taken from the file name
    Psalm 25:1-10 (6)               (yaag_2027.txt -> 2027) or --year; the year
    Jeremiah 33:14-16               rolls over by itself after December
    Luke 21:25-36

    2-Jan
    Psalm 119:97-104 (99)
    Luke 2:40-52

Full dates also work: 2026-12-13, 12/13/2026, 11-29-2026, "December 13, 2026", ...

Lectionary notation is cleaned up before searching:
  * "(6)" after a psalm is a refrain verse and is dropped
  * other (parenthesized) verses are optional: dropped by default, kept with
    --include-optional   e.g. "Luke 3:1-14 (15-20)" -> "Luke 3:1-14"
  * half verses ("10a", "31b") become whole verses; "Philemon 1-21:" is fixed

Output files are named  YYYY-MM-DD_NN_Reference  (NN = order within that date).
Existing files are skipped, so an interrupted run can simply be started again.

Install dependencies:
    pip install requests beautifulsoup4

Notes
-----
* Do not combine references from different books on one line.
* The ESV is copyrighted by Crossway. The required notice is added to every
  output file. Check Crossway's permissions page for your usage (limits apply).
"""

import argparse
import csv
import io
import json
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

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

READING_COLUMNS = (
    "psalm",
    "old testament reading",
    "new testament reading",
    "gospel",
)

# Elements inside the passage container that are not scripture text.
STRIP_SELECTORS = (
    "div.footnotes, div.crossrefs, sup.footnote, sup.crossreference, "
    "sup.versenum, span.chapternum, h1, h2, h3, h4, a.full-chap-link, "
    ".passage-other-trans"
)

SUPERSCRIPT = str.maketrans("0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")

# Progressively finer places to break a verse that is too long for one slide.
SPLITTERS = (
    r"(?:(?<=[.!?])|(?<=[.!?][\u201d\u2019]))\s+",  # sentence ends
    r"(?<=[;:])\s+",
    r"(?<=,)\s+",
    r"\s+",
)


# --------------------------------------------------------------------------- #
# Fetching / parsing
# --------------------------------------------------------------------------- #
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def verse_key(span):
    """Return (chapter, verse) from a class like 'text John-3-16', else None."""
    for cls in span.get("class", []):
        m = re.match(r"^[\w-]+?-(\d+)-(\d+)$", cls)
        if m and cls != "text":
            return int(m.group(1)), int(m.group(2))
    return None


def fetch_passage(session, reference):
    """Return (canonical_reference, [(chapter, verse, text), ...])."""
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

    verses = {}
    for container in containers:  # one per passage when a query has several ranges
        for el in container.select(STRIP_SELECTORS):
            el.extract()
        for br in container.find_all("br"):
            br.replace_with(" ")
        for el in container.select(".small-caps"):  # LORD in the ESV
            el.replace_with(el.get_text().upper())

        local = {}
        for span in container.select("span.text"):
            key = verse_key(span)
            if key is None:
                continue
            text = clean(span.get_text())
            if text:
                local.setdefault(key, []).append(text)
        for key, parts in local.items():
            verses.setdefault(key, parts)  # skip verses already seen (overlapping ranges)

    if not verses:
        raise ValueError("passage page contained no verses")

    return canonical, [(ch, v, " ".join(parts)) for (ch, v), parts in verses.items()]


# --------------------------------------------------------------------------- #
# Slide building
# --------------------------------------------------------------------------- #
def split_text(text, limit, level=0):
    """Split text into pieces <= limit chars, preferring natural break points."""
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


def book_name(reference):
    m = re.match(r"^((?:[123]\s)?[A-Za-z][A-Za-z\s]*?)\s+\d", reference)
    return m.group(1) if m else reference


def format_reference(book, verse_keys):
    """[(3,16),(3,17),(4,1)] -> 'John 3:16\u201317; 4:1'"""
    by_chapter = {}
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


def build_slides(book, verses, max_chars, show_numbers, per_verse=False):
    """Pack verses into slides. Returns [{'label': str, 'segments': [...]}]."""
    if per_verse:
        slides = []
        for ch, v, text in verses:
            num = str(v) if show_numbers else None
            reserve = len(num) + 1 if num else 0
            pieces = split_text(text, max(max_chars - reserve, 20))
            for i, piece in enumerate(pieces):
                seg = (ch, v, num if i == 0 else None, piece)
                slides.append(
                    {"label": format_reference(book, [(ch, v)]), "segments": [seg]}
                )
        return slides

    segments = []  # (chapter, verse, number_or_None, text)
    for ch, v, text in verses:
        num = str(v) if show_numbers else None
        reserve = len(num) + 1 if num else 0
        for i, piece in enumerate(split_text(text, max(max_chars - reserve, 20))):
            segments.append((ch, v, num if i == 0 else None, piece))

    chunks, cur, size = [], [], 0
    for seg in segments:
        seg_len = len(seg[3]) + (len(seg[2]) + 1 if seg[2] else 0) + 1
        if cur and size + seg_len > max_chars:
            chunks.append(cur)
            cur, size = [], 0
        cur.append(seg)
        size += seg_len
    if cur:
        chunks.append(cur)

    return [
        {"label": format_reference(book, [(s[0], s[1]) for s in c]), "segments": c}
        for c in chunks
    ]


# --------------------------------------------------------------------------- #
# FreeShow output
# --------------------------------------------------------------------------- #
def new_id():
    return uuid.uuid4().hex[:11]


def make_lines(segments, font_size, verse_per_line):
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


def build_show(name, slides, args):
    now = int(time.time() * 1000)
    slide_defs, layout_slides = {}, []
    ref_font_size = round(args.font_size * 0.6)

    for s in slides:
        items = [
            {
                "type": "text",
                "lines": make_lines(s["segments"], args.font_size, args.verse_per_line),
                "style": "top:70px;left:100px;height:790px;width:1720px;",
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


# --------------------------------------------------------------------------- #
# Plain text output
# --------------------------------------------------------------------------- #
def build_text(name, slides, show_numbers, verse_per_line):
    blocks = []
    for s in slides:
        pieces = []
        for _, _, num, text in s["segments"]:
            pieces.append(f"{num.translate(SUPERSCRIPT)} {text}" if num else text)
        blocks.append(("\n" if verse_per_line else " ").join(pieces))
    body = "\n\n".join(blocks)
    return f"{name} ({VERSION})\n\n{body}\n\n{ESV_COPYRIGHT}\n"


# --------------------------------------------------------------------------- #
# CLI & interactive prompts
# --------------------------------------------------------------------------- #
def slugify(text):
    return re.sub(r"[^A-Za-z0-9-]+", "_", text).strip("_-") or "passage"


# ---- dates ----------------------------------------------------------------
MONTHS = {}
for _i, _name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"), 1):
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


def parse_date(line):
    """Classify a line.

    Returns ('full', 'YYYY-MM-DD'), ('partial', month, day) for dates without a
    year (e.g. '28-Nov'), or None if the line is not a date. Raises ValueError
    for lines that look like a date but can't be read.
    """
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


def prompt_start_year(context_label):
    """Ask the user for a starting 4-digit year when partial dates lack one."""
    while True:
        raw = input(
            f"No year found for {context_label}. Enter the starting year (e.g. {datetime.now().year}): "
        ).strip()
        if re.fullmatch(r"(?:19|20)\d{2}", raw):
            return int(raw)
        print("Please enter a valid 4-digit year (e.g. 2026).")


def parse_reference_lines(lines, source="input", start_year=None, interactive_year=False):
    """Parse lines into [(date_or_None, reference), ...].

    A date line starts a new set; following lines are its references. Dates
    without a year start in start_year and roll over to the next year whenever
    the dates wrap past December (e.g. 26-Dec followed by 2-Jan).
    """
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
            items.append((current_date, line))
    return items


def is_tsv_content(path, text):
    """Return True if the file is a TSV reading schedule."""
    if Path(path).suffix.lower() == ".tsv":
        return True
    first_line = next((ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")), "")
    if "\t" not in first_line:
        return False
    headers = {h.strip().lower() for h in first_line.split("\t")}
    return "date" in headers and any(col in headers for col in READING_COLUMNS)


def parse_reference_tsv(text, source="input", start_year=None, interactive_year=False):
    """Parse a TSV schedule into [(iso_date_or_None, reference), ...]."""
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
                    items.append((row_date, ref))

    return items


def prompt_user_setup(args):
    """Walk the user through required and optional inputs interactively."""
    print("\n=== FreeShow Bible Slide Setup ===")

    # 1. Slide granularity: passage chunks vs. individual verses
    if not args.per_verse:
        choice = input(
            "Slide mode: [1] Passage slides (default) or [2] Individual verse per slide? [1/2]: "
        ).strip()
        if choice == "2":
            args.per_verse = True
            if args.max_chars == 180:
                args.max_chars = 10000

    # 2. References source: file or direct entry
    if not args.file and not args.references:
        src_choice = input(
            "Reference source: [1] Type references now or [2] Load from a TSV/text file? [1/2]: "
        ).strip()
        if src_choice == "2":
            while True:
                file_path = input("Enter path to TSV or text file: ").strip().strip('"').strip("'")
                if file_path and Path(file_path).is_file():
                    args.file = file_path
                    break
                print("File not found. Please enter a valid file path.")
        else:
            date_input = input(
                "Optional service/set date (e.g. 2026-12-13 or 13-Dec, or press Enter for undated): "
            ).strip()
            active_date = None
            if date_input:
                parsed_d = parse_date(date_input)
                if parsed_d is None:
                    raise ValueError(f"Could not parse date {date_input!r} (try YYYY-MM-DD or 13-Dec).")
                if parsed_d[0] == "full":
                    active_date = parsed_d[1]
                else:
                    _, month, day = parsed_d
                    yr = args.year or prompt_start_year(f"date {date_input!r}")
                    active_date = datetime(yr, month, day).strftime("%Y-%m-%d")

            print("Enter Bible references one per line (blank line when finished):")
            entered = []
            while True:
                ref_line = input("  Reference: ").strip()
                if not ref_line:
                    break
                entered.append((active_date, ref_line))
            args._prompted_items = entered

    # 3. Output folder & font size confirmation
    out_input = input(f"Output folder [{args.out}]: ").strip().strip('"').strip("'")
    if out_input:
        args.out = out_input

    fs_input = input(f"Font size in pt [{args.font_size}]: ").strip()
    if fs_input:
        if not fs_input.isdigit() or int(fs_input) <= 0:
            raise ValueError("Font size must be a positive integer.")
        args.font_size = int(fs_input)

    print("==================================\n")


# ---- reference cleanup (lectionary notation) -------------------------------
BOOK_REST = re.compile(r"^((?:[1-3]\s)?[A-Za-z][A-Za-z\s]*?)\s+(\d.*)$")
PAREN = re.compile(r"\(([^)]*)\)")
TOKEN_FIRST = re.compile(r"^(\d+):(\d+)(?:-(\d+))?$")
TOKEN_NEXT = re.compile(r"^(\d+)(?:-(\d+))?$")


def _antiphon_start(book, rest, groups):
    """Start index of a psalm's trailing refrain marker like '(6)', else None.

    Psalm refrains are not part of the reading. A single trailing group that
    continues straight on from the base range, e.g. 'Psalm 66:1-7 (8-9)', is
    optional verses instead.
    """
    if book.lower() not in ("psalm", "psalms") or not groups:
        return None
    last = groups[-1]
    if rest[last.end():].strip():
        return None
    prefix = rest[:last.start()]
    if len(groups) > 1 or ":" not in prefix:
        return last.start()
    first = re.match(r"\d+", last.group(1).strip())
    if first and int(first.group()) == int(re.findall(r"\d+", prefix)[-1]) + 1:
        return None
    return last.start()


def _merge_ranges(tokens):
    """['3:1-14', '15-20'] -> '3:1-20'; None unless simple same-chapter ranges."""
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


def clean_reference(ref, include_optional=False):
    """Turn lectionary notation into a reference BibleGateway understands.

    * "(6)" after a psalm            -> dropped (refrain verse)
    * "(15-20)", "(1-14) 15-20"      -> optional verses: dropped, or kept as
                                        plain verses when include_optional
    * "31b", "10a"                   -> "31", "10" (BibleGateway has no half verses)
    * "1-3a, 11-15", "12:1-6 12-20"  -> "1-3, 11-15", "12:1-6, 12-20"
    * "18:1-5 19:9-18"               -> "18:1-5; 19:9-18"
    * trailing ":" (e.g. "Philemon 1-21:") removed
    """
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
    rest = re.sub(r"(?<=\d)[a-d](?![A-Za-z])", "", rest)   # 31b -> 31
    rest = re.sub(r"\s*-+\s*", "-", rest)                   # 5:20 - 6:10 or 52:13--53:12 -> 5:20-6:10
    rest = re.sub(r"(\d+):\s+(?=\d+:)", "", rest)           # dangling "18: " before "19:9"
    rest = re.sub(r":\s+", ":", rest)                        # "2: 15-20" -> "2:15-20"
    tokens = [t for t in re.split(r"[,;\s]+", rest.strip(" :;,")) if t]
    if not tokens:
        return book

    groups = []
    for tok in tokens:
        if ":" in tok or not groups:
            groups.append([tok])
        else:
            groups[-1].append(tok)
    parts = [_merge_ranges(g) or ", ".join(g) for g in groups]
    return f"{book} " + "; ".join(parts)


def infer_year(path):
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", Path(path).stem)
    return int(m.group(1)) if m else None


def collect_references(args):
    items = list(getattr(args, "_prompted_items", []))
    items += [(None, ref) for ref in args.references]
    start_year = args.year
    if args.file:
        if start_year is None:
            start_year = infer_year(args.file)
            if start_year:
                print(f"Using {start_year} as the year of the first date (from the file name; override with --year).")
        text = Path(args.file).read_text(encoding="utf-8-sig")
        before = len(items)
        if is_tsv_content(args.file, text):
            items += parse_reference_tsv(
                text, args.file, start_year, interactive_year=True
            )
        else:
            items += parse_reference_lines(
                text.splitlines(), args.file, start_year, interactive_year=True
            )
        print(f"Read {len(items) - before} references from {args.file}")
        print(f"First date: {items[0][0] if items else 'none'} First reference: {items[0][1] if items else 'none'}")
        print(f"Last date: {items[-1][0] if items else 'none'} Last reference: {items[-1][1] if items else 'none'}")
    if not items and not sys.stdin.isatty():
        stdin_text = sys.stdin.read()
        if is_tsv_content("stdin", stdin_text):
            items += parse_reference_tsv(stdin_text, "stdin", start_year)
        else:
            items += parse_reference_lines(stdin_text.splitlines(), "stdin", start_year)
    return items


def main():
    p = argparse.ArgumentParser(description="Bible references -> FreeShow shows + text files (ESV via BibleGateway)")
    p.add_argument("references", nargs="*", help='e.g. "John 3:16-18" "Psalm 23"')
    p.add_argument("-f", "--file", help="TSV schedule file or text file with dates and Bible references (# for comments)")
    p.add_argument("-o", "--out", default="output", help="output folder (default: ./output)")
    p.add_argument("--max-chars", type=int, default=180, help="approx. max characters per slide (default 180)")
    p.add_argument("--font-size", type=int, default=120, help="slide font size in pt (default 120)")
    p.add_argument("--per-verse", action="store_true", help="create an individual slide for each verse")
    p.add_argument("--verse-numbers", action="store_true", help="include verse numbers (omitted by default)")
    p.add_argument("--verse-per-line", action="store_true", help="put each verse on its own line")
    p.add_argument("--no-ref-line", action="store_true", help="omit the reference label on each slide")
    p.add_argument("--delay", type=float, default=2.0, help="seconds to wait between requests (default 2)")
    p.add_argument("--year", type=int, help="year of the FIRST date in the file, for dates like 28-Nov "
                   "(default: taken from the file name, e.g. yaag_2027.tsv)")
    p.add_argument("--include-optional", action="store_true",
                   help="include optional verses written in parentheses, e.g. Luke 3:1-14 (15-20)")
    p.add_argument("--overwrite", action="store_true",
                   help="regenerate files that already exist (default: skip them, so a re-run resumes)")
    args = p.parse_args()

    try:
        if sys.stdin.isatty() and not args.file and not args.references:
            prompt_user_setup(args)
        items = collect_references(args)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    if not items:
        p.error("no references given")

    out = Path(args.out)
    show_dir, text_dir = out / "freeshow", out / "text"
    show_dir.mkdir(parents=True, exist_ok=True)
    text_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})

    failures, used_stems, seq, fetched = [], set(), {}, False
    for date, raw_ref in items:
        ref = clean_reference(raw_ref, args.include_optional)
        label = f"{date} {ref}" if date else ref
        if ref != raw_ref:
            label += f"   [from: {raw_ref}]"

        # Date, then the reading's position within that date (keeps service order), then the reference.
        seq[date] = seq.get(date, 0) + 1
        stem = "_".join([date, f"{seq[date]:02d}", slugify(ref)] if date else [slugify(ref)])
        base, n = stem, 2
        while stem in used_stems:  # same passage listed twice
            stem, n = f"{base}_{n}", n + 1
        used_stems.add(stem)

        show_path, text_path = show_dir / f"{stem}.show", text_dir / f"{stem}.txt"
        if show_path.exists() and text_path.exists() and not args.overwrite:
            print(f"- {label}: already exists, skipped")
            continue

        if fetched:
            time.sleep(args.delay)
        fetched = True
        try:
            canonical, verses = fetch_passage(session, ref)
            # Use our own cleaned text for multi-range references; BibleGateway's
            # display form for those can be awkward.
            shown_ref = ref if re.search(r"[,;]", ref) else canonical
            slides = build_slides(
                book_name(shown_ref),
                verses,
                args.max_chars,
                args.verse_numbers,
                per_verse=args.per_verse,
            )
            title = f"{date} {shown_ref}" if date else shown_ref

            show = build_show(title, slides, args)
            with open(show_path, "w", encoding="utf-8") as fh:
                json.dump(show, fh, ensure_ascii=False, indent=2)

            text = build_text(title, slides, args.verse_numbers, args.verse_per_line)
            text_path.write_text(text, encoding="utf-8")

            print(f"\u2713 {label}: {len(verses)} verses -> {len(slides)} slides ({stem})")
        except Exception as exc:  # keep going if one reference fails
            failures.append(label)
            print(f"\u2717 {label}: {exc}", file=sys.stderr)

    print(f"\nDone. Output in {out.resolve()}")
    if failures:
        print("Failed: " + "; ".join(failures), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()