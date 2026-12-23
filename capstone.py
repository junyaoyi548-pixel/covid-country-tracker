"""COVID-19 Country Tracker - Streamlit capstone project.

Pick countries and see their daily or cumulative COVID-19 cases and deaths,
using the Johns Hopkins CSSE data.

Run with:  streamlit run capstone.py
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import covid_data as cd

MAX_COUNTRIES = 8
DEFAULT_COUNTRIES = ["United States", "United Kingdom", "India"]
# Colour-blind-checked order; a country keeps its colour while it is selected
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600",
          "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

st.set_page_config(page_title="COVID-19 Country Tracker", page_icon="🦠",
                   layout="wide")


@st.cache_data(ttl=24 * 3600, show_spinner="Downloading the CSSE data…")
def get_data() -> dict:
    return cd.build(cd.load_raw())


def assign_colors(countries: list[str]) -> dict[str, str]:
    """Give each country a colour that does not change when others come or go."""
    old = st.session_state.get("colors", {})
    colors = {c: old[c] for c in countries if c in old}
    free = [c for c in COLORS if c not in colors.values()]
    for country in countries:
        if country not in colors:
            colors[country] = free.pop(0)
    st.session_state["colors"] = colors
    return colors


def add_labels(fig: go.Figure, lines: pd.DataFrame, cumulative: bool) -> None:
    """Name up to 4 lines on the plot: at the end (cumulative) or at the peak."""
    if not 2 <= lines.shape[1] <= 4:
        return
    placed, top = [], lines.max().max()
    for country in lines.max().sort_values(ascending=False).index:
        series = lines[country].dropna()
        if series.empty or not top:
            continue
        day = series.index[-1] if cumulative else series.idxmax()
        x = (day - lines.index[0]) / (lines.index[-1] - lines.index[0])
        y = series[day] / top
        if any(abs(x - a) < 0.15 and abs(y - b) < 0.07 for a, b in placed):
            continue  # would overlap; the legend still names this line
        placed.append((x, y))
        fig.add_annotation(x=day, y=series[day], text=country, showarrow=False,
                           xanchor="left" if cumulative else "center",
                           xshift=6 if cumulative else 0,
                           yshift=0 if cumulative else 12,
                           bgcolor="rgba(255,255,255,0.8)", borderpad=1,
                           font=dict(color=INK, size=13))


def style(fig: go.Figure, y_title: str, height: int, log: bool) -> go.Figure:
    fig.update_layout(
        height=height, plot_bgcolor="white", paper_bgcolor="white",
        font=dict(color=INK, size=13), hovermode="x unified", bargap=0.1,
        margin=dict(l=10, r=110, t=50, b=10),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))
    fig.update_xaxes(showgrid=False, linecolor="#bbbbbb",
                     tickfont_color=MUTED, hoverformat="%a %d %b %Y")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont_color=MUTED,
                     title_font_color=MUTED, rangemode="tozero")
    fig.update_yaxes(title_text=y_title, col=1)
    if log:
        fig.update_yaxes(type="log", rangemode="normal", dtick=1)
    return fig


def draw_overlay(lines, colors, y_title, cumulative, log, fmt) -> go.Figure:
    """All countries on one set of axes."""
    fig = make_subplots()
    shown = lines.where(lines > 0) if log else lines
    for country in shown:
        fig.add_scatter(x=shown.index, y=shown[country], name=country,
                        mode="lines", line=dict(color=colors[country], width=2),
                        hovertemplate=f"%{{y:{fmt}}}")
    if not log:
        add_labels(fig, shown, cumulative)
    return style(fig, y_title, 520, log)


def draw_panels(bars, lines, colors, y_title, log, fmt) -> go.Figure:
    """One panel per country: bars are daily reports, the line is the trend."""
    countries = list((lines if lines is not None else bars).columns)
    n_cols = 1 if len(countries) == 1 else 2
    n_rows = -(-len(countries) // n_cols)
    fig = make_subplots(rows=n_rows, cols=n_cols, horizontal_spacing=0.08,
                        vertical_spacing=0.28 / n_rows,
                        subplot_titles=countries if n_cols > 1 else None)
    for i, country in enumerate(countries):
        where = dict(row=i // n_cols + 1, col=i % n_cols + 1)
        if bars is not None:
            y = bars[country].where(bars[country] > 0) if log else bars[country]
            fig.add_bar(x=bars.index, y=y, name="Reported that day",
                        marker=dict(color=colors[country], line_width=0),
                        opacity=0.35 if lines is not None else 0.8,
                        showlegend=i == 0 and n_cols == 1,
                        hovertemplate=f"%{{y:{fmt}}}", **where)
        if lines is not None:
            y = lines[country].where(lines[country] > 0) if log else lines[country]
            fig.add_scatter(x=lines.index, y=y, mode="lines",
                            name="7-day average" if bars is not None else "Total",
                            line=dict(color=colors[country], width=2),
                            showlegend=i == 0 and n_cols == 1,
                            hovertemplate=f"%{{y:{fmt}}}", **where)
    style(fig, y_title, 520 if n_rows == 1 else 330 * n_rows, log)
    fig.update_layout(margin_r=20)
    return fig


# --------------------------------------------------------------- header ---
st.title("🦠 COVID-19 Country Tracker")
st.write("Daily and cumulative COVID-19 cases and deaths for the countries you "
         "choose. Add countries in the sidebar, then switch between daily and "
         "cumulative counts.")

try:
    data = get_data()
except Exception as err:  # no network, GitHub down, or the file layout changed
    st.error("The data could not be downloaded from the CSSE GitHub repository. "
             "Check your internet connection and reload the page.")
    st.caption(f"Details: {err}")
    st.stop()

all_dates = data["cases"]["cumulative"].index
first_day, last_day = all_dates[0].date(), all_dates[-1].date()

# -------------------------------------------------------------- sidebar ---
with st.sidebar:
    st.header("Options")
    countries = st.multiselect(
        "Countries", list(data["population"].index.intersection(
            data["cases"]["cumulative"].columns).sort_values()),
        default=DEFAULT_COUNTRIES, max_selections=MAX_COUNTRIES,
        # Enter adds only the highlighted country, not every match
        select_all=False, filter_mode="contains",
        help=f"Type to search. Up to {MAX_COUNTRIES} countries.")
    measure = st.radio("Measure", ["cases", "deaths"], horizontal=True,
                       format_func={"cases": "Confirmed cases",
                                    "deaths": "Deaths"}.get)
    count_type = st.radio("Count", ["Daily", "Cumulative"], horizontal=True,
                          help="Daily = newly reported that day. "
                               "Cumulative = running total.")
    smooth = st.toggle("7-day average", value=True,
                       disabled=count_type == "Cumulative",
                       help="Smooths out weekends and weekly reporting. "
                            "Applies to daily counts.")
    rate = st.toggle("Per 100,000 people",
                     help="Use this to compare countries of different sizes.")
    panels = st.toggle("Separate panel for each country",
                       help="Each panel has its own vertical scale.")
    log = st.toggle("Logarithmic scale",
                    help="Equal distances are equal ratios. "
                         "Zeros cannot be drawn and are left out.")
    period = st.date_input("Date range", (first_day, last_day),
                           min_value=first_day, max_value=last_day)
    st.caption("Source: [JHU CSSE COVID-19 Data Repository]"
               "(https://github.com/CSSEGISandData/COVID-19). Johns Hopkins "
               f"stopped updating it on {last_day:%d %B %Y}.")

if not countries:
    st.info("Choose at least one country in the sidebar to begin.")
    st.stop()
if len(period) != 2:
    st.info("Choose an end date to complete the date range.")
    st.stop()

start, end = pd.Timestamp(period[0]), pd.Timestamp(period[1])
cumulative = count_type == "Cumulative"
colors = assign_colors(countries)
pop = data["population"]


def select(kind: str, what: str = measure, as_rate: bool = rate) -> pd.DataFrame:
    """Chosen countries and dates from one cleaned table."""
    table = data[what][kind][countries]
    table = cd.per_100k(table, pop) if as_rate else table
    return table.loc[start:end]


noun = "confirmed cases" if measure == "cases" else "deaths"
unit = " per 100,000 people" if rate else ""
fmt = ",.2f" if rate else ",.0f"

tab_chart, tab_day, tab_table, tab_help, tab_method = st.tabs(
    ["Chart", "Single day", "Data table", "How to use", "Data and methods"])

# ---------------------------------------------------------------- chart ---
with tab_chart:
    if cumulative:
        title = f"Cumulative {noun}{unit}"
    else:
        title = f"New {noun} per day{unit}"
        if smooth and len(countries) > 1 and not panels:
            title += " (7-day average)"
    st.subheader(title)

    y_title = noun.capitalize() + (" per 100,000" if rate else "")
    if panels or (len(countries) == 1 and not cumulative):
        bars = None if cumulative else select("daily")
        lines = select("cumulative") if cumulative else (
            select("average") if smooth else None)
        fig = draw_panels(bars, lines, colors, y_title, log, fmt)
        if len(countries) > 1:
            key = ("" if cumulative else "Bars are the counts reported each day. ")
            if smooth and not cumulative:
                key += "The line is the 7-day average. "
            st.caption(key + "Each panel has its own vertical scale, so compare "
                             "shapes and dates rather than heights.")
    else:
        kind = "cumulative" if cumulative else "average" if smooth else "daily"
        fig = draw_overlay(select(kind), colors, y_title, cumulative, log, fmt)
    fig.update_xaxes(range=[start, end])
    st.plotly_chart(fig, width="stretch")

    notes = data[measure]["corrections"]
    notes = notes[notes["Country"].isin(countries)
                  & notes["Date"].between(start, end)]
    if not cumulative and len(notes):
        with st.expander(f"{len(notes)} day(s) left blank because a country "
                         "revised its total downwards"):
            st.dataframe(notes, hide_index=True, width="stretch", column_config={
                "Date": st.column_config.DateColumn(format="D MMM YYYY"),
                "Change in total": st.column_config.NumberColumn(format="localized")})
    if "China" in countries:
        st.caption("China's figures include Hong Kong and Macau, as in the CSSE "
                   "data. Hong Kong alone makes up more than half of the cases.")

    st.subheader("Summary for the selected dates")
    summary = pd.DataFrame(index=pd.Index(countries, name="Country"))
    before = start - pd.Timedelta(days=1)
    for what in ("cases", "deaths"):
        cum = data[what]["cumulative"][countries]
        base = cum.loc[before] if before in cum.index else 0
        summary[f"{what.capitalize()} in period"] = cum.loc[end] - base
        summary[f"Total {what}"] = cum.loc[end]
    summary["Cases per 100,000"] = (
        data["cases"]["cumulative"].loc[end, countries] / pop[countries] * 1e5)
    summary["Deaths per 100,000"] = (
        data["deaths"]["cumulative"].loc[end, countries] / pop[countries] * 1e5)
    st.caption(f"Totals and rates are cumulative, as of {end:%d %B %Y}.")
    st.dataframe(summary.style.format("{:,.0f}").format(
        "{:,.1f}", subset=["Cases per 100,000", "Deaths per 100,000"]),
        width="stretch")

# ----------------------------------------------------------- single day ---
with tab_day:
    # Clamp a remembered day that falls outside a newly chosen date range
    if "day" in st.session_state:
        st.session_state["day"] = min(max(st.session_state["day"], start.date()),
                                      end.date())
    else:
        st.session_state["day"] = end.date()
    day = pd.Timestamp(st.date_input("Day", min_value=start.date(),
                                     max_value=end.date(), key="day"))
    st.subheader(f"Reported on {day:%A, %d %B %Y}")
    report = pd.DataFrame(index=pd.Index(countries, name="Country"))
    for what in ("cases", "deaths"):
        report[f"New {what}"] = data[what]["daily"].loc[day, countries]
        report[f"New {what}, 7-day average"] = data[what]["average"].loc[
            day, countries]
        report[f"Total {what}"] = data[what]["cumulative"].loc[day, countries]
    averages = [c for c in report if "average" in c]
    st.dataframe(report.style.format("{:,.0f}", na_rep="n/a")
                 .format("{:,.1f}", subset=averages, na_rep="n/a"),
                 width="stretch")
    st.caption("This table shows counts, not rates. A zero often means that nothing was reported that day, not that "
               "there were no cases. The 7-day average is the better guide. "
               "n/a marks the first date and days with a downward revision.")

# ----------------------------------------------------------- data table ---
with tab_table:
    kind = "cumulative" if cumulative else st.radio(
        "Values", ["daily", "average"], horizontal=True,
        format_func={"daily": "Reported daily counts",
                     "average": "7-day average"}.get)
    table = select(kind).sort_index(ascending=False)
    table.index = table.index.date
    table.index.name = "Date"
    digits = 2 if rate else 1 if kind == "average" else 0
    st.dataframe(table.style.format(f"{{:,.{digits}f}}", na_rep="n/a"),
                 width="stretch", height=480)
    st.download_button("Download as CSV", table.to_csv().encode("utf-8"),
                       file_name=f"covid_{measure}_{kind}.csv", mime="text/csv")

# ---------------------------------------------------------- how to use ----
with tab_help:
    st.markdown(f"""
1. **Add countries.** Click the *Countries* box in the sidebar and type a name.
   Click the × on a name to remove it. You can compare up to {MAX_COUNTRIES}.
2. **Choose a measure:** confirmed cases or deaths.
3. **Choose daily or cumulative.** *Daily* is what was newly reported each day.
   *Cumulative* is the running total since 22 January 2020.
4. **Adjust the view if you need to.**
   - *7-day average* smooths daily counts. With it off you see the raw reports.
   - *Per 100,000 people* makes large and small countries comparable.
   - *Separate panel for each country* gives each one its own scale.
   - *Logarithmic scale* helps when countries differ by a factor of 10 or more.
   - *Date range* limits everything on the page to the dates you pick.
5. **Read the chart.** Hover to see exact values. Drag to zoom in, and
   double-click to zoom back out. Click a name in the legend to hide it.
6. **Get the numbers.** *Single day* reports one date. *Data table* shows every
   day and has a CSV download.
""")

# ------------------------------------------------------ data and methods ---
with tab_method:
    n_cases = len(data["cases"]["corrections"])
    n_deaths = len(data["deaths"]["corrections"])
    st.markdown(f"""
**Source.** The [Center for Systems Science and Engineering (CSSE) at Johns
Hopkins University](https://github.com/CSSEGISandData/COVID-19/tree/master/csse_covid_19_data/csse_covid_19_time_series):
the global confirmed-case and death time series, plus the population table in
the same repository. The app downloads them directly. They cover
{first_day:%d %B %Y} to {last_day:%d %B %Y}, when Johns Hopkins ended updates.

**How the data are cleaned**

| Issue in the source | What the app does |
|---|---|
| Some countries are split into provinces or territories | Sums the rows, so each country has one total |
| Ships, Olympic Games and Antarctica are listed as countries | Leaves these five entries out |
| The files contain only running totals | Daily count = today's total minus yesterday's |
| The first date has no previous day | Its daily count is blank, not "all new" |
| Totals are sometimes revised down, giving negative daily counts ({n_cases} times for cases, {n_deaths} for deaths) | Those days are blank in the daily series and listed under the chart. Cumulative totals stay as published |
| Weekends and weekly reporting make daily counts jagged | Offers a trailing 7-day average, which needs at least 4 reported days |
| National populations leave out some territories whose cases are counted | Adds those territories to the population used for rates |

**What to keep in mind**

- These are *reported* cases. Testing varied by country and fell sharply in 2022
  as home tests spread, so true infections were higher.
- Large one-day spikes can be backlogs added all at once, not real surges.
  Examples are Turkey on 10 December 2020 (823,225 cases) and the United Kingdom
  on 31 January 2022 (848,169). The app shows them as published.
- Dates are when a case or death was reported, not when it happened.
- Recovered counts are not included. CSSE stopped tracking them in August 2021,
  and the file drops to zero on 5 August 2021.

**Citation.** Dong E, Du H, Gardner L. An interactive web-based dashboard to
track COVID-19 in real time. *Lancet Infectious Diseases* 2020;20(5):533–534.
[doi:10.1016/S1473-3099(20)30120-1](https://doi.org/10.1016/S1473-3099(20)30120-1)
""")
