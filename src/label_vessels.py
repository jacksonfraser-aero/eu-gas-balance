"""Interactive labeller for labels/lng_labels.csv. Saves after every answer.

Order: rule says LNG first, then wide tankers the rule rejects (hard negatives),
then a shuffled sample of the rest.
"""
import webbrowser
from pathlib import Path

import pandas as pd

LABELS = Path(__file__).resolve().parents[1] / "labels" / "lng_labels.csv"
URL = "https://www.marinetraffic.com/en/ais/details/ships/mmsi:{}"


def queue(df):
    todo = df[df["label"].isna()]
    first = todo[todo["rule_lng"] == 1]
    hard = todo[(todo["rule_lng"] == 0) & (todo["width"] >= 42)]
    rest = todo[(todo["rule_lng"] == 0) & (todo["width"] < 42)].sample(frac=1, random_state=0)
    return list(first.index) + list(hard.index) + list(rest.index)


def main():
    df = pd.read_csv(LABELS)
    df["notes"] = df["notes"].astype("object")
    order = queue(df)
    print(f"{int(df['label'].notna().sum())} labelled, {len(order)} to go.")
    print("Answer: 1 = LNG carrier, 0 = not, o = open page, s = skip, q = quit.")
    print("Add a note after the label if useful, e.g. '0 LPG carrier'.\n")

    for i in order:
        r = df.loc[i]
        print(f"--- {r['name']}  (MMSI {r['MMSI']})")
        print(f"    {r['ship_type']}, {r['length']:.0f} x {r['width']:.0f} m, "
              f"draught p10/p90 {r['draught_p10']:.1f}/{r['draught_p90']:.1f}, "
              f"seen {r['days_seen']} days, rule_lng={r['rule_lng']}")
        print(f"    destinations: {str(r['destinations'])[:100]}")

        while True:
            ans = input("    > ").strip()
            if ans == "o":
                webbrowser.open(URL.format(r["MMSI"]))
                continue
            if ans in ("q", "s", "") or ans.split(" ")[0] in ("0", "1"):
                break
            print("    answer 1, 0, o, s or q")

        if ans == "q":
            break
        if ans in ("s", ""):
            continue
        lab, _, note = ans.partition(" ")
        df.at[i, "label"] = int(lab)
        if note:
            df.at[i, "notes"] = note
        df.to_csv(LABELS, index=False)

    n = df["label"].notna()
    print(f"\nSaved. {int(n.sum())} labelled: "
          f"{int((df.loc[n, 'label'] == 1).sum())} LNG, {int((df.loc[n, 'label'] == 0).sum())} not.")


if __name__ == "__main__":
    main()