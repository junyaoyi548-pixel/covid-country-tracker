# COVID-19 Country Tracker

A Streamlit app that shows daily or cumulative COVID-19 cases and deaths for the
countries you choose, using the Johns Hopkins CSSE data.

## Run it

```
pip install -r requirements.txt
streamlit run capstone.py
```

The app opens at http://localhost:8501. It downloads the data from GitHub, so it
needs an internet connection.

## Use it

1. Add countries in the sidebar (type to search, up to 8).
2. Choose confirmed cases or deaths.
3. Choose daily or cumulative counts.
4. Optional: 7-day average, rate per 100,000 people, one panel per country,
   logarithmic scale, date range.
5. Hover over the chart for exact values. The other tabs give a single-day
   report, the full table with a CSV download, instructions, and methods.

## Files

| File | Purpose |
|---|---|
| `capstone.py` | The Streamlit app |
| `covid_data.py` | Downloads and cleans the data |
| `test_capstone.py` | Tests: `pip install pytest`, then `pytest` |
| `requirements.txt` | Packages needed |
| `.streamlit/config.toml` | Colour theme |

## Data

[CSSE COVID-19 time series](https://github.com/CSSEGISandData/COVID-19/tree/master/csse_covid_19_data/csse_covid_19_time_series),
22 January 2020 to 9 March 2023 (Johns Hopkins ended updates on that date).
The cleaning steps are described in the app's *Data and methods* tab.
