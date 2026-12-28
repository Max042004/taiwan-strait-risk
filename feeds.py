"""Fetch and validate public Taiwan Strait activity, exchange rate and maritime risk data."""

import csv
import io
import math
import re
import subprocess
from datetime import date, datetime, timedelta
from urllib.request import Request, urlopen


DAILY_URL = "https://taiwanstraitwatch.org/data/daily.csv"
FX_ROWS = 60
FX_URL = f"https://www.cbc.gov.tw/tw/lp-645-1-1-{FX_ROWS}.html"
JWC_URL = "https://lmalloyds.com/specialist_area/marine/"
TIMEOUT_SECONDS = 30

_DAILY_HEADER = ["report_date", "pla_aircraft_sorties", "crossed_or_entered", "pla_navy_ships", "official_ships", "mnd_report_url"]
_START = date(2023, 1, 1)
_OFFICIAL_START = "2025-02-04"
_UNKNOWN_NAVY = {"2023-07-26", "2023-07-27", "2023-07-28", "2023-08-02", "2023-09-04", "2024-04-21"}
# MND reports 85087 and 85089 explicitly record zero despite empty CSV cells.
_ZERO_NAVY = {"2025-11-12": "85087", "2025-11-13": "85089"}


def _get(url):
    request = Request(url, headers={"User-Agent": "TaiwanStraitRiskTracker/1.0 (public data refresh)"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        if response.status != 200 or response.url != url:
            raise ValueError(f"Unexpected response for {url}")
        return response.read()


def _count(value, day):
    if not re.fullmatch("[0-9]+", value):
        raise ValueError(f"Invalid activity count on {day}")
    return int(value)


def daily():
    """Return continuous reporting days with nullable historic ship counts and MND report IDs."""
    table = csv.reader(io.StringIO(_get(DAILY_URL).decode("utf-8-sig")), strict=True)
    if next(table, None) != _DAILY_HEADER:
        raise ValueError("Unexpected Taiwan Strait Watch CSV columns")
    rows = []
    expected = _START
    for day, aircraft, crossed, navy, official, url in table:
        if date.fromisoformat(day) < _START:
            continue
        if day != expected.isoformat():
            raise ValueError(f"Expected report for {expected}, received {day}")
        expected += timedelta(days=1)
        match = re.fullmatch(r"https://www\.mnd\.gov\.tw/news/plaact/([0-9]+)", url)
        if not match and (url or day != "2024-02-29"):
            raise ValueError(f"Invalid MND report link on {day}")
        report_id = match[1] if match else None
        if not navy and day in _ZERO_NAVY and report_id == _ZERO_NAVY[day]:
            navy = "0"
        ships = None if not navy and day in _UNKNOWN_NAVY else _count(navy, day)
        official_ships = None if not official and day < _OFFICIAL_START else _count(official, day)
        sorties, entries = _count(aircraft, day), _count(crossed, day)
        # Source reports 0 sorties and 1 entry on 2023-10-13. Preserve the original discrepancy.
        if entries > sorties and (day, sorties, entries) != ("2023-10-13", 0, 1):
            raise ValueError(f"More crossings than sorties on {day}")
        rows.append([day, sorties, entries, ships, official_ships, report_id])
    if not rows:
        raise ValueError("No activity reports in range")
    return rows


def fx():
    """Return a full CBC page of interbank closing rates, oldest trading day first."""
    html = _get(FX_URL).decode("utf-8-sig")
    tables = re.findall(r'<table class="rwd-table">(.*?)</table>', html, re.S)
    if len(tables) != 1:
        raise ValueError("Missing or ambiguous CBC exchange rate table")
    records = re.findall(r"<tr>(.*?)</tr>", tables[0], re.S)
    if len(records) != FX_ROWS + 1 or "<th>NTD/USD</th>" not in records[0]:
        raise ValueError("Incomplete or unexpected CBC exchange rate table")
    rows = []
    for record in reversed(records[1:]):
        match = re.fullmatch(r'\s*<td data-th="標題\(日期\)"><span>([0-9]{4}/[0-9]{2}/[0-9]{2})</span></td>\s*'
                             r'<td data-th="NTD/USD"><span>([0-9]+\.[0-9]{3})</span></td>\s*', record)
        if not match:
            raise ValueError("Invalid CBC exchange rate row")
        day = date.fromisoformat(match[1].replace("/", "-")).isoformat()
        rate = float(match[2])
        if not math.isfinite(rate) or rate <= 0 or (rows and day <= rows[-1][0]):
            raise ValueError(f"Invalid or unordered CBC quote on {day}")
        rows.append([day, rate])
    return rows


def jwc():
    """Check for Taiwan by name in the current JWC list, excluding the change notice."""
    html = _get(JWC_URL).decode("utf-8-sig")
    links = re.findall(r'The current listed areas are linked below:\s*</p>\s*<p[^>]*>\s*<a href="(https://lmalloyds\.com/wp-content/uploads/[A-Za-z0-9_./%-]+\.pdf)"[^>]*>\s*<strong>(JWLA-[0-9]+)</strong>', html)
    if len(links) != 1:
        raise ValueError("Cannot identify the current JWC circular")
    url, code = links[0]
    pdf = _get(url)
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Expected a JWC PDF")
    result = subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, stdout=subprocess.PIPE, check=True, timeout=TIMEOUT_SECONDS)
    pages = result.stdout.decode("utf-8").strip().split("\f")
    issued = re.search(r"\bDate\s+([0-9]{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+ [0-9]{4})\s+Circular reference\s+(JWLA-[0-9]+)\b", pages[0])
    if not issued or issued[3] != code:
        raise ValueError("Missing date or inconsistent JWC circular reference")
    day = datetime.strptime(f"{issued[1]} {issued[2]}", "%d %B %Y").date()
    listing = "\n".join(pages[1:])
    if "JWC Listed Areas" not in listing or "Definitions:" not in pages[-1] or any(code not in p or "Joint War Committee Circular" not in p for p in pages):
        raise ValueError("Incomplete JWC listed areas")
    return {"date": day.isoformat(), "code": code, "url": url, "taiwan": bool(re.search(r"\bTaiwan\b", listing, re.I))}
