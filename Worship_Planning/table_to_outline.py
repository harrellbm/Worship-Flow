#!/usr/bin/env python3
"""Turn a worship-planning TSV into a Typst outline.

Usage: python3 table_to_outline.py lcos_worship_2026_2027.tsv [-o outline.typ]
"""
import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

# Text for the lyric video heading on communion services ("" leaves it blank).
LYRIC_VIDEO = "The Lamb of Sacrifice (Agnus Dei) - TSI"

# Services that get their own top-level heading: text in service name -> heading
SPECIAL = {
    "Ash Wednesday": "Ash Wednesday",
    "Midweek Lent": "Lent Midweek",
    "Palm Sunday": "Palm Sunday",
    "Maundy Thursday": "Maundy Thursday",
    "Good Friday": "Good Friday",
    "Easter Sunrise": "Easter",
    "Thanksgiving": "Thanksgiving",
    "Reformation": "Reformation",
    "All Saints": "All Saints",
}

PREAMBLE = r'''#import "worshipPlanning.typ": *
#set page(
  paper: "us-letter",
  flipped: true,
  numbering: (..nums) =>
    text(size: 0.8em, baseline: -0pt, "\u{2720}  ")
    + nums.pos().map(str).join(" of ")
    + text(size: 0.8em, baseline: -0pt, "  \u{2720}"),
)
#show link: underline

#let displaySet = true
#let displayScrip = true
#let displaySermon = false
#let displayMusic = true
#let displayReading = true
#let displayGospel = true
#let displayEnd = true

= Worship Planning Notes
- Communion is celebrated on 1st and 3rd Sundays of the month.
- Baptismal Remembrance is on every Second Sunday of the month.
- Praise service is on every Third Sunday of the month.
- Responsive Psalm Readings on 4th and 5th Sundays.
- Children's message is led by Pastor on 1st, 3rd, and 5th Sundays and all other special services. Lay Led the rest of the Sundays.
- Non-communion Sundays will have a responsive reading of the appointed Psalm. Communion Sundays will not.

= People to Plan with
- Anne in Office; does bulletins
- Dennis & Diana as those who alternate month-to-month for data-entry for live stream/recording;
- Mark for coordinating Children's Messages on 2nd and 4th Sundays;
- Erika, our musician;
- Jane our song-helper for 3rd-Sunday Praise;
- Pastor Harold too, as he's in the mix more than normal in October
#pagebreak()
'''


def string(value):
    """Quote a value as a Typst string."""
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{value}"'


def markup(value):
    """Escape characters that are special in Typst markup."""
    value = re.sub(r"([\\#$*_`<>@\[\]~])", r"\\\1", value)
    return value.replace("//", r"\/\/").replace("/*", r"\/*")


def ordinal(day_of_week):
    """'3 Sun' -> '3rd Sunday', 'Wed' -> 'Wednesday'."""
    names = {"Wed": "Wednesday", "Thur": "Thursday", "Fri": "Friday"}
    if day_of_week in names:
        return names[day_of_week]
    number = day_of_week.split()[0]
    suffix = {"1": "st", "2": "nd", "3": "rd"}.get(number, "th")
    return f"{number}{suffix} Sunday"


def service_type(row):
    """The TSV 'setting' column -> (setting, communion, extra note)."""
    value = row["setting"]
    if value == "Communion":
        return "Traditional", "Lord's Supper", ""
    if value == "Praise Service":
        # Praise is the 3rd Sunday, which is also a communion Sunday.
        return "Praise", "Lord's Supper", ""
    if value == "Non-Communion":
        return "Traditional", "Non-Communion", ""
    if value == "Baptismal Remembrance":
        return "Traditional", "Non-Communion", value
    if not value:
        return "", "Special", ""
    return value, "Non-Communion", ""


def service_block(row, heading):
    date = datetime.strptime(row["date"], "%m-%d-%Y")
    name = re.sub(r"^\((We|Th|Fr)\)\s*", "", row["service"])
    setting, communion, extra = service_type(row)
    midweek = "Midweek" in name

    note = ordinal(row["day of week"])
    if midweek:
        note += " Midweek"
    if extra:
        note += f", {extra}"

    readings = [name, row["old testament reading"],
                row["new testament reading"], row["gospel"]]
    scripture = f"{date.day}-{date:%b}  " + " \t".join(markup(r) for r in readings if r)

    out = ["// ------------------------------ Start Next Service --------------------------------"]
    if heading:
        out.append(f"= {heading}")
    out += [
        f'#setting(date: {string(f"{date.day} {date:%B}")}, color: {string(row["color"])}, '
        f'setting: {string(setting)}, communion: {string(communion)}, display: displaySet,',
        f"  notes: {string(note)})",
        "#scripture(display: displayScrip)[",
        scripture,
        "]",
        "",
    ]

    if midweek:
        out += ["Service Focus:", "", "#end()", ""]
        return "\n".join(out)

    out += ["== Sermon Theme", "", ""]
    if row["responsive psalm"]:
        out += ["== Responsive Psalm Reading", markup(row["responsive psalm"]), ""]
    out += ["== Collect", markup(row["collect"]), ""]
    leader = row["children's message"]
    if leader == "Pastor":
        leader = "Led by Pastor"
    out += ["== Children's Message", f"- {markup(leader)}" if leader else "", ""]

    if communion == "Lord's Supper":
        out += ["== First Communion Table Lyric Video", markup(LYRIC_VIDEO), ""]

    dist = row["distribution hymns"]
    if not dist and communion != "Lord's Supper":
        dist = "NonCommunion"
    out += [
        "#music(",
        '  notes: "",',
        f'  opening: {string(row["opening hymn"])},',
        f'  praise: {string(row["praise hymn"])},',
        f'  sermon: {string(row["sermon hymn"])},',
        f"  dist: {string(dist)},",
        f'  closing: {string(row["closing hymn"])},',
        "  display: displayMusic",
        ")",
        "",
        "#end()",
        "",
    ]
    return "\n".join(out)


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in reader:
            row = {k: (v or "").strip() for k, v in row.items() if k}
            if row.get("date"):
                yield row


def build(rows):
    blocks, previous = [PREAMBLE], None
    for row in rows:
        heading = next((h for key, h in SPECIAL.items() if key in row["service"]), None)
        if heading is None and row["season"] != previous:
            heading = row["season"]
        # Don't repeat the same heading for back-to-back services.
        current = heading or row["season"]
        blocks.append(service_block(row, heading if current != previous else None))
        previous = current
    return "\n".join(blocks)


def main():
    print("Starting to build the worship planning outline...")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tsv", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="default: <tsv name>.typ")
    args = parser.parse_args()

    output = args.output or args.tsv.with_suffix(".typ")
    rows = list(read_rows(args.tsv))
    if not rows:
        sys.exit("No services found in the TSV.")
    output.write_text(build(rows), encoding="utf-8")
    print(f"Wrote {len(rows)} services to {output}")


if __name__ == "__main__":
    main()