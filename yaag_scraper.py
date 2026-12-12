#!/usr/bin/env python3
"""
Scrape the Lutheran lectionary (YAAG.org) for a given year and write a TSV file
with columns: date, day of week, service, psalm, old testament reading,
new testament reading, gospel.

Usage:
    python yaag_scraper.py 2026
    python yaag_scraper.py 2026 -o my_readings.tsv

Requires:
    pip install requests beautifulsoup4
"""

import argparse
import csv
from datetime import date as dt_date
import re
import sys

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://yaag.org/"

# Column order on the site's table:
# 0 SEASON | 1 DATE | 2 SUNDAY/FESTIVAL | 3 PSALM | 4 1st READING | 5 2nd READING | 6 GOSPEL
DATE_COL = 1
FESTIVAL_COL = 2
PSALM_COL = 3
OT_COL = 4
NT_COL = 5
GOSPEL_COL = 6

COLUMNS = [
    "date",
    "day of week",
    "service",
    "psalm",
    "old testament reading",
    "new testament reading",
    "gospel",
]

MONTH_TO_NUM = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

NEXT_YEAR_MONTH_NUMS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}

NON_SUNDAY_LABELS = {
    0: "Mon",
    1: "Tue",
    2: "Wed",
    3: "Thur",
    4: "Fri",
    5: "Sat",
}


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
        matches = list(re.finditer(r"\s*\)\s+(?=\d)", text))
        if not matches:
            break
        m = matches[-1]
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


def format_date(date_str: str, church_year: int) -> str:
    """Convert a date string into mm-dd-yyyy using the church year."""
    if not date_str:
        return date_str

    stripped = date_str.strip()
    if re.fullmatch(r"\d{2}-\d{2}-\d{4}", stripped):
        return stripped

    # Match "<Day>-<Month>" (e.g. "1-Dec", "29-Nov") or "<Month> <Day>" (e.g. "Nov 29")
    day_first = re.search(
        r"\b(\d{1,2})[-/\s]+([A-Za-z]+)(?:[-/\s,]+(\d{4}))?\b",
        stripped,
    )
    month_first = re.search(
        r"\b([A-Za-z]+)[-/\s]+(\d{1,2})(?:[-/\s,]+(\d{4}))?\b",
        stripped,
    )

    day: int | None = None
    month: int | None = None
    explicit_year: str | None = None

    if day_first and MONTH_TO_NUM.get(day_first.group(2).lower()):
        day = int(day_first.group(1))
        month = MONTH_TO_NUM.get(day_first.group(2).lower())
        explicit_year = day_first.group(3)
    elif month_first and MONTH_TO_NUM.get(month_first.group(1).lower()):
        month = MONTH_TO_NUM.get(month_first.group(1).lower())
        day = int(month_first.group(2))
        explicit_year = month_first.group(3)

    if month and day is not None and 1 <= day <= 31:
        if explicit_year:
            year = int(explicit_year)
        elif month in NEXT_YEAR_MONTH_NUMS:
            year = church_year + 1
        else:
            year = church_year
        return f"{month:02d}-{day:02d}-{year:04d}"

    # Fallback if the date string is a non-standard label or range
    month_match = re.search(r"\b([A-Za-z]+)\b", stripped)
    fallback_year = church_year
    if month_match:
        m_num = MONTH_TO_NUM.get(month_match.group(1).lower())
        if m_num in NEXT_YEAR_MONTH_NUMS:
            fallback_year = church_year + 1
    if re.search(r"\b\d{4}\s*$", stripped):
        return stripped
    return f"{stripped}, {fallback_year}"


def format_day_of_week(mm_dd_yyyy: str) -> str:
    """Return 'N Sun' for Sundays or a short weekday label like 'Thur' for other days."""
    m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", mm_dd_yyyy.strip())
    if not m:
        return ""
    month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        d = dt_date(year, month, day)
    except ValueError:
        return ""

    weekday = d.weekday()
    if weekday == 6:
        sunday_num = (day - 1) // 7 + 1
        return f"{sunday_num} Sun"
    return NON_SUNDAY_LABELS[weekday]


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


def append_unique(target: list[str], items: list[str]) -> None:
    for item in items:
        if item not in target:
            target.append(item)


def parse_readings(html: str, church_year: int) -> list[dict[str, str]]:
    """Return a list of row dictionaries matching COLUMNS in page order."""
    soup = BeautifulSoup(html, "html.parser")

    records: list[dict[str, list[str] | str]] = []
    current_record: dict[str, list[str] | str] | None = None
    current_date: str = ""
    current_dow: str = ""
    current_title: str = ""

    for row in soup.find_all("tr"):
        cells = row.find_all(["td", "th"], recursive=False)
        if len(cells) < 7:
            continue  # not a lectionary data row

        raw_date = clean(cells[DATE_COL].get_text(" "))
        title = " / ".join(cell_lines(cells[FESTIVAL_COL]))

        if raw_date.upper() == "DATE" or title.upper() in {"SUNDAY/FESTIVAL", "FESTIVAL"}:
            continue  # header row

        if raw_date:
            current_date = format_date(raw_date, church_year)
            current_dow = format_day_of_week(current_date)
            current_title = title
            current_record = {
                "date": current_date,
                "day of week": current_dow,
                "service": current_title,
                "psalm": [],
                "old testament reading": [],
                "new testament reading": [],
                "gospel": [],
            }
            records.append(current_record)
        elif title and title != current_title and current_date:
            current_title = title
            current_record = {
                "date": current_date,
                "day of week": current_dow,
                "service": current_title,
                "psalm": [],
                "old testament reading": [],
                "new testament reading": [],
                "gospel": [],
            }
            records.append(current_record)

        if current_record is None:
            continue  # readings before any date (shouldn't happen)

        append_unique(current_record["psalm"], cell_lines(cells[PSALM_COL]))
        append_unique(current_record["old testament reading"], cell_lines(cells[OT_COL]))
        append_unique(current_record["new testament reading"], cell_lines(cells[NT_COL]))
        append_unique(current_record["gospel"], cell_lines(cells[GOSPEL_COL]))

    rows: list[dict[str, str]] = []
    for rec in records:
        rows.append(
            {
                "date": str(rec["date"]),
                "day of week": str(rec["day of week"]),
                "service": str(rec["service"]),
                "psalm": " / ".join(rec["psalm"]),  # type: ignore[arg-type]
                "old testament reading": " / ".join(rec["old testament reading"]),  # type: ignore[arg-type]
                "new testament reading": " / ".join(rec["new testament reading"]),  # type: ignore[arg-type]
                "gospel": " / ".join(rec["gospel"]),  # type: ignore[arg-type]
            }
        )

    return rows


def write_tsv(rows: list[dict[str, str]], path: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=COLUMNS,
            delimiter="\t",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scrape YAAG.org readings by date and service into a TSV file."
    )
    parser.add_argument("year", type=int, help="First year of the church-year pair, e.g. 2026")
    parser.add_argument("-o", "--output", help="Output TSV file (default: yaag_<year>.tsv)")
    args = parser.parse_args()

    output = args.output or f"yaag_{args.year}.tsv"

    try:
        html = fetch_html(args.year)
    except requests.RequestException as e:
        print(f"Error fetching page: {e}", file=sys.stderr)
        return 1

    rows = parse_readings(html, args.year)
    if not rows:
        print("No readings found. The site layout may have changed.", file=sys.stderr)
        return 1

    write_tsv(rows, output)
    print(f"Wrote {len(rows)} entries to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())