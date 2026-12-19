import webbrowser
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLUSTERS = ROOT / "data" / "interim" / "vessel_clusters.csv"
AUDIT = ROOT / "labels" / "cluster_audit.csv"
URL = "https://www.marinetraffic.com/en/ais/details/ships/mmsi:{}"

LNG_CLUSTERS = [8]
SAMPLE = {8: 15, 7: 10, 1: 5}
KNOWN = ["FLEX ENTERPRISE", "FLEX AURORA", "CELSIUS CAROLINA", "GLOBAL ENERGY",
         "GORDONWATERS KNUTSEN", "GRAZYNA GESICKA", "ALCAIOS I", "GEORGIY BRUSILOV"]
COLS = ["MMSI", "name", "cluster", "length", "width", "draught_p10", "draught_p90",
        "days_seen", "sog_median"]


def build_sample(df):
    parts = [df[df["cluster"] == c].sample(min(n, int((df["cluster"] == c).sum())), random_state=1)
             for c, n in SAMPLE.items()]
    parts.append(df[df["name"].isin(KNOWN)])
    s = pd.concat(parts).drop_duplicates("MMSI")[COLS]
    return s.assign(label=pd.NA, notes=pd.NA)


def ask(s):
    s["notes"] = s["notes"].astype("object")
    todo = s.index[s["label"].isna()]
    print(f"{len(s) - len(todo)} done, {len(todo)} to go. 1 = LNG, 0 = not, o = open page, s = skip, q = quit\n")
    for i in todo:
        r = s.loc[i]
        print(f"--- {r['name']}  (MMSI {r['MMSI']})")
        while True:
            ans = input("    > ").strip()
            if ans == "o":
                webbrowser.open(URL.format(r["MMSI"]))
                continue
            if ans in ("q", "s", "") or ans.split(" ")[0] in ("0", "1"):
                break
        if ans == "q":
            break
        if ans in ("s", ""):
            continue
        lab, _, note = ans.partition(" ")
        s.at[i, "label"] = int(lab)
        if note:
            s.at[i, "notes"] = note
        s.to_csv(AUDIT, index=False)
    return s


def report(s):
    done = s.dropna(subset=["label"]).copy()
    done["label"] = done["label"].astype(int)
    done["in_lng"] = done["cluster"].isin(LNG_CLUSTERS)

    print("\nVerified LNG share by cluster:")
    print(done.groupby("cluster")["label"].agg(["mean", "count"]).round(2).to_string())

    precision = done.loc[done["in_lng"], "label"].mean()
    lng = done[done["label"] == 1]
    recall = lng["in_lng"].mean() if len(lng) else float("nan")
    print(f"\nPrecision of LNG clusters: {precision:.0%}  (n={int(done['in_lng'].sum())})")
    print(f"Verified LNG carriers caught by LNG clusters: {recall:.0%}  (n={len(lng)})")
    missed = lng[~lng["in_lng"]]
    if len(missed):
        print("\nMissed:")
        print(missed[["name", "cluster", "length", "width", "draught_p90", "sog_median"]].to_string(index=False))


def main():
    df = pd.read_csv(CLUSTERS)
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    s = pd.read_csv(AUDIT) if AUDIT.exists() else build_sample(df)
    s.to_csv(AUDIT, index=False)
    report(ask(s))


if __name__ == "__main__":
    main()