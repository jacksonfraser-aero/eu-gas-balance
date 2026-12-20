import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POS = ROOT / "data" / "interim" / "positions"
FLEET = ROOT / "data" / "interim" / "lng_fleet.csv"
PASSAGES = ROOT / "data" / "interim" / "baltic_passages.csv"
ALSI = ROOT / "data" / "raw" / "alsi"
OUT = ROOT / "web" / "data" / "ships.json"
T0 = pd.Timestamp("2024-11-01")
BOX = (3.0, 31.0, 53.0, 66.0)
STEP = "30min"
GAP = pd.Timedelta(hours=3)
UNLOAD_GWH = 300
TERMINALS = {
    "PL": {"name": "Swinoujscie", "lat": 53.91, "lon": 14.27},
    "LT": {"name": "Klaipeda", "lat": 55.68, "lon": 21.12},
    "FI": {"name": "Inkoo", "lat": 60.04, "lon": 24.00},
}


def minutes(ts):
    return ((ts - T0) / pd.Timedelta(minutes=1)).astype(int)


def load_positions(fleet):
    lon0, lon1, lat0, lat1 = BOX
    parts = []
    for f in sorted(POS.glob("*.parquet")):
        p = pd.read_parquet(f, columns=["ts", "MMSI", "Latitude", "Longitude", "Draught"])
        p = p[p["MMSI"].isin(fleet.index)]
        p = p[p["Longitude"].between(lon0, lon1) & p["Latitude"].between(lat0, lat1)]
        parts.append(p)
    p = pd.concat(parts, ignore_index=True)
    p["ts"] = pd.to_datetime(p["ts"])
    p["slot"] = p["ts"].dt.floor(STEP)
    return p.sort_values("ts").drop_duplicates(["MMSI", "slot"])


def tracks(p, fleet):
    out = []
    for mmsi, g in p.groupby("MMSI"):
        r = fleet.loc[mmsi]
        mid = (r["draught_p10"] + r["draught_p90"]) / 2
        known = (r["draught_p90"] - r["draught_p10"]) >= 1
        state = np.where(g["Draught"].isna() | (not known), -1, (g["Draught"] >= mid).astype(int))
        g = g.assign(state=state, t=minutes(g["ts"]))
        segs = []
        for _, s in g.groupby((g["ts"].diff() > GAP).cumsum()):
            if len(s) > 1:
                segs.append([[int(t), round(float(x), 3), round(float(y), 3), int(k)]
                             for t, x, y, k in zip(s["t"], s["Longitude"], s["Latitude"], s["state"])])
        if segs:
            out.append({"mmsi": int(mmsi), "name": str(r["name"]), "length": float(r["length"]), "segments": segs})
    return out


def unloadings():
    events = []
    for c in TERMINALS:
        a = pd.read_csv(ALSI / f"{c}.csv", parse_dates=["day"]).groupby("day")[["inv_gwh", "sendout_gwh"]].sum()
        a = a.loc["2024-10-01":]
        u = a["inv_gwh"].diff() + a["sendout_gwh"]
        big = u > UNLOAD_GWH
        start = big & ~big.shift(1, fill_value=False)
        run = start.cumsum()
        sums = u[big].groupby(run[big]).sum()
        for day, gwh in zip(u.index[start], sums):
            events.append({"terminal": c, "t": int((day - T0) / pd.Timedelta(minutes=1)), "gwh": round(float(gwh))})
    return events


def main():
    fleet = pd.read_csv(FLEET)
    fleet = fleet[fleet["is_lng"].astype(bool)].set_index("MMSI")
    p = load_positions(fleet)
    tr = tracks(p, fleet)

    ps = pd.read_csv(PASSAGES, parse_dates=["ts"])
    ps["t"] = minutes(ps["ts"])
    ps["cargo_gwh"] = ps["cargo_gwh"].fillna(0).round(0)
    cols = ["MMSI", "name", "t", "direction", "flow", "cargo_gwh", "Latitude", "Longitude"]
    passages = ps[cols].rename(columns=str.lower).round({"latitude": 3, "longitude": 3}).to_dict("records")

    d = {"t0": str(T0.date()), "terminals": TERMINALS, "ships": tr,
         "passages": passages, "unloadings": unloadings()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, separators=(",", ":"), allow_nan=False, default=lambda o: o.item()))

    n_pts = sum(len(s) for x in tr for s in x["segments"])
    n_seg = sum(len(x["segments"]) for x in tr)
    print(f"Fleet {len(fleet)}, ships with tracks in box {len(tr)}, segments {n_seg}, points {n_pts}")
    print(f"Passages {len(passages)}, unloadings {len(d['unloadings'])}")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()