from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLUSTERS = ROOT / "data" / "interim" / "vessel_clusters.csv"
AUDIT = ROOT / "labels" / "cluster_audit.csv"
EXCLUDE = ROOT / "labels" / "non_cargo_lng.csv"
OUT = ROOT / "data" / "interim" / "lng_fleet.csv"


def flag(df, excluded):
    shape = (df["length"].between(280, 305) & df["width"].between(43, 51)
             & (df["draught_p90"] <= 12.8))
    lng = (df["cluster"] == 8) | ((df["cluster"] == 7) & shape)
    return lng & ~df["MMSI"].isin(excluded)


def main():
    excluded = set(pd.read_csv(EXCLUDE)["MMSI"]) if EXCLUDE.exists() else set()
    df = pd.read_csv(CLUSTERS)
    df["is_lng"] = flag(df, excluded)
    df[df["is_lng"]].to_csv(OUT, index=False)

    a = pd.read_csv(AUDIT).dropna(subset=["label"])
    a["label"] = a["label"].astype(int)
    a = a.drop(columns="cluster").merge(df[["MMSI", "cluster"]], on="MMSI", how="left")
    if a["cluster"].isna().any():
        raise RuntimeError(f"{int(a['cluster'].isna().sum())} audit ships missing from {CLUSTERS.name}")
    a["pred"] = flag(a, excluded)
    tp = int((a["pred"] & (a["label"] == 1)).sum())
    fp = int((a["pred"] & (a["label"] == 0)).sum())
    fn = int((~a["pred"] & (a["label"] == 1)).sum())

    print(f"LNG cargo fleet: {int(df['is_lng'].sum())} vessels, {len(excluded)} excluded as non-cargo -> {OUT}")
    print(f"Audit (n={len(a)}): TP {tp}, FP {fp}, FN {fn}, "
          f"precision {tp / (tp + fp):.0%}, recall {tp / (tp + fn):.0%}")
    if fp or fn:
        raise RuntimeError("the fleet no longer matches the audit: check the cluster numbers in flag()")


if __name__ == "__main__":
    main()