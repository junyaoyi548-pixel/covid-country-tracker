"""Tests for the cleaning steps and the app.   Run with:  pytest

The tests download the CSSE files once, so they need an internet connection.
Set COVID_DATA to a local copy of the csse_covid_19_data folder to run offline.
"""
import csv
import os

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import covid_data as cd

BASE = os.environ.get("COVID_DATA", cd.BASE_URL)


@pytest.fixture(scope="session")
def raw():
    return cd.load_raw(BASE)


@pytest.fixture(scope="session")
def data(raw):
    return cd.build(raw)


# ---- rules, on small made-up inputs ---------------------------------------
def frame(values):
    return pd.DataFrame({"X": values}, index=pd.date_range("2020-01-22",
                                                           periods=len(values)))


def test_provinces_are_summed_and_ships_dropped():
    raw = pd.DataFrame({
        "Province/State": ["A", "B", None], "Lat": 0, "Long": 0,
        "Country/Region": ["Xland", "Xland", "Diamond Princess"],
        "1/22/20": [1, 2, 9], "1/23/20": [3, 5, 9]})
    out = cd.country_cumulative(raw)
    assert list(out.columns) == ["Xland"]
    assert out["Xland"].tolist() == [3, 8]


def test_daily_first_day_and_revisions_are_missing():
    daily = cd.daily_new(frame([5, 8, 6, 10]))["X"]
    assert pd.isna(daily.iloc[0]) and pd.isna(daily.iloc[2])
    assert daily.iloc[1] == 3 and daily.iloc[3] == 4


def test_seven_day_average():
    daily = cd.daily_new(frame([0, 1, 3, 6, 10, 15, 21, 28]))
    assert cd.seven_day_average(daily)["X"].iloc[-1] == 4  # mean of 1..7


# ---- checks on the real files ---------------------------------------------
@pytest.mark.parametrize("measure", ["cases", "deaths"])
def test_totals_match_an_independent_read(raw, data, measure, tmp_path):
    """Re-add every row with the csv module, without using pandas groupby."""
    path = tmp_path / "raw.csv"
    raw[measure].to_csv(path, index=False)
    totals = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = cd.RENAME.get(row["Country/Region"], row["Country/Region"])
            totals[name] = totals.get(name, 0) + int(row["3/9/23"])
    latest = data[measure]["cumulative"].iloc[-1]
    assert len(latest) == len(totals) - len(cd.NOT_COUNTRIES)
    assert all(latest[c] == totals[c] for c in latest.index)


def test_known_values(data):
    cases = data["cases"]["cumulative"].iloc[-1]
    assert cases["United States"] == 103_802_702
    assert data["deaths"]["cumulative"].iloc[-1]["United States"] == 1_123_836


@pytest.mark.parametrize("measure", ["cases", "deaths"])
def test_daily_is_never_negative_and_reconciles(data, measure):
    d = data[measure]
    assert not (d["daily"] < 0).any().any()
    # first day + daily counts + listed revisions = published final total
    revised = d["corrections"].groupby("Country")["Change in total"].sum()
    rebuilt = (d["cumulative"].iloc[0] + d["daily"].sum()
               + revised.reindex(d["daily"].columns, fill_value=0))
    assert (rebuilt == d["cumulative"].iloc[-1]).all()


def test_dates_are_complete(data):
    days = data["cases"]["cumulative"].index
    assert days.equals(pd.date_range("2020-01-22", "2023-03-09", name="Date"))


def test_population(data):
    pop = data["population"]
    assert set(data["cases"]["cumulative"].columns) <= set(pop.index)
    # mainland row + Hong Kong + Macau
    assert pop["China"] == pytest.approx(1_411_778_724 + 7_496_988 + 649_342)
    # Canada's national row already contains its provinces
    assert pop["Canada"] == pytest.approx(38_246_108, abs=1000)


# ---- the app itself -------------------------------------------------------
@pytest.fixture()
def app(monkeypatch, raw):
    monkeypatch.setattr(cd, "load_raw", lambda *a: raw)
    at = AppTest.from_file("capstone.py", default_timeout=60).run()
    assert not at.exception
    return at


def widget(items, label):
    return next(w for w in items if w.label == label)


def headings(at):
    return [h.value for h in at.subheader]


def test_app_switches_between_daily_and_cumulative(app):
    assert headings(app)[0] == "New confirmed cases per day (7-day average)"
    widget(app.radio, "Count").set_value("Cumulative").run()
    assert not app.exception
    assert headings(app)[0] == "Cumulative confirmed cases"


def test_app_adds_and_removes_countries(app):
    box = widget(app.multiselect, "Countries")
    box.set_value(["United States", "India", "Brazil"]).run()
    assert not app.exception
    colors = app.session_state["colors"]
    assert list(colors) == ["United States", "India", "Brazil"]
    # India keeps its colour after the United States is removed
    widget(app.multiselect, "Countries").set_value(["India", "Brazil"]).run()
    assert app.session_state["colors"]["India"] == colors["India"]


def test_app_with_no_country_asks_for_one(app):
    widget(app.multiselect, "Countries").set_value([]).run()
    assert not app.exception
    assert "at least one country" in app.info[0].value


@pytest.mark.parametrize("count", ["Daily", "Cumulative"])
@pytest.mark.parametrize("measure", ["cases", "deaths"])
@pytest.mark.parametrize("countries", [
    ["China"], ["North Korea", "Holy See"],
    ["France", "China", "Turkey", "Spain", "Peru", "Sweden", "Tuvalu", "Nauru"]])
def test_every_option_runs(app, count, measure, countries):
    widget(app.multiselect, "Countries").set_value(countries)
    widget(app.radio, "Count").set_value(count)
    widget(app.radio, "Measure").set_value(measure)
    app.run()
    for name in ["Per 100,000 people", "Separate panel for each country",
                 "Logarithmic scale"]:
        widget(app.toggle, name).set_value(True).run()
        assert not app.exception
    if count == "Daily":
        widget(app.toggle, "7-day average").set_value(False).run()
        assert not app.exception
