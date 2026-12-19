"""Cluster large ships by shape and behaviour to find LNG carriers without hand labels.

Gaussian mixture on standardised features; number of clusters chosen by BIC.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "data" / "interim" / "vessel_register.csv"
OUT = ROOT / "data" / "interim" / "vessel_clusters.csv"
FEATURES = ["length", "width", "draught_p10", "draught_p90", "draught_range",
            "log_days_seen", "sog_median"]
NOT_LNG_TYPES = ["Cargo", "Passenger", "Pleasure", "Fishing", "Tug"]


def main():
    r = pd.read_csv(REG)
    r = r[(r["length"] >= 200) & ~r["ship_type"].isin(NOT_LNG_TYPES)].copy()
    r["draught_range"] = r["draught_p90"] - r["draught_p10"]
    r["log_days_seen"] = np.log1p(r["days_seen"])
    X = r.dropna(subset=FEATURES).copy()
    print(f"{len(r)} large non-cargo vessels, {len(X)} with complete features\n")

    Z = StandardScaler().fit_transform(X[FEATURES])
    fits = {k: GaussianMixture(k, n_init=5, random_state=0).fit(Z) for k in range(2, 11)}
    bic = {k: m.bic(Z) for k, m in fits.items()}
    k = min(bic, key=bic.get)
    print("BIC by number of clusters:", {kk: round(v) for kk, v in bic.items()}, f"-> chose {k}\n")

    gm = fits[k]
    X["cluster"] = gm.predict(Z)
    X["cluster_prob"] = gm.predict_proba(Z).max(axis=1)

    summary = X.groupby("cluster").agg(
        n=("MMSI", "size"), length=("length", "median"), width=("width", "median"),
        d10=("draught_p10", "median"), d90=("draught_p90", "median"),
        days=("days_seen", "median"), sog=("sog_median", "median"),
        share_name_lng=("name_has_lng", "mean"))
    pd.set_option("display.width", 200)
    print(summary.round(2).to_string())

    for c, g in X.groupby("cluster"):
        names = g.sort_values("cluster_prob", ascending=False)["name"].astype(str).head(8)
        print(f"\ncluster {c}: {', '.join(names)}")

    X.to_csv(OUT, index=False)
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()