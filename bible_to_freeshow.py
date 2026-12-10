#!/usr/bin/env python3
"""
bible_to_freeshow.py

Takes Bible references, pulls the ESV text from BibleGateway, and writes:
  * one FreeShow show (.show, JSON) per reference
  * one plain text (.txt) file per reference

Examples
--------
    python bible_to_freeshow.py "John 3:16-18" "Psalm 23" "1 Corinthians 13:4-7"
    python bible_to_freeshow.py --file references.txt --out ./sermon
    python bible_to_freeshow.py "Romans 8:28-39" --max-chars 220 --font-size 64

Install dependencies:
    pip install requests beautifulsoup4

Notes
-----
* One reference per argument / per line in the file. Do not combine references
  from different books in a single argument (use two arguments instead).
* The ESV is copyrighted by Crossway. The required notice is added to every
  output file. Check Crossway's permissions page for your usage (limits apply).
"""

import argparse
import json
import re
import sys
import time
import uuid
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

    container = soup.select_one("div.passage-text")
    if container is None:
        raise ValueError("no passage found (check the spelling of the reference)")

    canonical = reference
    for sel in (".passage-display-bcv", ".dropdown-display-text"):
        el = soup.select_one(sel)
        if el and clean(el.get_text()):
            canonical = clean(el.get_text())
            break

    for el in container.select(STRIP_SELECTORS):
        el.extract()
    for br in container.find_all("br"):
        br.replace_with(" ")
    for el in container.select(".small-caps"):  # LORD in the ESV
        el.replace_with(el.get_text().upper())

    verses = {}
    for span in container.select("span.text"):
        key = verse_key(span)
        if key is None:
            continue
        text = clean(span.get_text())
        if text:
            verses.setdefault(key, []).append(text)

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


def build_slides(book, verses, max_chars, show_numbers):
    """Pack verses into slides. Returns [{'label': str, 'segments': [...]}]."""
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
    num_style = f"font-size:{round(font_size * 0.55)}px;vertical-align:super;"
    txt_style = f"font-size:{font_size}px;"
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
                                    "style": f"font-size:{round(args.font_size * 0.6)}px;",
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
        "category": None,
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
# CLI
# --------------------------------------------------------------------------- #
def slugify(text):
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_") or "passage"


def collect_references(args):
    refs = list(args.references)
    if args.file:
        for line in Path(args.file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                refs.append(line)
    if not refs:
        if sys.stdin.isatty():
            print("Enter references, one per line. Blank line to finish.")
        for line in sys.stdin:
            line = line.strip()
            if not line:
                break
            refs.append(line)
    return refs


def main():
    p = argparse.ArgumentParser(description="Bible references -> FreeShow shows + text files (ESV via BibleGateway)")
    p.add_argument("references", nargs="*", help='e.g. "John 3:16-18" "Psalm 23"')
    p.add_argument("-f", "--file", help="text file with one reference per line (# for comments)")
    p.add_argument("-o", "--out", default="output", help="output folder (default: ./output)")
    p.add_argument("--max-chars", type=int, default=180, help="approx. max characters per slide (default 180)")
    p.add_argument("--font-size", type=int, default=72, help="slide font size in px (default 72)")
    p.add_argument("--no-verse-numbers", action="store_true", help="omit verse numbers")
    p.add_argument("--verse-per-line", action="store_true", help="put each verse on its own line")
    p.add_argument("--no-ref-line", action="store_true", help="omit the reference label on each slide")
    p.add_argument("--delay", type=float, default=2.0, help="seconds to wait between requests (default 2)")
    args = p.parse_args()

    refs = collect_references(args)
    if not refs:
        p.error("no references given")

    out = Path(args.out)
    show_dir, text_dir = out / "freeshow", out / "text"
    show_dir.mkdir(parents=True, exist_ok=True)
    text_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})

    failures = []
    for i, ref in enumerate(refs):
        if i:
            time.sleep(args.delay)
        try:
            canonical, verses = fetch_passage(session, ref)
            slides = build_slides(
                book_name(canonical), verses, args.max_chars, not args.no_verse_numbers
            )
            stem = slugify(canonical)

            show = build_show(canonical, slides, args)
            with open(show_dir / f"{stem}.show", "w", encoding="utf-8") as fh:
                json.dump(show, fh, ensure_ascii=False, indent=2)

            text = build_text(canonical, slides, not args.no_verse_numbers, args.verse_per_line)
            (text_dir / f"{stem}.txt").write_text(text, encoding="utf-8")

            print(f"\u2713 {canonical}: {len(verses)} verses -> {len(slides)} slides")
        except Exception as exc:  # keep going if one reference fails
            failures.append(ref)
            print(f"\u2717 {ref}: {exc}", file=sys.stderr)

    print(f"\nDone. Output in {out.resolve()}")
    if failures:
        print("Failed: " + "; ".join(failures), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()