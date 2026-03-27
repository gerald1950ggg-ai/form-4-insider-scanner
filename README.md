# 🔍 Form 4 Insider Trading Decoder

A Streamlit dashboard that decodes SEC Form 4 insider trading filings for any US-listed stock.

## Features
- Open market buys vs. sells vs. automated 10b5-1 plans
- Transaction timeline chart
- Insider leaderboard by dollar value
- Full filterable transactions table
- Plain-English explainers for every metric

## Run
```bash
cd projects/form-4-dashboard
source venv/bin/activate
streamlit run app.py
```

## Data Source
SEC EDGAR Form 4 filings via [edgartools](https://github.com/dgunning/edgartools) (free, no API key needed).
