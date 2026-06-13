# Meta Platforms — KPI & Valuation Dashboard

A financial dashboard built to monitor Meta's core business metrics and valuation ratios before making personal investment decisions. Data is pulled directly from the SEC EDGAR API — the same primary source used by professional analysts — with no dependency on paid third-party APIs.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-red)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Motivation

I built this to support my own investment research into Meta Platforms. Rather than relying on financial websites or paid data providers, I wanted a tool that pulls from official filings and lets me track the metrics that actually matter for evaluating the business over time.

---

## Features

- **Financial KPIs** — Revenue, Operating Margin, CAPEX, Free Cash Flow (via SEC EDGAR)
- **User metrics** — DAU, MAU, DAU/MAU engagement ratio, ARPU
- **Valuation ratios** — P/E, P/S, EV/EBITDA, P/B, FCF Yield with live price via yfinance
- **Historical trends** — all metrics plotted from 2020 to present
- **YoY comparisons** — delta indicators on every KPI card
- **24h data cache** — avoids redundant API calls on every page reload

---

## Stack

| Tool | Purpose |
|---|---|
| Python | Core language |
| Streamlit | Dashboard framework |
| Plotly | Interactive charts |
| Requests | SEC EDGAR API calls |
| Pandas | Data transformation |
| yfinance | Live stock price |

---

## Data Sources

| Metric | Source | Update frequency |
|---|---|---|
| Revenue, CAPEX, FCF, Operating Margin | SEC EDGAR (10-K filings via XBRL) | Automatic — daily cache |
| DAU, MAU, ARPU | Meta Investor Relations (quarterly press releases) | Manual — 4x per year |
| EPS, Shares, D&A, Equity | Meta 10-K annual report | Manual — once per year |
| Current stock price | yfinance | Real-time (5min cache) |

Financial data is sourced directly from the SEC EDGAR XBRL API (`data.sec.gov`), which contains the structured data from Meta's official 10-K filings. DAU, MAU and ARPU are operational metrics not available in structured format anywhere for free — they are manually updated from Meta's quarterly earnings press releases, which takes about 5 minutes per quarter.

---

## Getting Started

```bash
pip install streamlit plotly pandas requests yfinance
streamlit run meta_dashboard_sec.py
```

One thing to update before running — the SEC requires an identifying User-Agent on all API requests:
```python
SEC_HEADERS = {"User-Agent": "Your Name your@email.com"}
```

---

## Project Structure

```
meta-kpi-dashboard/
│
├── meta_dashboard_sec.py   # main dashboard
└── README.md
```

---

## Maintenance

The dashboard is designed to be low-maintenance:

- **Financial data** (Revenue, CAPEX, FCF, Margins) updates automatically via SEC EDGAR
- **DAU/MAU/ARPU** — update the `USER_DATA` dictionary after each quarterly earnings release (February, April/May, July, October)
- **Valuation data** (EPS, Shares, D&A, Equity) — update the `VALUATION_DATA` dictionary once per year after the annual report (usually February)

---

## Disclaimer

This dashboard is for personal and educational use only. It does not constitute financial advice. Always do your own research before making investment decisions.
