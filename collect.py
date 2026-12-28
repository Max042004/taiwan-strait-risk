"""Collect independently timestamped public observations for GitHub Pages."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from html import unescape
import json
from pathlib import Path
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

TW = timezone(timedelta(hours=8))
US = "https://cadataapi.state.gov/api/TravelAdvisories"
JP = "https://www.anzen.mofa.go.jp/info/pcinfectionspothazardinfo_008.html"
COAST = "https://www.cga.gov.tw/GipOpen/wSite/lp?ctNode=650&mp=9997"
GAMMA = "https://gamma-api.polymarket.com/"
DEADLINES = {"june-30-2027": "2027-06-30", "december-31-2027": "2027-12-31"}
SERIES = {"attack": "invade", "blockade": "blockade"}


def get(url):
    req = Request(url, headers={"User-Agent": "TaiwanStraitRisk/1.0 (+https://github.com/Max042004/taiwan-strait-risk)"})
    with urlopen(req, timeout=18) as reply:
        return reply.read(8_000_000).decode("utf-8-sig")


def us():
    item = next(row for row in json.loads(get(US)) if row.get("Category") == ["TW"] and row["Title"].startswith("Taiwan"))
    level = re.search(r"Level ([1-4])\b", item["Title"])
    if not level:
        raise ValueError("Unrecognized alert level")
    return {"level": int(level[1]), "date": datetime.fromisoformat(item["Updated"]).date().isoformat()}


def japan():
    doc = get(JP)
    if "台湾" not in doc or "危険情報" not in doc:
        raise ValueError("Unrecognized country page")
    return {"clear": "現在、危険情報は出ておりません。" in doc}


def coast():
    doc = get(COAST)
    entries = re.findall(r'class="news-list"[^>]*?href="ct\?xItem=(\d+)[^"]*"[^>]*?title="([^"]+)"[^>]*>.*?class="date">(\d+)/(\d+)/(\d+)', doc, re.S)
    if not entries:
        raise ValueError("No press releases")
    items = []
    for uid, title, year, month, day in entries:
        if re.search("中國|中共|海警|商貨輪|禁航|封鎖|軍演|海上交通專項", title):
            stamp = datetime(int(year) + 1911, int(month), int(day)).date().isoformat()
            items.append({"date": stamp, "id": uid, "title": unescape(title)[:140]})
    return {"inspected": len(entries), "items": items[:4]}


def as_list(x):
    return json.loads(x) if isinstance(x, str) else x


def quote(m, slug):
    if m["slug"] != slug or m.get("closed") or not m.get("active") or m.get("acceptingOrders") is False:
        raise ValueError("Inactive or mismatched contract")
    i = as_list(m["outcomes"]).index("Yes")
    token = str(as_list(m["clobTokenIds"])[i])
    price = float(as_list(m["outcomePrices"])[i])
    if not token.isdigit() or not 0 <= price < 1 or i != 0:
        raise ValueError("Invalid YES quote")
    expires = DEADLINES[slug.split("-by-")[-1]]
    # Resolution rules give the local deadline. Gamma's UTC endDate may fall on the next day.
    deadline = datetime.fromisoformat(expires).strftime("%B %d, %Y")
    if deadline not in m["description"]:
        raise ValueError(f"Unexpected deadline in {slug}: {m['endDate']}")
    datetime.fromisoformat(m["updatedAt"].replace("Z", "+00:00"))
    return {"slug": slug, "asset": token, "price": price, "end": expires, "updated": m["updatedAt"]}


def market(series):
    def fetch(slug):
        return quote(json.loads(get(GAMMA + "markets/slug/" + slug)), slug)
    today = datetime.now(TW).date().isoformat()
    slugs = [f"will-china-{SERIES[series]}-taiwan-by-{suffix}" for suffix, day in DEADLINES.items() if day > today]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(fetch, slugs))


def fetch_retry(func):
    try:
        return func()
    except (TimeoutError, URLError) as exc:
        if not isinstance(getattr(exc, "reason", exc), TimeoutError):
            raise
        return func()


def collect(sources, previous, now):
    def run(pair):
        name, func = pair
        try:
            value = fetch_retry(func)
            if value is None or value == []:
                raise ValueError("Empty response")
            json.dumps(value, allow_nan=False)
            print(name, "ok", len(value))
            return name, {"ok": True, "at": now.isoformat(), "value": value}
        except Exception as exc:
            print(f"::warning::{name} {type(exc).__name__} {str(exc)[:140]}")
            last = previous.get(name, {})
            return name, {"ok": False, "at": last.get("at"), "value": last.get("value")}
    with ThreadPoolExecutor(max_workers=10) as pool:
        return dict(pool.map(run, sources.items()))


if __name__ == "__main__":
    import feeds
    import civil
    now = datetime.now(TW).replace(microsecond=0)
    old = Path("previous.json")
    previous = json.loads(old.read_text()).get("sources", {}) if old.exists() else {}
    sources = dict(daily=feeds.daily, fx=feeds.fx, jwc=feeds.jwc, flights=civil.flights, port=civil.port, us=us, japan=japan, coast=coast, attack=lambda: market("attack"), blockade=lambda: market("blockade"))
    data = collect(sources, previous, now)
    if not any(x["ok"] for x in data.values()):
        raise SystemExit("All sources failed")
    Path("site/data.json").write_text(json.dumps({"generated": now.isoformat(), "sources": data}, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
