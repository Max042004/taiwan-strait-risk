# Taiwan Strait Risk Monitor

[Open the dashboard](https://max042004.github.io/taiwan-strait-risk/) · [Snapshot](https://max042004.github.io/taiwan-strait-risk/data.json) · [Refresh runs](https://github.com/Max042004/taiwan-strait-risk/actions/workflows/pages.yml)

A Traditional Chinese public dashboard for civilian situational awareness. The percentages interpolate prediction-market prices. They have no demonstrated calibration to the onset of war. Military activity, economic and travel observations stay separate from the pricing model. They have no validated weights for predicting an attack. For emergencies follow local official instructions.

## Data and timing

GitHub Actions schedules a rebuild at minutes 07, 22, 37 and 52 each hour, on pushes to main and on manual dispatch. Runs may be delayed. [GitHub disables public schedules after 60 days of repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Check the reported timestamps and re-enable the workflow from Actions if disabled.

The browser checks for a newer snapshot every minute. It subscribes to the [public market stream](https://docs.polymarket.com/market-data/realtime-data) for YES quotes, accepts uncrossed books with spreads up to ten percentage points and selects the midpoint. When disconnected it uses valid [Gamma](https://docs.polymarket.com/market-data/market-details) snapshots for at most 45 minutes. Each collector retries one timeout. On failure, the previous published observation is retained if available and marked unavailable. Failed market snapshots are not used as fresh quotes.

| Input | Interpretation |
| --- | --- |
| [Polymarket](https://polymarket.com/) | Territorial offensive and enforced blockade have distinct, overlapping settlement criteria. Never add them. |
| [Taiwan Strait Watch](https://taiwanstraitwatch.org/data/) | Daily aircraft, reported crossings or ADIZ entries, naval and official ship counts. |
| [Taoyuan airport](https://data.gov.tw/dataset/26194) | Daily estimated departures and cancellations, grouped by scheduled time, destination, terminal and gate. No cause attribution. |
| [Kaohsiung port](https://data.gov.tw/dataset/16826) | Rolling 24-hour arrivals and departures, excluding berth shifts. No vessel IDs published. |
| [Central bank](https://www.cbc.gov.tw/tw/lp-645-1.html) | NTD per USD at close, change over five trading days. |
| [US](https://cadataapi.state.gov/api/TravelAdvisories) and [Japan](https://www.anzen.mofa.go.jp/info/pcinfectionspothazardinfo_008.html) | Travel advisories alone do not establish staff departures. |
| [JWC](https://lmalloyds.com/specialist-areas/underwriting/listed-areas/) | Literal Taiwan name check in the listed areas. No geographic intersection or insurance premium inference. |
| [Coast Guard](https://www.cga.gov.tw/GipOpen/wSite/lp?ctNode=650&mp=9997) | Keyword-filtered headlines for human verification. |

## Reproduction

Use Python 3.11+, Node 22.4+ with WebSocket support, and Poppler pdftotext for JWC. No service tokens are required.

```sh
python3 -m unittest
node --test test-model.mjs
python3 collect.py
node probe.mjs
python3 -m http.server 8000 --directory site --bind 127.0.0.1
```

The monitor linearly interpolates cumulative hazard between today and each unexpired contract deadline in calendar days. It never extrapolates beyond the last expiry or prices an inverted curve. For the next contract cycle, verify resolution rules and update DEADLINES and SERIES in collect.py, the maturity inputs and links in site/app.mjs and site/index.html, then rerun tests. A fixed 365-day horizon becomes unavailable when the last maturity is closer than 365 days.

The 180-day activity screen compares each observation with its prior sample mean plus two sample standard deviations. Historical tests compare weekly activity transitions against a constant historical frequency on later calendar years. Neither backtest measures war-onset accuracy. See the dashboard for the sources, rolling-window sensitivities and event definitions.

## Attribution

Daily observations compiled by Taiwan Strait Watch from the ROC Ministry of National Defense and, before October 2023, the Taiwan ADIZ Violations Database by Gerald C. Brown and Ben Lewis. Compilation licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project selects records from 2023 onward, corrects two blank ship counts to zero per MND reports [85087](https://www.mnd.gov.tw/news/plaact/85087) and [85089](https://www.mnd.gov.tw/news/plaact/85089), and derives rolling statistics. Other original data retain their respective terms.
