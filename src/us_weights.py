import os
import sys

import pandas as pd
import requests

API = "https://api.eia.gov/v2/natural-gas/cons/sum/data/"
YEAR = 2009
PROCESSES = ["VRS", "VCS"]
CITY_STATES = {
    "east": {"new_york": ["NY", "NJ", "CT"], "boston": ["MA", "RI", "NH", "VT", "ME"], "philadelphia": ["PA", "DE"], "washington": ["DC", "MD", "VA", "WV"], "atlanta": ["GA", "FL", "SC", "NC"], "columbus": ["OH"]},
    "midwest": {"chicago": ["IL", "IN", "WI"], "detroit": ["MI"], "minneapolis": ["MN", "IA"], "st_louis": ["MO"], "nashville": ["TN", "KY"]},
    "south_central": {"houston": ["TX"], "dallas": ["TX"], "oklahoma_city": ["OK", "KS", "AR"], "new_orleans": ["LA", "MS", "AL"]},
    "mountain": {"denver": ["CO", "WY", "MT"], "salt_lake_city": ["UT", "ID", "NV"], "phoenix": ["AZ", "NM"], "omaha": ["NE", "SD", "ND"]},
    "pacific": {"los_angeles": ["CA"], "san_francisco": ["CA"], "seattle": ["WA"], "portland": ["OR"]},
}

def fetch(key):
    params = {"api_key": key, "frequency": "annual", "data[0]": "value", "facets[process][]": PROCESSES, "start": str(YEAR), "end": str(YEAR), "length": 5000}
    try:
        r = requests.get(API, params=params, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        status = getattr(e.response, "status_code", None) or type(e).__name__
        raise RuntimeError(f"EIA request failed ({status})") from None
    return pd.DataFrame(r.json()["response"]["data"])

def weights(raw):
    raw = raw[raw["duoarea"].str.fullmatch(r"S[A-Z]{2}")]
    if set(raw["units"]) != {"MMCF"}:
        raise ValueError(f"unexpected units {sorted(set(raw['units']))}")
    states = [s for cities in CITY_STATES.values() for ss in cities.values() for s in ss]
    count = pd.Series(states).value_counts()
    if len(count) != 49:
        raise ValueError(f"expected 48 states plus DC got {len(count)}")
    raw = raw[raw["duoarea"].str[1:].isin(count.index)]
    if len(raw) != 98 or raw.duplicated(["duoarea", "process"]).any():
        raise ValueError(f"expected 98 rows, got {len(raw)}")
    values = pd.to_numeric(raw["value"], errors="coerce")
    if values.isna().any():
        raise ValueError(f"missing values for {sorted(raw.loc[values.isna(), 'duoarea'])}")
    use = raw.assign(value=values).groupby("duoarea")["value"].sum()
    rows = [{"region": region, "city": city, "mmcf": sum(use["S" + s] / count[s] for s in ss)} for region, cities, in CITY_STATES.items() for city, ss in cities.items()]
    df = pd.DataFrame(rows)
    total = df.groupby("region")["mmcf"].transform("sum")
    df["city_weight"] = df["mmcf"] / total
    df["region_weight"] = total / df["mmcf"].sum()
    return df

def main():
    key = os.environ.get("EIA_KEY")
    if not key:
        sys.exit("EIA_KEY is not set")
    df = weights(fetch(key))
    print(df.round(4).to_string(index=False))
    print()
    print(df.groupby("region")["region_weight"].first().round(4).to_string())

if __name__ == "__main__":
    main()