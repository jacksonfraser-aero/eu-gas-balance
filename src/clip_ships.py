import json
import subprocess
import sys
from datetime import datetime, timedelta

import imageio_ffmpeg
import matplotlib

matplotlib.use("Agg")
matplotlib.rcdefaults()
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from shapely.geometry import box, shape

from regions import RAW, ROOT, WEB

W, H, DPI, FPS = 1080, 1350, 100, 30
LON0, LON1, LAT0, LAT1 = 6.2, 17.2, 53.4, 59.4
T0 = datetime(2024, 11, 1)
START, END = datetime(2026, 1, 1), datetime(2026, 3, 1)
RUN, HOLD = 420, 90
TRAIL = 3 * 1440
GATE = [(12.3, 54.3), (12.3, 55.5), (13.0, 55.5), (13.0, 56.4)]
LAND_FILE = RAW / "natural_earth" / "ne_10m_land.geojson"
OUT = ROOT / "figures" / "clips"
PROCESSED = ROOT / "data" / "processed"
LADEN, EMPTY, UNKNOWN = "C0", "0.7", "0.35"
ROWS = [("crossing", "Straits crossing\n(laden, inbound)"), ("PL", "Świnoujście"), ("LT", "Klaipėda"), ("FI", "Inkoo")]
NOTES = [
    ("the big LNG carriers draw too\nmuch water for the Øresund,\nso they use the Great Belt", (10.95, 55.5), (7.0, 54.6)),
    ("a cargo is counted when a\nladen ship crosses this line", (12.3, 54.6), (13.6, 57.2)),
    ("Mukran (Germany):\nnot counted", (13.62, 54.48), (15.3, 54.55)),
]


def minutes(d):
    return (d - T0).total_seconds() / 60


def date_of(m):
    return T0 + timedelta(minutes=float(m))


def load():
    s = json.load(open(WEB / "data" / "ships.json"))
    p, q, lad = [], [], []
    for ship in s["ships"]:
        for seg in ship["segments"]:
            a = np.array(seg, float)
            p.append(a[:-1, :3])
            q.append(a[1:, :3])
            lad.append(a[:-1, 3])
    p, q, lad = np.vstack(p), np.vstack(q), np.concatenate(lad).astype(int)
    t_start, t_end = minutes(START), minutes(END)
    ts = pd.to_datetime(pd.read_csv(PROCESSED / "cargo_matches.csv")["ts"], utc=True).dt.tz_convert(None)
    crossings = ((ts - T0).dt.total_seconds() / 60).to_numpy()
    crossings = np.sort(crossings[(crossings >= t_start) & (crossings <= t_end)])
    e = pd.read_csv(PROCESSED / "discharge_events.csv", parse_dates=["day"])
    e["t"] = (e["day"] - T0).dt.total_seconds() / 60 + 720
    e = e[(e["t"] >= t_start) & (e["t"] <= t_end)]
    unload = {k: g["t"].to_numpy() for k, g in e.groupby("country")}
    summary = json.load(open(PROCESSED / "cargo_summary.json"))
    return p, q, lad, crossings, unload, summary

def coast(ax):
    clip = box(LON0, LAT0, LON1, LAT1)
    for f in json.load(open(LAND_FILE))["features"]:
        g = shape(f["geometry"]).intersection(clip)
        for poly in getattr(g, "geoms", [g]):
            if poly.is_empty or poly.geom_type != "Polygon":
                continue
            x, y = poly.exterior.xy
            ax.fill(x, y, facecolor="0.88", edgecolor="0.3", linewidth=0.5, zorder=1)


def build():
    p, q, lad, crossings, unload, summary = load()
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI)
    gs = fig.add_gridspec(2, 1, height_ratios=[3.3, 1], hspace=0.22, left=0.17, right=0.95, top=0.93, bottom=0.07)
    ax = fig.add_subplot(gs[0])
    ev = fig.add_subplot(gs[1])

    coast(ax)
    ax.set_xlim(LON0, LON1)
    ax.set_ylim(LAT0, LAT1)
    ax.set_aspect(1 / np.cos(np.radians(56.4)))
    ax.set_xlabel("longitude (°E)")
    ax.set_ylabel("latitude (°N)")
    ax.grid(True, linewidth=0.4, alpha=0.5)
    ax.set_title("LNG carrier tracks, Danish straits, Jan-Feb 2026 (DMA AIS)", fontsize=14, loc="left")
    gx, gy = zip(*GATE)
    ax.plot(gx, gy, "k--", linewidth=1.2, zorder=4, label="counting line")
    ax.plot(14.27, 53.91, "ks", markersize=5, zorder=5)
    ax.text(14.4, 53.95, "Świnoujście", fontsize=10, zorder=5)
    ax.plot(12.57, 55.68, "ko", markersize=4, zorder=5)
    ax.text(12.45, 55.78, "Copenhagen", fontsize=10, ha="right", zorder=5)
    ax.plot(13.62, 54.48, "ks", markersize=5, zorder=5)

    hist = LineCollection([], linewidths=0.6, zorder=2, animated=True)
    recent = LineCollection([], linewidths=1.6, zorder=3, animated=True)
    ax.add_collection(hist)
    ax.add_collection(recent)
    heads = ax.scatter([], [], s=22, zorder=6, edgecolors="k", linewidths=0.4, animated=True)
    ax.plot([], [], color=LADEN, linewidth=2, label="laden")
    ax.plot([], [], color=EMPTY, linewidth=2, label="ballast (empty)")
    ax.plot([], [], color=UNKNOWN, linewidth=2, label="draught unknown")
    ax.legend(loc="upper left", fontsize=10)
    stamp = ax.text(0.98, 0.03, "", transform=ax.transAxes, ha="right", va="bottom", fontsize=12, family="monospace",
                    bbox=dict(boxstyle="square", facecolor="white", edgecolor="0.5"), zorder=7, animated=True)
    notes = [ax.annotate(txt, xy=xy, xytext=xyt, fontsize=10.5, zorder=8,
                         arrowprops=dict(arrowstyle="->", color="k", linewidth=1),
                         bbox=dict(boxstyle="round", facecolor="white", edgecolor="0.6", alpha=0.9), animated=True)
             for txt, xy, xyt in NOTES]

    dates = lambda arr: mdates.date2num([date_of(m) for m in arr]) if len(arr) else np.array([])
    rows = {k: n for n, (k, _) in enumerate(ROWS)}
    series = [("crossing", crossings, LADEN)] + [(k, unload.get(k, np.array([])), "C2") for k in ("PL", "LT", "FI")]
    dots = {}
    for k, arr, col in series:
        x = dates(arr)
        ev.scatter(x, np.full(len(x), rows[k]), marker="|", s=160, color="0.85", linewidths=1.5)
        dots[k] = (arr, x, ev.scatter([], [], marker="|", s=160, color=col, linewidths=1.8, animated=True))
    ev.set_yticks(range(len(ROWS)))
    ev.set_yticklabels([lab for _, lab in ROWS], fontsize=10)
    ev.set_ylim(len(ROWS) - 0.5, -0.5)
    ev.set_xlim(mdates.date2num(START), mdates.date2num(END))
    ev.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ev.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ev.tick_params(axis="x", labelsize=9)
    ev.grid(True, axis="x", linewidth=0.4, alpha=0.5)
    ev.set_title("crossings vs terminal unloadings (Klaipėda and Inkoo are east of the map)", fontsize=11, loc="left")
    now = ev.axvline(mdates.date2num(START), color="k", linewidth=1, animated=True)
    footer = fig.text(0.17, 0.036, "", fontsize=10.5, family="monospace", animated=True)
    fig.text(0.95, 0.012, "J. Fraser | data: DMA AIS, GIE ALSI, Natural Earth", fontsize=8.5, ha="right", color="0.4")

    t_first = minutes(START) - TRAIL
    last_day = minutes(END) - 1
    palette = {1: matplotlib.colors.to_rgba(LADEN), 0: matplotlib.colors.to_rgba(EMPTY), -1: matplotlib.colors.to_rgba(UNKNOWN)}
    seg_rgba = np.array([palette[v] for v in lad])

    def update(t, i):
        done = q[:, 0] <= t
        live = (p[:, 0] < t) & ~done
        old = done & (q[:, 0] <= t - TRAIL)
        new = done & ~old
        f = (t - p[live, 0]) / (q[live, 0] - p[live, 0])
        tip = p[live][:, 1:3] + (q[live][:, 1:3] - p[live][:, 1:3]) * f[:, None]
        segs = np.concatenate([np.stack([p[new][:, 1:3], q[new][:, 1:3]], 1), np.stack([p[live][:, 1:3], tip], 1)])
        age = np.concatenate([t - q[new, 0], np.zeros(live.sum())])
        rgba = np.concatenate([seg_rgba[new], seg_rgba[live]])
        rgba[:, 3] = 0.25 + 0.75 * (1 - age / TRAIL)
        recent.set_segments(segs)
        recent.set_color(rgba)
        heads.set_offsets(tip if len(tip) else np.empty((0, 2)))
        heads.set_facecolors(seg_rgba[live] if len(tip) else [])
        n = int((crossings <= t).sum())
        stamp.set_text(f"{date_of(min(t, last_day)):%Y-%m-%d}   cargoes in: {n:3d}")
        for k, (arr, x, sc) in dots.items():
            m = arr <= t
            sc.set_offsets(np.column_stack([x[m], np.full(m.sum(), rows[k])]) if m.any() else np.empty((0, 2)))
        now.set_xdata([mdates.date2num(date_of(t))] * 2)
        if i >= RUN:
            w = summary["windows"]["3"]
            footer.set_text(f"All {summary['sample']} cargoes, 378 winter days: {w['real']:.0%} matched an "
                            f"unloading within 3 days (placebo {w['placebo']:.0%})")

    fig.canvas.draw()
    state = {"bg": fig.canvas.copy_from_bbox(fig.bbox), "drawn": np.zeros(len(p), bool)}
    moving = [recent, heads, stamp, *notes, *(d[2] for d in dots.values()), now, footer]

    def render(t, i):
        update(t, i)
        fig.canvas.restore_region(state["bg"])
        fresh = (q[:, 0] <= t - TRAIL) & (q[:, 0] > t_first) & ~state["drawn"]
        if fresh.any():
            hist.set_segments(np.stack([p[fresh][:, 1:3], q[fresh][:, 1:3]], 1))
            faded = seg_rgba[fresh].copy()
            faded[:, 3] = np.where(lad[fresh] == 1, 0.22, 0.14)
            hist.set_color(faded)
            ax.draw_artist(hist)
            state["bg"] = fig.canvas.copy_from_bbox(fig.bbox)
            state["drawn"] |= fresh
        for a in moving:
            if a.get_visible():
                a.axes.draw_artist(a) if a.axes else fig.draw_artist(a)
        return np.asarray(fig.canvas.buffer_rgba())[:, :, :3]

    return render


def frames():
    render = build()
    t_start, t_end = minutes(START), minutes(END)
    for i in range(RUN + HOLD):
        t = t_start + (t_end - t_start) * min(i, RUN - 1) / (RUN - 1)
        yield render(t, i)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[1] == "still":
        want = {int(x) for x in sys.argv[2:]}
        for i, img in enumerate(frames()):
            if i in want:
                plt.imsave(OUT / f"ships_{i}.png", img)
                print(f"Wrote {OUT / f'ships_{i}.png'}")
            if i >= max(want):
                return
    path = OUT / "ships.mp4"
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in frames():
        proc.stdin.write(np.ascontiguousarray(img).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()