"""Log raw AIS messages around European LNG terminals (source: aisstream.io)."""
import asyncio
import datetime as dt
import gzip
import json
import os
import sys
from pathlib import Path

import websockets

KEY = os.environ.get("AISSTREAM_KEY")
URL = "wss://stream.aisstream.io/v0/stream"
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "ais"
PAD = 0.12  # degrees either side of the terminal point

# Approximate berth locations; verify each on a map before relying on it.
TERMINALS = {
    "gate_rotterdam": (51.96, 4.03),
    "eemshaven": (53.45, 6.83),
    "zeebrugge": (51.35, 3.20),
    "dunkirk": (51.03, 2.21),
    "montoir": (47.30, -2.15),
    "isle_of_grain": (51.44, 0.71),
    "milford_haven": (51.70, -5.08),
    "wilhelmshaven": (53.58, 8.15),
    "brunsbuettel": (53.89, 9.20),
    "mukran": (54.50, 13.62),
    "swinoujscie": (53.91, 14.27),
    "klaipeda": (55.68, 21.13),
    "fos": (43.40, 4.87),
    "sines": (37.93, -8.86),
}


def boxes():
    return [[[lat - PAD, lon - PAD], [lat + PAD, lon + PAD]] for lat, lon in TERMINALS.values()]


async def run():
    sub = {
        "APIKey": KEY,
        "BoundingBoxes": boxes(),
        "FilterMessageTypes": ["PositionReport", "ShipStaticData"],
    }
    async with websockets.connect(URL, ping_interval=20, ping_timeout=20) as ws:
        await ws.send(json.dumps(sub))
        print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} connected", flush=True)
        async for raw in ws:
            msg = json.loads(raw)
            msg["received_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
            path = OUT / f"ais_{msg['received_utc'][:10]}.jsonl.gz"
            with gzip.open(path, "at") as f:
                f.write(json.dumps(msg) + "\n")


async def main():
    if not KEY:
        sys.exit("Set AISSTREAM_KEY first")
    OUT.mkdir(parents=True, exist_ok=True)
    backoff = 5
    while True:
        try:
            await run()
            backoff = 5
        except Exception as e:
            print(f"{dt.datetime.now():%H:%M:%S} disconnected: {e!r}; retry in {backoff}s", flush=True)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 300)


if __name__ == "__main__":
    asyncio.run(main())