"""Load and clean the JHU CSSE COVID-19 global time series.

No Streamlit code lives here, so every step can be tested on its own
(see test_capstone.py).

Source: https://github.com/CSSEGISandData/COVID-19
"""
import pandas as pd

BASE_URL = ("https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/"
            "csse_covid_19_data")
FILES = {
    "cases": "csse_covid_19_time_series/time_series_covid19_confirmed_global.csv",
    "deaths": "csse_covid_19_time_series/time_series_covid19_deaths_global.csv",
    "lookup": "UID_ISO_FIPS_LookUp_Table.csv",
}
ID_COLUMNS = ["Province/State", "Country/Region", "Lat", "Long"]

# Rows in the "Country/Region" column that are ships, events or have no
# resident population, so they are not offered as countries.
NOT_COUNTRIES = ["Antarctica", "Diamond Princess", "MS Zaandam",
                 "Summer Olympics 2020", "Winter Olympics 2022"]

# CSSE spellings that are hard to find in an alphabetical list
RENAME = {"US": "United States", "Taiwan*": "Taiwan",
          "Korea, South": "South Korea", "Korea, North": "North Korea",
          "Burma": "Myanmar (Burma)"}

# Territories that CSSE counts inside a country, but whose residents are NOT in
# that country's own row of the population table. They must be added to the
# denominator so that rates compare like with like. (For Australia and Canada
# the national row already equals the sum of the provinces.)
TERRITORY_COUNTRIES = ["Denmark", "France", "Netherlands", "New Zealand",
                       "United Kingdom"]
CHINA_SARS = ["Hong Kong", "Macau"]
# "Channel Islands" repeats Guernsey + Jersey and has no cases of its own
DUPLICATE_TERRITORIES = ["Channel Islands"]


def load_raw(base: str = BASE_URL) -> dict[str, pd.DataFrame]:
    """Read the two time-series files and the population table."""
    return {name: pd.read_csv(f"{base}/{path}") for name, path in FILES.items()}


def country_cumulative(raw: pd.DataFrame) -> pd.DataFrame:
    """Raw wide file -> cumulative counts, one row per day, one column per country.

    Some countries are split over several rows (China has 34, one per province),
    so rows are summed within each country.
    """
    missing = set(ID_COLUMNS) - set(raw.columns)
    if missing:
        raise ValueError(f"CSSE file layout changed; missing columns: {missing}")
    dates = [c for c in raw.columns if c not in ID_COLUMNS]
    cum = raw.groupby("Country/Region")[dates].sum().T
    cum.index = pd.to_datetime(cum.index, format="%m/%d/%y")
    cum.index.name = "Date"
    cum = cum.sort_index()
    cum = cum.drop(columns=NOT_COUNTRIES, errors="ignore").rename(columns=RENAME)
    return cum[sorted(cum.columns)]


def daily_new(cum: pd.DataFrame) -> pd.DataFrame:
    """Day-to-day change in the cumulative count.

    * The first date has no previous day, so it is missing, not "all cases new".
    * A negative change means the country revised its total downwards. A negative
      number of new cases is impossible, so that day is set to missing. The
      cumulative series is left exactly as published.
    """
    change = cum.diff()
    return change.mask(change < 0)


def corrections(cum: pd.DataFrame) -> pd.DataFrame:
    """List every downward revision that daily_new() sets to missing."""
    change = cum.diff().rename_axis(columns="Country").stack()
    change = change[change < 0].astype(int)
    return change.rename("Change in total").reset_index()


def seven_day_average(daily: pd.DataFrame) -> pd.DataFrame:
    """Trailing 7-day mean; needs at least 4 reported days in the window."""
    return daily.rolling(7, min_periods=4).mean()


def population(lookup: pd.DataFrame, raw_cases: pd.DataFrame) -> pd.Series:
    """Population matching the area that each country's counts cover."""
    national = (lookup[lookup["Province_State"].isna()]
                .set_index("Country_Region")["Population"])
    provinces = lookup[lookup["Province_State"].notna() & lookup["Admin2"].isna()]
    counted = set(zip(raw_cases["Country/Region"], raw_cases["Province/State"]))

    pop = national.copy()
    for row in provinces.itertuples():
        country, area = row.Country_Region, row.Province_State
        is_extra = (country in TERRITORY_COUNTRIES
                    or (country == "China" and area in CHINA_SARS))
        if (is_extra and (country, area) in counted
                and area not in DUPLICATE_TERRITORIES
                and pd.notna(row.Population)):
            pop[country] += row.Population
    return pop.drop(NOT_COUNTRIES, errors="ignore").rename(RENAME).dropna()


def per_100k(counts: pd.DataFrame, pop: pd.Series) -> pd.DataFrame:
    return counts.div(pop.reindex(counts.columns), axis=1) * 100_000


def build(raw: dict[str, pd.DataFrame]) -> dict:
    """Run the full cleaning pipeline."""
    data = {"population": population(raw["lookup"], raw["cases"])}
    for measure in ("cases", "deaths"):
        cum = country_cumulative(raw[measure])
        daily = daily_new(cum)
        data[measure] = {"cumulative": cum, "daily": daily,
                         "average": seven_day_average(daily),
                         "corrections": corrections(cum)}
    return data
