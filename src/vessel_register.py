"""Build a per-vessel register from all processed AIS days, plus a labelling sheet.

Source: Danish Maritime Authority historical AIS (via dma_pipeline.py outputs).
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
POS = ROOT / "data" / "interim" / "positions"
VES = ROOT / "data" / "interim" / "vessels"
OUT = ROOT / "data" / "interim" / "vessel_register.csv"
LABELS = ROOT / "labels" / "lng_labels.csv"   # hand labels: committed to git

TERMINAL_HINTS = ["PLSWI", "SWINOUJ", "LTKLJ", "KLAIPED", "FIINK", "INKOO",
                  "MUKRAN", "LNG"]


def first_mode(s):
    s = s.dropna()
    return s.mode().iat[0] if len(s) else pd.NA


def load_positions():
    cols = ["MMSI", "Draught", "SOG"]
    return pd.concat((pd.read_parquet(f, columns=cols) for f in sorted(POS.glob("*.parquet"))),
                     ignore_index=True)


def load_daily():
    return pd.concat((pd.read_csv(f) for f in sorted(VES.glob("*.csv"))), ignore_index=True)


def build_register():
    daily = load_daily()
    reg = daily.groupby("MMSI").agg(
        name=("name", first_mode),
        ship_type=("ship_type", first_mode),
        length=("length", "max"),
        width=("width", "max"),
        days_seen=("day", "nunique"),
        first_seen=("day", "min"),
        last_seen=("day", "max"),
        destinations=("destinations", lambda s: " | ".join(sorted(
            {d for v in s.dropna() for d in str(v).split(" | ")}))[:200]),
    )

    pos = load_positions()
    drt = pos[pos["Draught"] > 0].groupby("MMSI")["Draught"]
    reg = reg.join(drt.quantile(0.1).rename("draught_p10"))
    reg = reg.join(drt.quantile(0.9).rename("draught_p90"))
    reg = reg.join(pos[pos["SOG"] > 3].groupby("MMSI")["SOG"].median().rename("sog_median"))
    reg = reg.reset_index()

    name = reg["name"].fillna("").str.upper()
    dest = reg["destinations"].fillna("").str.upper()
    shape = (reg["length"].between(250, 305) & reg["width"].between(40, 52)
             & (reg["draught_p90"] <= 12.8))
    reg["name_has_lng"] = name.str.contains("LNG").astype(int)
    reg["dest_terminal_hint"] = dest.str.contains("|".join(TERMINAL_HINTS)).astype(int)
    reg["rule_lng"] = (reg["name_has_lng"].astype(bool) | shape).astype(int)
    return reg


def labelling_sheet(reg):
    not_lng_types = {"Cargo", "Passenger", "Pleasure", "Fishing", "Tug"}
    cand = reg[
        ((reg["length"] >= 230) & (reg["width"] >= 36) & ~reg["ship_type"].isin(not_lng_types))
        | reg["name_has_lng"].astype(bool)
    ].copy()
    cand = cand.sort_values(["rule_lng", "dest_terminal_hint", "days_seen"],
                            ascending=[False, False, False])
    keep = ["MMSI", "name", "ship_type", "length", "width", "draught_p10", "draught_p90",
            "sog_median", "days_seen", "rule_lng", "dest_terminal_hint", "destinations"]
    cand = cand[keep].assign(label=pd.NA, notes=pd.NA)

    # Never overwrite hand labels: carry existing ones across on rebuild.
    if LABELS.exists():
        old = pd.read_csv(LABELS)[["MMSI", "label", "notes"]]
        cand = cand.drop(columns=["label", "notes"]).merge(old, on="MMSI", how="left")
    return cand


def main():
    reg = build_register()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    reg.to_csv(OUT, index=False)

    sheet = labelling_sheet(reg)
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(LABELS, index=False)

    print(f"{len(reg)} vessels in register -> {OUT}")
    print(f"{len(sheet)} candidates in labelling sheet -> {LABELS}")
    print(f"rule_lng = 1 for {int(sheet['rule_lng'].sum())} candidates; "
          f"{int(sheet['label'].notna().sum())} already hand-labelled\n")
    pd.set_option("display.width", 220)
    print(sheet.head(30)[["name", "length", "width", "draught_p10", "draught_p90",
                          "days_seen", "rule_lng", "dest_terminal_hint"]].to_string(index=False))


if __name__ == "__main__":
    main()