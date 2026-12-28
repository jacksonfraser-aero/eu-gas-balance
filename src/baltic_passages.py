from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POS = ROOT / "data" / "interim" / "positions"
FLEET = ROOT / "data" / "interim" / "lng_fleet.csv"
PASSAGES = ROOT / "data" / "interim" / "baltic_passages.csv"
DAILY = ROOT / "data" / "processed" / "baltic_lng_daily.csv"

LON_GATE, LAT_SOUND, LON_EAST = 12.3, 55.5, 13.0
MIN_STAY = pd.Timedelta("12h")
MIN_GAP = pd.Timedelta("48h")
MAX_SILENCE = pd.Timedelta("24h")
MWH_PER_M3 = 6.6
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


def transitions(t):
    t = t.copy()
    t["inside"] = (((t["Longitude"] >= LON_GATE) & (t["Latitude"] <= LAT_SOUND))
                   | (t["Longitude"] >= LON_EAST)).astype(int)
    g = t.groupby("MMSI")
    t["change"] = g["inside"].diff()
    t.loc[g["ts"].diff() > MAX_SILENCE, "change"] = np.nan
    x = t[t["change"].abs() == 1].copy()
    x["direction"] = np.where(x["change"] == 1, "into_baltic", "out_of_baltic")
    return x.drop(columns=["inside", "change"]).sort_values(["MMSI", "ts"])


def debounce(x):
    keep = []
    for _, g in x.groupby("MMSI"):
        stack = []
        for i, ts, d in zip(g.index, g["ts"], g["direction"]):
            if stack and stack[-1][2] != d and ts - stack[-1][1] < MIN_STAY:
                stack.pop()
            else:
                stack.append((i, ts, d))
        keep += [i for i, _, _ in stack]
    x = x.loc[keep].sort_values(["MMSI", "direction", "ts"])
    gap = x.groupby(["MMSI", "direction"])["ts"].diff()
    return x[gap.isna() | (gap > MIN_GAP)].sort_values(["MMSI", "ts"])


def classify(x, fleet):
    x = x.merge(fleet[["MMSI", "name", "length", "draught_p10", "draught_p90"]],
                on="MMSI", how="left")
    span = x["draught_p90"] - x["draught_p10"]
    mid = x["draught_p10"] + span / 2
    x["laden"] = np.select(
        [x["Draught"].isna() | (span < 1.0), x["Draught"] >= mid],
        ["unknown", "laden"], "ballast")
    return x


def flows(x):
    x = x.sort_values(["MMSI", "ts"]).copy()
    g = x.groupby("MMSI")
    prev_dir, prev_laden = g["direction"].shift(), g["laden"].shift()
    x["days_since_prev"] = ((x["ts"] - g["ts"].shift()).dt.total_seconds() / 86400).round(1)

    into, out = x["direction"] == "into_baltic", x["direction"] == "out_of_baltic"
    after_entry = prev_dir == "into_baltic"
    x["flow"] = np.select(
        [into & (x["laden"] == "laden"),
         out & after_entry & (prev_laden == "laden"),
         out & after_entry & (prev_laden == "ballast") & (x["laden"] == "laden")],
        ["import", "post_discharge", "export"], "other")
    x["cargo_gwh"] = np.where(x["flow"].isin(["import", "export"]),
                              capacity_m3(x["length"]) * LOAD_FACTOR * MWH_PER_M3 / 1000, 0.0)
    return x


def daily_series(x, days):
    x = x.assign(day=x["ts"].dt.floor("D"))
    cols = {}
    for f in ("import", "export"):
        d = x[x["flow"] == f].groupby("day").agg(n=("MMSI", "size"), gwh=("cargo_gwh", "sum"))
        cols[f"{f}_cargoes"], cols[f"{f}_gwh"] = d["n"], d["gwh"]
    s = pd.DataFrame(cols).reindex(days).fillna(0)
    s.index.name = "day"
    return s


def main():
    fleet = pd.read_csv(FLEET)
    tracks = load_tracks(set(fleet["MMSI"]))
    x = flows(classify(debounce(transitions(tracks)), fleet))
    x.to_csv(PASSAGES, index=False)

    days = pd.to_datetime(sorted(f.stem for f in POS.glob("*.parquet")))
    DAILY.parent.mkdir(parents=True, exist_ok=True)
    s = daily_series(x, days)
    s.to_csv(DAILY)

    pd.set_option("display.width", 200)
    print(f"{len(tracks):,} fleet positions, {len(x)} passages -> {PASSAGES}\n")
    print(pd.crosstab(x["direction"], x["flow"], margins=True).to_string(), "\n")

    m = s.groupby(s.index.to_period("M")).agg(
        days=("import_cargoes", "size"),
        imports=("import_cargoes", "sum"), import_twh=("import_gwh", lambda g: round(g.sum() / 1000, 1)),
        exports=("export_cargoes", "sum"), export_twh=("export_gwh", lambda g: round(g.sum() / 1000, 1)))
    print(m.astype({"imports": int, "exports": int}).to_string(), "\n")

    print("Export voyages:")
    print(x[x["flow"] == "export"][["ts", "name", "Draught", "days_since_prev", "Destination"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()