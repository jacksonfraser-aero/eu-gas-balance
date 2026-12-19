from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POS = ROOT / "data" / "interim" / "positions"
FLEET = ROOT / "data" / "interim" / "lng_fleet.csv"
PASSAGES = ROOT / "data" / "interim" / "baltic_passages.csv"
DAILY = ROOT / "data" / "processed" / "baltic_lng_daily.csv"

LON_GATE, LAT_SOUND, LON_EAST = 12.3, 55.5, 13.0
MIN_GAP = pd.Timedelta("48h")
MWH_PER_M3 = 6.3
LOAD_FACTOR = 0.95


def capacity_m3(length):
    return np.select([length >= 290, length >= 280, length >= 250],
                     [174_000, 155_000, 125_000], 60_000)


def load_tracks(mmsis):
    cols = ["MMSI", "ts", "Latitude", "Longitude", "Draught", "Destination"]
    parts = []
    for f in sorted(POS.glob("*.parquet")):
        d = pd.read_parquet(f, columns=cols)
        parts.append(d[d["MMSI"].isin(mmsis)])
    return pd.concat(parts, ignore_index=True).sort_values(["MMSI", "ts"])


def crossings(t):
    t = t.copy()
    t["inside"] = (((t["Longitude"] >= LON_GATE) & (t["Latitude"] <= LAT_SOUND))
                    | (t["Longitude"] >= LON_EAST)).astype(int)
    t["change"] = t.groupby("MMSI")["inside"].diff()
    x = t[t["change"].abs() == 1].copy()
    x["direction"] = np.where(x["change"] == 1, "into_baltic", "out_of_baltic")
    x = x.sort_values(["MMSI", "direction", "ts"])
    gap = x.groupby(["MMSI", "direction"])["ts"].diff()
    return x[gap.isna() | (gap > MIN_GAP)].drop(columns=["inside", "change"])


def classify(x, fleet):
    x = x.merge(fleet[["MMSI", "name", "length", "draught_p10", "draught_p90"]],
                on="MMSI", how="left")
    span = x["draught_p90"] - x["draught_p10"]
    mid = x["draught_p10"] + span / 2
    x["laden"] = np.select(
        [x["Draught"].isna() | (span < 1.0), x["Draught"] >= mid],
        ["unknown", "laden"], "ballast")
    x["cargo_gwh"] = np.where(x["laden"] == "laden",
                              capacity_m3(x["length"]) * LOAD_FACTOR * MWH_PER_M3 / 1000, 0.0)
    return x


def daily_series(x, days):
    d = x[(x["direction"] == "into_baltic") & (x["laden"] == "laden")]
    s = d.groupby(d["ts"].dt.floor("D")).agg(
        laden_arrivals=("MMSI", "size"), cargo_gwh=("cargo_gwh", "sum"))
    s = s.reindex(days, fill_value=0)
    s.index.name = "day"
    return s


def main():
    fleet = pd.read_csv(FLEET)
    tracks = load_tracks(set(fleet["MMSI"]))
    x = classify(crossings(tracks), fleet)
    x.to_csv(PASSAGES, index=False)

    days = pd.to_datetime(sorted(f.stem for f in POS.glob("*.parquet")))
    DAILY.parent.mkdir(parents=True, exist_ok=True)
    s = daily_series(x, days)
    s.to_csv(DAILY)

    pd.set_option("display.width", 200)
    print(f"{len(tracks):,} fleet positions, {len(x)} passages -> {PASSAGES}\n")
    print(pd.crosstab(x["direction"], x["laden"], margins=True).to_string(), "\n")

    m = s.groupby(s.index.to_period("M")).agg(
        days=("laden_arrivals", "size"), arrivals=("laden_arrivals", "sum"),
        twh=("cargo_gwh", lambda g: round(g.sum() / 1000, 1)))
    print("Laden arrivals into the Baltic by month:")
    print(m.to_string(), "\n")

    recent = x[(x["direction"] == "into_baltic") & (x["laden"] == "laden")].sort_values("ts").tail(10)
    print(recent[["ts", "name", "Draught", "draught_p10", "draught_p90", "Destination"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()