from pathlib import Path

import numpy as np
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[1]
ALSI = ROOT / "data" / "raw" / "alsi"
PASSAGES = ROOT / "data" / "interim" / "baltic_passages.csv"
POS = ROOT / "data" / "interim" / "positions"
MATCHES = ROOT / "data" / "processed" / "cargo_matches.csv"
SUMMARY = ROOT / "data" / "processed" / "cargo_summary.json"
EVENTS = ROOT / "data" / "processed" / "discharge_events.csv"

COUNTRIES = ["PL", "LT", "FI"]
TERMINALS = {"PL": ["PLSWI", "SWINOU"], "LT": ["LTKLJ", "KLAIP"], "FI": ["FIINK", "INKOO"]}
EVENT_GWH = 300
MAX_LAG = 10
PLACEBO_RUNS = 100
WINDOWS = (1, 2, 3, 5, MAX_LAG)

def destination_country(dest):
    d = str(dest).upper().replace(" ", "").replace("_", "")
    for c, keys in TERMINALS.items():
        if any(k in d for k in keys):
            return c
    return "DE" if "MUK" in d else "?"


def season(day):
    y = day.year if day.month >= 10 else day.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def load_alsi():
    parts = []
    for c in COUNTRIES:
        d = pd.read_csv(ALSI / f"{c}.csv", parse_dates=["day"]).sort_values("day")
        d["unloaded_gwh"] = d["inv_gwh"].diff() + d["sendout_gwh"]
        parts.append(d.assign(country=c)[["day", "country", "unloaded_gwh"]])
    return pd.concat(parts, ignore_index=True)


def discharge_events(alsi, covered):
    a = alsi[alsi["day"].isin(covered)].sort_values(["country", "day"]).copy()
    a["big"] = a["unloaded_gwh"] > EVENT_GWH
    a["start"] = a["big"] & ~a.groupby("country")["big"].shift(fill_value=False)
    return a[a["start"]][["country", "day", "unloaded_gwh"]].reset_index(drop=True)


def match(imports, events, max_lag=MAX_LAG):
    events = events.assign(used=False)
    rows = []
    for _, r in imports.sort_values("day").iterrows():
        window = (events["day"] >= r["day"]) & (events["day"] <= r["day"] + pd.Timedelta(days=max_lag))
        cand = events[~events["used"] & window]
        if r["country"] in COUNTRIES:
            cand = cand[cand["country"] == r["country"]]
        row = {"ts": r["ts"], "name": r["name"], "country": r["country"],
               "event_day": pd.NaT, "event_country": None, "lag_days": np.nan}
        if len(cand):
            i = cand["day"].idxmin()
            events.at[i, "used"] = True
            row.update(event_day=events.at[i, "day"], event_country=events.at[i, "country"],
                       lag_days=(events.at[i, "day"] - r["day"]).days)
        rows.append(row)
    return pd.DataFrame(rows), events


def match_rate(imports, events, max_lag):
    m, _ = match(imports, events, max_lag)
    return m["lag_days"].notna().mean()


def shifted(imports, covered, rng):
    p = imports.copy()
    seasons = covered.map(season)
    for s, g in p.groupby(p["day"].map(season)):
        days = covered[seasons == s].to_numpy()
        i = np.searchsorted(days, g["day"].to_numpy())
        k = rng.integers(5, len(days) - 5)
        p.loc[g.index, "day"] = days[(i + k) % len(days)]
    return p


def placebo(imports, events, covered, max_lag, runs=PLACEBO_RUNS, seed=0):
    rng = np.random.default_rng(seed)
    return np.array([match_rate(shifted(imports, covered, rng), events, max_lag) for _ in range(runs)])


def main():
    covered = pd.Series(pd.to_datetime(sorted(f.stem for f in POS.glob("*.parquet"))))
    alsi = load_alsi()
    x = pd.read_csv(PASSAGES, parse_dates=["ts"])
    imports = x[x["flow"] == "import"].copy()
    imports["day"] = imports["ts"].dt.floor("D")
    imports["country"] = imports["Destination"].map(destination_country)
    n_all, n_de = len(imports), int((imports["country"] == "DE").sum())
    imports = imports[imports["country"] != "DE"]
    print(f"Laden imports: {n_all}, of which {n_de} declared Mukran and are dropped, leaving {len(imports)}\n")
    a = alsi[alsi["day"].isin(covered)]
    bal = pd.DataFrame({
        "tracked_cargoes": imports.groupby(imports["day"].map(season)).size(),
        "tracked_twh": imports.groupby(imports["day"].map(season))["cargo_gwh"].sum() / 1000,
        "alsi_unloaded_twh": a.groupby(a["day"].map(season))["unloaded_gwh"].sum() / 1000,
    }).round(1)
    bal["ratio"] = (bal["tracked_twh"] / bal["alsi_unloaded_twh"]).round(2)
    print("Energy balance, PL + LT + FI, days with AIS coverage:")
    print(bal.to_string(), "\n")

    events0 = discharge_events(alsi, covered)
    events0.to_csv(EVENTS, index=False)
    m, events = match(imports, events0)
    MATCHES.parent.mkdir(parents=True, exist_ok=True)
    m.to_csv(MATCHES, index=False)

    hit = m["lag_days"].notna()
    print(f"Tracked cargoes matched to a discharge within {MAX_LAG} days: "
          f"{int(hit.sum())}/{len(m)} ({hit.mean():.0%})")
    print(m.groupby("country")["lag_days"].agg(
        cargoes="size", matched="count", median_lag="median").to_string(), "\n")
    print("Lag from straits to discharge (days):")
    print(m["lag_days"].value_counts().sort_index().astype(int).to_string(), "\n")
    print(f"ALSI discharge events preceded by a tracked crossing: "
          f"{int(events['used'].sum())}/{len(events)} ({events['used'].mean():.0%})")
    print(events.groupby("country")["used"].agg(events="size", matched="sum").to_string(), "\n")

    known = imports[imports["country"] != "?"]
    summary = {"winters": int(imports["day"].map(season).nunique()), "laden_imports": n_all,
               "dropped_mukran": n_de, "sample": len(imports), "known": len(known), "windows": {}}
    print(f"Placebo: each winter's crossing dates shifted together, {PLACEBO_RUNS} runs")
    for lag in WINDOWS:
        real, p = match_rate(imports, events0, lag), placebo(imports, events0, covered, lag)
        real_k, p_k = match_rate(known, events0, lag), placebo(known, events0, covered, lag)
        lo, hi = np.percentile(p, [2.5, 97.5])
        print(f"  0-{lag:>2} days: all {real:.0%} vs placebo {p.mean():.0%} ({lo:.0%}-{hi:.0%}) | "
              f"known destination {real_k:.0%} vs placebo {p_k.mean():.0%}")
        summary["windows"][lag] = {"real": round(real, 3), "placebo": round(p.mean(), 3),
                                   "placebo_lo": round(lo, 3), "placebo_hi": round(hi, 3),
                                   "known": round(real_k, 3), "known_placebo": round(p_k.mean(), 3)}
    SUMMARY.write_text(json.dumps(summary, indent=2))
    print(f"\nWrote {SUMMARY}")


if __name__ == "__main__":
    main()