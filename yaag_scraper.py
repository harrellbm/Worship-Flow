#!/usr/bin/env python3
"""
Scrape the Lutheran lectionary (YAAG.org) for a given year and write each
date and service/festival title followed by its verse references to a plain
text file.

Usage:
    python yaag_scraper.py 2026
    python yaag_scraper.py 2026 -o my_readings.txt

Requires:
    pip install requests beautifulsoup4
"""

import argparse
import re
import sys

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://yaag.org/"

# Column order on the site's table:
# 0 SEASON | 1 DATE | 2 SUNDAY/FESTIVAL | 3 PSALM | 4 1st READING | 5 2nd READING | 6 GOSPEL
DATE_COL = 1
FESTIVAL_COL = 2
READING_COLS = (3, 4, 5, 6)


def fetch_html(year: int) -> str:
    params = {"myYear": year, "series": "", "minor": ""}
    headers = {"User-Agent": "Mozilla/5.0 (compatible; yaag-scraper/1.0)"}
    resp = requests.get(BASE_URL, params=params, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.text


def fix_stray_parens(text: str) -> str:
    """
    Repair references where a comma between two parts of a split reference shows
    up as an extra ')', e.g. 'Luke 3:1-14 ) 15-20' -> 'Luke 3:1-14, 15-20' and
    '2 Corinthians 3:12-13 (14-18)) 4:1-6' -> '2 Corinthians 3:12-13 (14-18), 4:1-6'.

    Only touches text with more ')' than '(' so legitimate optional-verse
    parentheses such as 'Luke 2:(1-14) 15-20' are left alone.
    """
    while text.count(")") > text.count("("):
        # Find the last occurrence of a ')' followed by whitespace and a digit, which
        matches = list(re.finditer(r"\s*\)\s+(?=\d)", text))
        if not matches:
            break
        m = matches[-1]
        # Replace the last match with a comma, leaving the rest of the text unchanged.
        text = text[: m.start()] + ", " + text[m.end() :]
    return text


def clean(text: str) -> str:
    """Normalize whitespace/punctuation and drop trailing footnote markers like 'b)'."""
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+[a-z]\)$", "", text)  # footnote markers, e.g. 'Psalm 111 (9a) b)'
    text = re.sub(r"\s+,", ",", text)  # 'Luke 3:1-14 , 15-20' -> 'Luke 3:1-14, 15-20'
    text = fix_stray_parens(text)
    return text


def cell_lines(cell) -> list[str]:
    """
    Return the non-empty text lines in a cell.

    Only <br> tags start a new line. Text split across inline tags (<i>, <span>,
    <font>, ...) is kept together so a reference is never broken apart.
    """
    for br in cell.find_all("br"):
        br.replace_with("\n")
    raw = cell.get_text("")
    return [c for c in (clean(line) for line in raw.splitlines()) if c]


def format_heading(date: str, title: str) -> str:
    """Combine date and service/festival title cleanly."""
    if date and title:
        return f"{date} - {title}"
    return date or title


def parse_readings(html: str) -> list[tuple[str, list[str]]]:
    """Return a list of (date_and_title, [verse references]) in page order."""
    soup = BeautifulSoup(html, "html.parser")

    groups: list[tuple[str, list[str]]] = []
    current_date: str = ""
    current_title: str = ""
    current_refs: list[str] | None = None

    for row in soup.find_all("tr"):
        cells = row.find_all(["td", "th"], recursive=False)
        if len(cells) < 7:
            continue  # not a lectionary data row

        date = clean(cells[DATE_COL].get_text(" "))
        title = " / ".join(cell_lines(cells[FESTIVAL_COL]))

        if date.upper() == "DATE" or title.upper() in {"SUNDAY/FESTIVAL", "FESTIVAL"}:
            continue  # header row

        if date:
            # A new date starts a new reading group
            current_date = date
            current_title = title
            current_refs = []
            groups.append((format_heading(current_date, current_title), current_refs))
        elif title and title != current_title and current_date:
            # A distinct service title on the same date (e.g., another Christmas service)
            current_title = title
            current_refs = []
            groups.append((format_heading(current_date, current_title), current_refs))

        if current_refs is None:
            continue  # readings before any date (shouldn't happen)

        # A row with a blank date (and same/blank title) belongs to the current
        # service: extra/alternate readings continued on a following line.
        for col in READING_COLS:
            for ref in cell_lines(cells[col]):
                if ref not in current_refs:
                    current_refs.append(ref)

    return groups


def write_output(groups: list[tuple[str, list[str]]], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for i, (heading, refs) in enumerate(groups):
            if i:
                f.write("\n")
            f.write(f"{heading}\n")
            for ref in refs:
                f.write(f"{ref}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrape YAAG.org readings by date and service.")
    parser.add_argument("year", type=int, help="First year of the church-year pair, e.g. 2026")
    parser.add_argument("-o", "--output", help="Output text file (default: yaag_<year>.txt)")
    args = parser.parse_args()

    output = args.output or f"yaag_{args.year}.txt"

    try:
        html = fetch_html(args.year)
    except requests.RequestException as e:
        print(f"Error fetching page: {e}", file=sys.stderr)
        return 1

    groups = parse_readings(html)
    if not groups:
        print("No readings found. The site layout may have changed.", file=sys.stderr)
        return 1

    write_output(groups, output)
    print(f"Wrote {len(groups)} entries to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())