import sys

import matplotlib
matplotlib.use("Agg")
import imageio_ffmpeg
matplotlib.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.animation import FFMpegWriter, FuncAnimation

from regions import EUROPE, PROCESSED, ROOT

OUT = ROOT / "figures" / "clips"
FPS = 30
BG, FG, MUTED, GRID = "#111111", "#ffffff", "#aaaaaa", "#333333"
BLUE, AMBER, RED = "#4a9eff", "#ffb020", "#ff5a5a"


def frame_setup(title, source):
    fig, ax = plt.subplots(figsize=(10.8, 13.5), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    fig.subplots_adjust(left=0.12, right=0.95, top=0.82, bottom=0.12)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=18)
    ax.grid(axis="y", color=GRID)
    fig.text(0.07, 0.93, title, color=FG, fontsize=34, weight="bold")
    sub = fig.text(0.07, 0.88, "", color=MUTED, fontsize=22)
    fig.text(0.07, 0.04, source, color="#777777", fontsize=13)
    return fig, ax, sub


def europe_fan():
    s = pd.read_csv(EUROPE.storage, index_col=0, parse_dates=True)
    cap = s["capacity_twh"].iloc[-1]
    hist = 100 * s.loc["2026-10-01":, "storage_twh"] / cap
    paths = 100 * pd.read_csv(EUROPE.forecast_paths, index_col=0, parse_dates=True) / cap
    med = paths.median(axis=1)

    fig, ax, sub = frame_setup("EU gas storage, winter 2026-27",
                               "Data: GIE AGSI+ and ALSI, Open-Meteo.  Code: github.com/jacksonfraser-aero/eu-gas-balance")
    ax.set_xlim(pd.Timestamp("2026-10-01"), pd.Timestamp("2027-03-31"))
    ax.set_ylim(0, 80)
    ax.set_ylabel("% full", color=MUTED, fontsize=20)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))

    (h,) = ax.plot([], [], color=FG, lw=3.5)
    lines = [ax.plot([], [], color=BLUE, lw=1, alpha=0.35)[0] for _ in paths.columns]
    (m,) = ax.plot([], [], color=AMBER, lw=3.5)
    rec = ax.axhline(18.3, color=RED, lw=2, ls="--", alpha=0)
    lab = ax.text(pd.Timestamp("2026-10-05"), 19.8, "", color=RED, fontsize=20)
    n_hist, n_fan, n_hold = 60, 100, 90

    def frame(i):
        if i < n_hist:
            k = max(2, int(len(hist) * (i + 1) / n_hist))
            h.set_data(hist.index[:k], hist.values[:k])
            sub.set_text(f"Actual storage to {hist.index[k - 1]:%-d %b}")
        elif i < n_hist + n_fan:
            k = max(2, int(len(paths) * (i - n_hist + 1) / n_fan))
            for line, col in zip(lines, paths.columns):
                line.set_data(paths.index[:k], paths[col].values[:k])
            sub.set_text(f"Replaying {len(paths.columns)} winters of weather")
        else:
            m.set_data(med.index, med.values)
            rec.set_alpha(1)
            lab.set_text("Lowest end of March since 2018: 18.3%")
            sub.set_text(f"Median end of March: {med.iloc[-1]:.1f}% full")
        return [h, m, rec, lab, sub, *lines]

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "europe_fan.mp4"
    FuncAnimation(fig, frame, frames=n_hist + n_fan + n_hold, blit=False).save(
        path, writer=FFMpegWriter(fps=FPS, bitrate=6000))
    print(f"Wrote {path}")

def us_backtest():
    bt = pd.read_csv(PROCESSED / "us_backtest.csv", index_col=0)
    full = bt[bt["five_n"] == 5]
    vals = [full[f"{k}_err"].abs().mean() for k in ("perfect", "fair", "five_year")]
    labels = ["Perfect weather\nand LNG (ceiling)", "My model\n(normal weather)", "Five-year average\n(withdrawal benchmark)"]

    fig, ax, sub = frame_setup("US gas storage: an honest test",
                               "Data: EIA, Open-Meteo.  Code: github.com/jacksonfraser-aero/eu-gas-balance")
    fig.subplots_adjust(left=0.36, bottom=0.32)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    ax.set_xlim(0, 360)
    ax.set_ylim(2.6, -0.6)
    ax.set_yticks(range(3))
    ax.set_yticklabels(labels, color=FG, fontsize=20)
    ax.set_xlabel("Average error, Bcf", color=MUTED, fontsize=20)
    bars = ax.barh(range(3), [0, 0, 0], color=[MUTED, AMBER, BLUE], height=0.55)
    texts = [ax.text(0, y, "", color=FG, fontsize=24, va="center") for y in range(3)]
    note = fig.text(0.07, 0.15, "", color=FG, fontsize=23, linespacing=1.5)
    n_grow, n_hold = 60, 150

    def frame(i):
        t = min(1.0, (i + 1) / n_grow)
        ease = 1 - (1 - t) ** 3
        for bar, v, txt, y in zip(bars, vals, texts, range(3)):
            bar.set_width(v * ease)
            if t == 1.0:
                txt.set_position((v + 6, y))
                txt.set_text(f"{v:.0f}")
        sub.set_text(f"Error forecasting end-of-March storage from 15 Dec, {len(full)} winters")
        if i >= n_grow + 20:
            note.set_text("My model does not beat the five-year average.\n"
                          f"Even with actual weather and LNG it misses\n"
                          f"by {vals[0]:.0f} Bcf: much of the error is the model.")
        return [*bars, *texts, sub, note]

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "us_backtest.mp4"
    FuncAnimation(fig, frame, frames=n_grow + n_hold, blit=False).save(
        path, writer=FFMpegWriter(fps=FPS, bitrate=6000))
    print(f"Wrote {path}")

def review_card():
    bt = pd.read_csv(PROCESSED / "us_backtest.csv", index_col=0)
    before, after = 594.0, float(bt.loc["2020-21", "perfect_err"])

    fig, ax, sub = frame_setup("The bug my reviewer found",
                               "Full record: AGENT_LOG.md at github.com/jacksonfraser-aero/eu-gas-balance")
    fig.subplots_adjust(left=0.07, right=0.93, top=0.72, bottom=0.52)
    ax.set_xlim(0, 650)
    ax.set_ylim(-0.6, 0.6)
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    ax.set_xlabel("Backtest error with actual weather and LNG (Bcf)", color=MUTED, fontsize=20)
    bar = ax.barh([0], [0], color=RED, height=0.7)[0]
    val = ax.text(0, 0, "", color=FG, fontsize=30, va="center", weight="bold")
    lines = [fig.text(0.07, y, "", color=c, fontsize=24, linespacing=1.5)
             for y, c in ((0.40, FG), (0.31, FG), (0.18, MUTED))]
    sub.set_text("US storage model, winter 2020-21 (Storm Uri)")

    def frame(i):
        if i < 40:
            w = before * (1 - (1 - (i + 1) / 40) ** 3)
        elif i < 100:
            w = before
        elif i < 130:
            t = (i - 99) / 30
            w = before + (after - before) * (1 - (1 - t) ** 3)
        else:
            w = after
        bar.set_width(w)
        bar.set_color(RED if i < 115 else BLUE)
        val.set_position((w + 10, 0))
        val.set_text(f"+{w:.0f}")
        if i >= 40:
            lines[0].set_text("My conclusion: extreme cold breaks the model.")
        if i >= 130:
            lines[1].set_text("The reviewer: LNG growth was counted twice.\nMy bug. Now fixed, with a test.")
        if i >= 160:
            lines[2].set_text("Every pull request is checked by a read-only AI reviewer\n"
                              "for lookahead, unit errors, double counting and leakage.")
        return [bar, val, *lines]

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "review_card.mp4"
    FuncAnimation(fig, frame, frames=250, blit=False).save(
        path, writer=FFMpegWriter(fps=FPS, bitrate=6000))
    print(f"Wrote {path}")

if __name__ == "__main__":
    {"europe_fan": europe_fan, "us_backtest": us_backtest, "review_card": review_card}[sys.argv[1]]()