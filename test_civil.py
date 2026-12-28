import unittest
from datetime import datetime
from unittest.mock import patch

import civil


TODAY = "2026-12-28"
NOW = datetime.fromisoformat("2026-12-28T12:00:00+08:00")
HEADER = "種類,表訂日期,表訂時間,往來地點,航廈,機門,航空公司代碼,班次,航班狀態,航班動態中文,航班動態英文\r\n"
DEPARTURE = "D,2026-12-28,09:00:00,NRT,T1,A1,XX,123,準時,,\r\n"


def feed(direction, *rows):
    xml = f'<OPEN_DATA><DESCRIPTION>高雄港最近24小時船舶實際{direction}時間</DESCRIPTION><SHIPS>{"".join(rows)}</SHIPS></OPEN_DATA>'
    return ('<?xml version="1.0" encoding="BIG5"?>' + xml).encode("cp950")


def movement(status, stamp):
    field = "LEAVE_DT" if status == "出港" else "ACT_PORT_DT"
    return f"<SHIP><PORT>KHH</PORT><STATUS>{status}</STATUS><VISA_NO>sample</VISA_NO><{field}>{stamp}</{field}></SHIP>"


class Departures(unittest.TestCase):
    def test_codeshares_arrivals_dates_and_gates(self):
        rows = [
            DEPARTURE,
            DEPARTURE.replace("XX,123", "YY,456"),
            DEPARTURE.replace("A1", "A2"),
            DEPARTURE.replace("D,", "A,").replace("A1", "A3"),
            DEPARTURE.replace(TODAY, "2026-12-27").replace("A1", "A4"),
            "D,2026-12-28,11:00:00,HKG,T2,,XX,789,取消,,\r\n",
            "D,2026-12-28,11:00:00,HKG,T2,,YY,321,取消,,\r\n",
        ]
        data = (HEADER + "".join(rows)).encode("utf-8-sig")
        with patch("civil._download", return_value=data) as get, patch("civil.datetime", wraps=datetime) as clock:
            clock.now.return_value = NOW
            self.assertEqual(civil.flights(), {"date": TODAY, "scheduled": 3, "cancelled": 1})
            get.assert_called_once_with(civil.TPE)
            clock.now.assert_called_once_with(civil.TAIWAN)

    def test_cancellation_in_dynamic_status(self):
        for detail in ("取消,", ",Cancelled"):
            row = DEPARTURE.replace("準時,,", f"改時,{detail}")
            self.assertEqual(civil._departures((HEADER + row).encode(), TODAY)["cancelled"], 1)

    def test_invalid_stale_or_inconsistent(self):
        for rows in ("", DEPARTURE.replace(TODAY, "2026-12-27"), "D,2026-12-28", DEPARTURE.replace("NRT", ""), DEPARTURE + DEPARTURE.replace("準時", "取消")):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                civil._departures((HEADER + rows).encode(), TODAY)


class Port(unittest.TestCase):
    def test_time_window_duplicates_berth_shifts_and_privacy(self):
        midnight = movement("進港", "2026/12/28 上午 12:00:00")
        shift = movement("移泊", "2026/12/28 上午 09:00:00")
        expired = movement("進港", "2026/12/27 下午 12:00:00")
        noon = movement("進港", "2026/12/28 下午 12:00:00")
        arrivals = feed("進港", expired, shift, midnight, midnight, noon)
        departures = feed("出港", movement("出港", "2026/12/27 下午 12:01:00"))
        with patch("civil._download", side_effect={civil.KHH + "6": arrivals, civil.KHH + "7": departures}.__getitem__), patch("civil.datetime", wraps=datetime) as clock:
            clock.now.return_value = NOW
            self.assertEqual(civil.port(), {"as_of": NOW.isoformat(), "arrivals": 2, "departures": 1})

    def test_no_valid_movements_never_becomes_zero(self):
        for data in (
            feed("出港"),
            feed("進港"),
            feed("進港", movement("出港", "2026/12/28 上午 11:00:00")),
            feed("進港", movement("進港", "2026/12/27 上午 11:59:00")),
            feed("進港", movement("進港", "2026/12/28 下午 12:01:00")),
            feed("進港", movement("進港", "2026/12/28 未知 11:59:00")),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                civil._movements(data, "進港", NOW)
