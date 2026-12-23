#!/usr/bin/env python3
"""
Scrape the Lutheran lectionary (YAAG.org) for a given year and write a TSV file
with columns: date, day of week, season, color, service, psalm,
old testament reading, new testament reading, gospel.

Usage:
    python yaag_scraper.py 2026
    python yaag_scraper.py 2026 -o my_readings.tsv

Requires:
    pip install requests beautifulsoup4
"""

import argparse
import csv
from datetime import date as dt_date, timedelta
import re
import sys

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://yaag.org/"

# ---------------------------------------------------------------------------
# SERVICE RULES - edit this section to change how services are planned
# Sunday numbers mean "Nth Sunday of the calendar month" (1-5).
# ---------------------------------------------------------------------------

# "setting" column: label -> Sundays it applies to. When several match, they are
# joined with " / " in the order listed here.
SETTING_RULES = {
    "Communion": {1},
    "Baptismal Remembrance": {2},
    "Praise Service": {3},
    "Non-Communion": {4, 5},
}

# "children's message" column
PASTOR_LABEL = "Pastor"
LAY_LABEL = "Lay Led"
PASTOR_SUNDAYS = {1, 3, 5}

# Special services are always Pastor led. Every non-Sunday service counts as
# special; list any that can also fall on a Sunday here (lowercase, matched
# against any part of the service name).
SPECIAL_SERVICES = [
    "easter sunrise",
    "christmas eve",
    "christmas day",
]

# Column order on the site's table:
# 0 SEASON | 1 DATE | 2 SUNDAY/FESTIVAL | 3 PSALM | 4 1st READING | 5 2nd READING | 6 GOSPEL
SEASON_COL = 0
DATE_COL = 1
FESTIVAL_COL = 2
PSALM_COL = 3
OT_COL = 4
NT_COL = 5
GOSPEL_COL = 6

COLUMNS = [
    "date",
    "day of week",
    "season",
    "color",
    "service",
    "setting",
    "psalm",
    "old testament reading",
    "new testament reading",
    "gospel",
    "collect",
    "children's message",
    "opening hymn",
    "praise hymn",
    "distribution hymns",
    "sermon hymn",    
    "closing hymn",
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

NON_SUNDAY_LABELS = {
    0: "Mon",
    1: "Tue",
    2: "Wed",
    3: "Thur",
    4: "Fri",
    5: "Sat",
}

SEASON_COLORS = {
    "advent": "Blue",
    "christmas": "White",
    "epiphany": "Green",
    "lent": "Purple",
    "easter": "White",
    "pentecost": "Green",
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


def parse_month_day(date_str: str) -> tuple[int, int, str | None] | None:
    """Extract (month, day, explicit_year_or_none) from a date string."""
    stripped = re.sub(r"\([A-Za-z]{2,4}\)", "", date_str).strip()

    day_first = re.search(
        r"\b(\d{1,2})[-/\s]+([A-Za-z]+)(?:[-/\s,]+(\d{4}))?\b",
        stripped,
    )
    month_first = re.search(
        r"\b([A-Za-z]+)[-/\s]+(\d{1,2})(?:[-/\s,]+(\d{4}))?\b",
        stripped,
    )

    if day_first and MONTH_TO_NUM.get(day_first.group(2).lower()):
        day = int(day_first.group(1))
        month = MONTH_TO_NUM[day_first.group(2).lower()]
        explicit_year = day_first.group(3)
        if 1 <= day <= 31:
            return month, day, explicit_year

    if month_first and MONTH_TO_NUM.get(month_first.group(1).lower()):
        month = MONTH_TO_NUM[month_first.group(1).lower()]
        day = int(month_first.group(2))
        explicit_year = month_first.group(3)
        if 1 <= day <= 31:
            return month, day, explicit_year

    return None


def format_date(
    date_str: str,
    calendar_year: int,
    prev_md: tuple[int, int] | None,
) -> tuple[str, int, tuple[int, int] | None]:
    """
    Convert a date string into mm-dd-yyyy while advancing calendar_year
    whenever the chronological (month, day) wraps forward into a new calendar year.
    """
    if not date_str:
        return date_str, calendar_year, prev_md

    stripped = re.sub(r"\([A-Za-z]{2,4}\)", "", date_str).strip()
    if re.fullmatch(r"\d{2}-\d{2}-\d{4}", stripped):
        parts = stripped.split("-")
        md = (int(parts[0]), int(parts[1]))
        return stripped, int(parts[2]), md

    parsed = parse_month_day(stripped)
    if parsed:
        month, day, explicit_year = parsed
        md = (month, day)
        if explicit_year:
            year = int(explicit_year)
            calendar_year = year
        else:
            if prev_md is not None and md < prev_md:
                calendar_year += 1
            year = calendar_year
        return f"{month:02d}-{day:02d}-{year:04d}", calendar_year, md

    if re.search(r"\b\d{4}\s*$", stripped):
        return stripped, calendar_year, prev_md
    return f"{stripped}, {calendar_year}", calendar_year, prev_md


def parse_mm_dd_yyyy(mm_dd_yyyy: str) -> dt_date | None:
    """Parse an 'mm-dd-yyyy' string into a datetime.date object."""
    m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", mm_dd_yyyy.strip())
    if not m:
        return None
    try:
        return dt_date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    except ValueError:
        return None


def format_day_of_week(mm_dd_yyyy: str) -> str:
    """Return 'N Sun' for Sundays or a short weekday label like 'Thur' for other days."""
    d = parse_mm_dd_yyyy(mm_dd_yyyy)
    if d is None:
        return ""
    weekday = d.weekday()
    if weekday == 6:
        sunday_num = (d.day - 1) // 7 + 1
        return f"{sunday_num} Sun"
    return NON_SUNDAY_LABELS[weekday]


def format_color(season: str, service: str) -> str:
    """Return the liturgical color for a season/service."""
    s_lower = season.strip().lower()
    t_lower = service.strip().lower()

    # Specific day/festival overrides
    if "good friday" in t_lower or "ash wednesday" in t_lower:
        return "Black"
    if "maundy thursday" in t_lower:
        return "White"
    if "holy trinity" in t_lower or "trinity sunday" in t_lower:
        return "White"
    if "reformation" in t_lower:
        return "Red"
    if "day of pentecost" in t_lower or t_lower == "pentecost" or (
        "pentecost" in t_lower and "after pentecost" not in t_lower
    ):
        return "Red"
    if "after pentecost" in t_lower:
        if "all saints" in t_lower:
            return "White"
        return "Green"
    if (
        "the epiphany" in t_lower
        or "baptism of our lord" in t_lower
        or "transfiguration" in t_lower
    ):
        return "White"
    if "all saints" in t_lower:
        return "White"

    for key, color in SEASON_COLORS.items():
        if key in s_lower:
            return color

    return ""


def insert_placeholder_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    Insert placeholder rows for:
    - Wednesdays in Advent (excluding the Wednesday of Christmas week)
    - Wednesdays in Lent (before Palm Sunday, excluding the Wednesday after Palm Sunday)
    - Easter Sunrise right before the regular Easter Sunday row
    """
    existing_dates = {r["date"] for r in rows}

    advent_dates = [
        parse_mm_dd_yyyy(r["date"])
        for r in rows
        if "advent" in r["season"].lower() and parse_mm_dd_yyyy(r["date"])
    ]
    lent_dates = [
        parse_mm_dd_yyyy(r["date"])
        for r in rows
        if "lent" in r["season"].lower() and parse_mm_dd_yyyy(r["date"])
    ]
    palm_sunday_dates = [
        parse_mm_dd_yyyy(r["date"])
        for r in rows
        if "palm sunday" in r["service"].lower() and parse_mm_dd_yyyy(r["date"])
    ]
    easter_dates = [
        parse_mm_dd_yyyy(r["date"])
        for r in rows
        if "easter" in r["season"].lower() and parse_mm_dd_yyyy(r["date"])
    ]

    placeholders_by_date: dict[str, list[dict[str, str]]] = {}

    if advent_dates:
        start_adv = min(advent_dates)
        christmas_day = dt_date(start_adv.year, 12, 25)
        christmas_week_start = christmas_day - timedelta(
            days=(christmas_day.weekday() + 1) % 7
        )
        cur = start_adv
        while cur < christmas_week_start:
            if cur.weekday() == 2:
                ds = cur.strftime("%m-%d-%Y")
                if ds not in existing_dates and ds not in placeholders_by_date:
                    placeholders_by_date[ds] = [
                        {
                            "date": ds,
                            "day of week": "Wed",
                            "season": "Advent",
                            "color": format_color("Advent", "Midweek Advent"),
                            "service": "Midweek Advent",
                            "psalm": "",
                            "old testament reading": "",
                            "new testament reading": "",
                            "gospel": "",
                        }
                    ]
            cur += timedelta(days=1)

    if lent_dates:
        start_lent = min(lent_dates)
        if palm_sunday_dates:
            end_lent = min(palm_sunday_dates)
        elif easter_dates:
            end_lent = min(easter_dates) - timedelta(days=7)
        else:
            end_lent = max(lent_dates) + timedelta(days=7)

        cur = start_lent
        while cur < end_lent:
            if cur.weekday() == 2:
                ds = cur.strftime("%m-%d-%Y")
                if ds not in existing_dates and ds not in placeholders_by_date:
                    placeholders_by_date[ds] = [
                        {
                            "date": ds,
                            "day of week": "Wed",
                            "season": "Lent",
                            "color": format_color("Lent", "Midweek Lent"),
                            "service": "Midweek Lent",
                            "psalm": "",
                            "old testament reading": "",
                            "new testament reading": "",
                            "gospel": "",
                        }
                    ]
            cur += timedelta(days=1)

    # Add Easter Sunrise right before the regular Easter Sunday row
    expanded_rows: list[dict[str, str]] = []
    added_sunrise_dates: set[str] = set()
    for r in rows:
        if "easter sunday" in r["service"].lower() and r["date"] not in added_sunrise_dates:
            added_sunrise_dates.add(r["date"])
            sunrise_season = r["season"] or "Easter"
            expanded_rows.append(
                {
                    "date": r["date"],
                    "day of week": r["day of week"],
                    "season": sunrise_season,
                    "color": format_color(sunrise_season, "Easter Sunrise"),
                    "service": "Easter Sunrise",
                    "psalm": "",
                    "old testament reading": "",
                    "new testament reading": "",
                    "gospel": "",
                }
            )
        expanded_rows.append(r)

    if not placeholders_by_date:
        return expanded_rows

    merged: list[tuple[dt_date, int, dict[str, str]]] = []
    for idx, r in enumerate(expanded_rows):
        d = parse_mm_dd_yyyy(r["date"])
        merged.append((d if d else dt_date.max, idx, r))

    for idx, (ds, prows) in enumerate(sorted(placeholders_by_date.items())):
        d = parse_mm_dd_yyyy(ds)
        for p_offset, prow in enumerate(prows):
            merged.append((d if d else dt_date.max, len(expanded_rows) + idx * 10 + p_offset, prow))

    merged.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in merged]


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
    current_season: str = ""
    current_date: str = ""
    current_dow: str = ""
    current_title: str = ""
    calendar_year: int = church_year
    prev_md: tuple[int, int] | None = None

    for row in soup.find_all("tr"):
        cells = row.find_all(["td", "th"], recursive=False)
        if len(cells) < 7:
            continue  # not a lectionary data row

        raw_season = clean(cells[SEASON_COL].get_text(" "))
        raw_date = clean(cells[DATE_COL].get_text(" "))
        title = " / ".join(cell_lines(cells[FESTIVAL_COL]))

        if raw_date.upper() == "DATE" or title.upper() in {"SUNDAY/FESTIVAL", "FESTIVAL"}:
            continue  # header row

        if raw_season:
            current_season = raw_season

        if raw_date:
            current_date, calendar_year, prev_md = format_date(
                raw_date, calendar_year, prev_md
            )
            current_dow = format_day_of_week(current_date)
            current_title = title
            current_record = {
                "date": current_date,
                "day of week": current_dow,
                "season": current_season,
                "color": format_color(current_season, current_title),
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
                "season": current_season,
                "color": format_color(current_season, current_title),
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
                "season": str(rec["season"]),
                "color": str(rec["color"]),
                "service": str(rec["service"]),
                "psalm": " / ".join(rec["psalm"]),  # type: ignore[arg-type]
                "old testament reading": " / ".join(rec["old testament reading"]),  # type: ignore[arg-type]
                "new testament reading": " / ".join(rec["new testament reading"]),  # type: ignore[arg-type]
                "gospel": " / ".join(rec["gospel"]),  # type: ignore[arg-type]
            }
        )

    return apply_service_rules(insert_placeholder_rows(rows))


def apply_service_rules(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Fill the 'setting' and "children's message" columns using SERVICE RULES."""
    for row in rows:
        d = parse_mm_dd_yyyy(row["date"])
        if d is None:
            continue  # unrecognized date: leave blank for manual entry

        is_sunday = d.weekday() == 6
        sunday_num = (d.day - 1) // 7 + 1
        service = row["service"].lower()
        is_special = not is_sunday or any(name in service for name in SPECIAL_SERVICES)

        row["setting"] = " / ".join(
            label
            for label, sundays in SETTING_RULES.items()
            if is_sunday and sunday_num in sundays
        )
        row["children's message"] = (
            PASTOR_LABEL if is_special or sunday_num in PASTOR_SUNDAYS else LAY_LABEL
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

    output = args.output or f"yaag_{args.year}_{args.year + 1}.tsv"
    print(f"Fetching readings for church year {args.year}-{args.year + 1}...")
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