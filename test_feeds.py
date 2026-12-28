"""Offline contracts for the public feeds."""

import unittest
from datetime import date
from unittest.mock import patch

import feeds


CSV_HEADER = "report_date,pla_aircraft_sorties,crossed_or_entered,pla_navy_ships,official_ships,mnd_report_url\n"
FIRST = "2023-01-01,24,15,4,,https://www.mnd.gov.tw/news/plaact/80876"


class ActivityTests(unittest.TestCase):
    def read(self, *records, start="2023-01-01"):
        payload = (CSV_HEADER + "\n".join(records)).encode("utf-8-sig")
        with patch("feeds._get", return_value=payload), patch("feeds._START", date.fromisoformat(start)):
            return feeds.daily()

    def test_history(self):
        data = self.read("2022-12-31,1,0,0,,", FIRST, "2023-01-02,8,0,3,,https://www.mnd.gov.tw/news/plaact/80878")
        self.assertEqual(data, [["2023-01-01", 24, 15, 4, None, "80876"], ["2023-01-02", 8, 0, 3, None, "80878"]])
        samples = [
            ("2023-07-26,13,3,,,https://www.mnd.gov.tw/news/plaact/81760", [13, 3, None, None, "81760"]),
            ("2023-10-13,0,1,5,,https://www.mnd.gov.tw/news/plaact/82081", [0, 1, 5, None, "82081"]),
            ("2024-02-29,19,12,7,,", [19, 12, 7, None, None]),
        ]
        for record, expected in samples:
            with self.subTest(record=record):
                self.assertEqual(self.read(record, start=record[:10])[0][1:], expected)

    def test_mnd_zero_requires_matching_report(self):
        nov12 = "2025-11-12,0,0,,0,https://www.mnd.gov.tw/news/plaact/85087"
        nov13 = "2025-11-13,0,0,,0,https://www.mnd.gov.tw/news/plaact/85089"
        rows = self.read(nov12, nov13, start="2025-11-12")
        self.assertEqual([row[3:5] for row in rows], [[0, 0], [0, 0]])
        with self.assertRaises(ValueError):
            self.read(nov12.replace("85087", "85089"), start="2025-11-12")
        self.assertEqual(self.read(nov12.replace(",,", ",2,"), start="2025-11-12")[0][3], 2)

    def test_invalid_data(self):
        for records in [(), (FIRST, FIRST), (FIRST, FIRST.replace("01-01", "01-03")), (FIRST.replace("24", "-1"),),
                        (FIRST.replace("15", "25"),), (FIRST.replace("24", ""),), (FIRST.replace("4,,", ",,"),),
                        (FIRST.replace("80876", "x"),), (FIRST.replace("2023", "2026"),)]:
            with self.subTest(records=records), self.assertRaises(ValueError):
                self.read(*records)
        with self.assertRaises(ValueError):
            self.read(FIRST.replace("2023", "2026"), start="2026-01-01")
        with patch("feeds._get", return_value=b"<html>"), self.assertRaises(ValueError):
            feeds.daily()


class ClosingRateTests(unittest.TestCase):
    def read(self, records):
        html = '<table class="rwd-table"><tr><th>標題(日期)</th><th>NTD/USD</th></tr>'
        for day, rate in records:
            html += f'<tr><td data-th="標題(日期)"><span>{day}</span></td><td data-th="NTD/USD"><span>{rate}</span></td></tr>'
        with patch("feeds._get", return_value=(html + "</table>").encode()), patch("feeds.FX_ROWS", 2):
            return feeds.fx()

    def test_order_and_validation(self):
        latest = ("2026/12/24", "33.043")
        prior = ("2026/12/23", "33.096")
        self.assertEqual(self.read([latest, prior]), [["2026-12-23", 33.096], ["2026-12-24", 33.043]])
        for records in [[latest], [latest, latest], [prior, latest], [latest, ("2026/12/23", "0.000")], [latest, ("2026/12/23", "")], [latest, ("2026/02/30", "32.123")]]:
            with self.subTest(records=records), self.assertRaises(ValueError):
                self.read(records)
        with patch("feeds._get", return_value=b""), self.assertRaises(ValueError):
            feeds.fx()


class CircularTests(unittest.TestCase):
    url = "https://lmalloyds.com/wp-content/uploads/2026/09/JWLA-035-Black-Sea.pdf"
    html = f'The current listed areas are linked below:</p><p><a href="{url}"><strong>JWLA-035</strong></a></p>'
    cover = "Date 16th September 2026\nCircular reference JWLA-035\nDeleted: Taiwan\nJoint War Committee Circular\f"
    listing = "JWLA-035\nJWC Listed Areas\nEurope\nDefinitions:\nJoint War Committee Circular\f"

    def read(self, html, text, pdf=b"%PDF-1.7"):
        with patch("feeds._get", side_effect=[html.encode(), pdf]), patch("feeds.subprocess.run") as convert:
            convert.return_value.stdout = text.encode()
            return feeds.jwc()

    def test_list_excludes_change_notice(self):
        self.assertEqual(self.read(self.html, self.cover + self.listing), {"date": "2026-09-16", "code": "JWLA-035", "url": self.url, "taiwan": False})
        self.assertTrue(self.read(self.html, self.cover + self.listing.replace("Europe", "TAIWAN Strait"))["taiwan"])

    def test_ambiguous_or_incomplete_source(self):
        for html in ["", self.html * 2, self.html.replace("lmalloyds.com", "example.com")]:
            with self.subTest(html=html), self.assertRaises(ValueError):
                self.read(html, self.cover + self.listing)
        for text in [self.cover, self.listing, self.cover + self.listing.replace("Definitions:", ""), self.cover + self.listing.replace("035", "034")]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.read(self.html, text)
        with self.assertRaises(ValueError):
            self.read(self.html, "", pdf=b"<html>")


class TransportTests(unittest.TestCase):
    def test_reject_redirect_and_partial_file(self):
        for url, status in [(feeds.DAILY_URL, 206), (feeds.FX_URL, 200)]:
            with patch("feeds.urlopen") as open_url, self.assertRaises(ValueError):
                response = open_url.return_value.__enter__.return_value
                response.status, response.url = status, url
                feeds.daily()
