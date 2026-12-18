"""Index the DMA historical AIS bucket (source: Danish Maritime Authority)."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import requests

BUCKET = "http://aisdata.ais.dk.s3.eu-central-1.amazonaws.com/"
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "dma_index.csv"


def list_bucket():
    keys, token = [], None
    while True:
        params = {"list-type": "2"}
        if token:
            params["continuation-token"] = token
        r = requests.get(BUCKET, params=params, timeout=30)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for c in root.findall("s3:Contents", NS):
            keys.append({
                "key": c.findtext("s3:Key", namespaces=NS),
                "bytes": int(c.findtext("s3:Size", namespaces=NS)),
            })
        if root.findtext("s3:IsTruncated", namespaces=NS) != "true":
            return keys
        token = root.findtext("s3:NextContinuationToken", namespaces=NS)


def main():
    df = pd.DataFrame(list_bucket())
    m = df["key"].str.extract(r"aisdk-(\d{4})-(\d{2})(?:-(\d{2}))?\.zip$")
    df["year"], df["month"], df["day"] = m[0], m[1], m[2]
    df["kind"] = df["day"].notna().map({True: "daily", False: "monthly"})
    df = df.dropna(subset=["year"]).sort_values("key")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)

    summary = (
        df.groupby(["year", "kind"])
        .agg(files=("key", "size"), gb=("bytes", lambda b: round(b.sum() / 1e9, 1)),
             example=("key", "first"))
        .reset_index()
    )
    print(summary.tail(12).to_string(index=False))
    print(f"\n{len(df)} dated files -> {OUT}")


if __name__ == "__main__":
    main()