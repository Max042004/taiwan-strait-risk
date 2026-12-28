"""Aggregate public Taoyuan flight and Kaohsiung port feeds in Taiwan time."""

import csv
import io
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.request import urlopen


TAIWAN = timezone(timedelta(hours=8))
TPE = "https://odp.taoyuan-airport.com/dataset/2023081816?format=csv"
KHH = "https://tpnet.twport.com.tw/IFAWeb/Reports/OpenData/GetOpenData?port=KHH&type="
REQUEST_TIMEOUT = 20  # Seconds per public endpoint.


def _download(url):
    with urlopen(url, timeout=REQUEST_TIMEOUT) as response:
        return response.read()


def _departures(data, today):
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), strict=True)
    departures = {}
    for row in rows:
        if None in row or None in row.values() or row["種類"] not in {"A", "D"}:
            raise ValueError("Invalid TPE flight record")
        if row["種類"] != "D" or row["表訂日期"] != today:
            continue
        time = datetime.strptime(row["表訂時間"], "%H:%M:%S").time()
        destination = row["往來地點"].strip()
        status = row["航班狀態"].strip()
        if not destination or not status:
            raise ValueError("Incomplete TPE departure")
        # Codeshares have separate flight numbers. A cancelled service may lack an aircraft type or gate.
        key = (time, destination, row["航廈"].strip(), row["機門"].strip())
        cancelled = "取消" in status or "取消" in row["航班動態中文"] or "cancel" in row["航班動態英文"].lower()
        if key in departures and departures[key] != cancelled:
            raise ValueError("Conflicting TPE cancellation statuses")
        departures[key] = cancelled
    if not departures:
        raise ValueError("No TPE departures for today")
    return {"date": today, "scheduled": len(departures), "cancelled": sum(departures.values())}


def flights():
    """Estimate today's scheduled departures, including cancelled services."""
    return _departures(_download(TPE), datetime.now(TAIWAN).date().isoformat())


def _local_time(value):
    # Big5 XML uses Chinese AM/PM and a 12-hour clock regardless of runner locale.
    date, period, clock = value.split()
    stamp = datetime.strptime(f"{date} {clock}", "%Y/%m/%d %I:%M:%S")
    if period not in {"上午", "下午"}:
        raise ValueError("Invalid KHH clock period")
    return stamp.replace(tzinfo=TAIWAN) + (timedelta(hours=12) if period == "下午" else timedelta())


def _movements(data, direction, now):
    root = ET.fromstring(data.decode("cp950"))
    if root.findtext("DESCRIPTION") != f"高雄港最近24小時船舶實際{direction}時間":
        raise ValueError("Unexpected KHH feed")
    field = "ACT_PORT_DT" if direction == "進港" else "LEAVE_DT"
    events = set()
    for ship in root.findall("./SHIPS/SHIP"):
        status = ship.findtext("STATUS")
        if direction == "進港" and status == "移泊":
            continue
        visit = ship.findtext("VISA_NO")
        if ship.findtext("PORT") != "KHH" or status != direction or not visit:
            raise ValueError("Invalid KHH movement")
        stamp = _local_time(ship.findtext(field, ""))
        if now - timedelta(days=1) < stamp <= now:
            events.add((visit, stamp))
    if not events:
        raise ValueError("No verified KHH movements in the last 24 hours")
    return len(events)


def port():
    """Count distinct port movements in the preceding 24 hours, excluding berth shifts."""
    incoming = _download(KHH + "6")
    outgoing = _download(KHH + "7")
    now = datetime.now(TAIWAN).replace(microsecond=0)
    return {
        "as_of": now.isoformat(),
        "arrivals": _movements(incoming, "進港", now),
        "departures": _movements(outgoing, "出港", now),
    }
