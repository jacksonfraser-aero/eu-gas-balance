import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from regions import EUROPE, from_args

BLUE, BAND, ORANGE, GREY, INK, INK2 = "#257de0", "#b6d5f8", "#f47230", "#9c9c9c", "#191919", "#666666"


def label(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(8, 0), textcoords="offset points",
                va="center", fontsize=9, color=color)


def main(region=EUROPE):
    bias = pd.read_csv(region.backtest)["fair_err"].mean()
    paths = pd.read_csv(region.forecast_paths, index_col=0, parse_dates=True)
    s = pd.read_csv(region.storage, index_col=0, parse_dates=True)
    start = paths.index[0] - pd.Timedelta(days=1)
    cap = s.loc[start, region.capacity_column]
    paths.loc[start] = s.loc[start, "storage_twh"]
    pct = 100 * paths.sort_index() / cap
    q = pct.quantile([0.1, 0.5, 0.9], axis=1).T
    end = q.index[-1]

    prev = s.loc[start - pd.DateOffset(years=1):pd.Timestamp(start.year, *region.winter_end), "full_pct"]
    prev.index = prev.index + pd.DateOffset(years=1)
    ends = pd.Series({y: s.loc[pd.Timestamp(y, *region.winter_end), "full_pct"]
                      for y in range(region.first_history_year, start.year + 1)})

    fig, ax = plt.subplots(figsize=(10, 6), dpi=200)
    ax.fill_between(q.index, q[0.1], q[0.9], color=BAND, linewidth=0)
    ax.plot(q.index, q[0.5], color=BLUE, linewidth=2)
    ax.plot(prev.index, prev.values, color=ORANGE, linewidth=2)
    ax.axhline(ends.min(), color=GREY, linewidth=1, linestyle=(0, (4, 3)))

    label(ax, end, prev.iloc[-1], f"Last winter, 2025-26: {prev.iloc[-1]:.1f}%", INK)
    label(ax, end, q[0.9].iloc[-1], f"Mild (P90): {q[0.9].iloc[-1]:.1f}%", INK2)
    label(ax, end, q[0.5].iloc[-1], f"Median: {q[0.5].iloc[-1]:.1f}%", INK)
    label(ax, end, q[0.1].iloc[-1], f"Cold (P10): {q[0.1].iloc[-1]:.1f}%", INK2)
    ax.text(q.index[2], ends.min() + 1, f"Lowest end-{end:%B}, {region.first_history_year}-{start.year}: "
            f"{ends.min():.1f}% ({ends.idxmin()})",
            fontsize=9, color=INK2)

    ax.set_xlim(start, end + pd.Timedelta(days=30))
    ax.set_ylim(0, max(pct.max().max(), prev.max()) + 5)
    ax.set_xticks(pd.date_range(start, end, freq="MS"))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%-d %b"))
    
    ax.set_ylabel(f"{region.label} storage, % full", color=INK2)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color("#cccccc")
    ax.tick_params(colors=INK2, labelsize=9)

    fig.text(0.06, 0.95, f"{region.label} gas storage from {start:%-d %b %Y} to {end:%-d %b %Y}: "
             f"{len(paths.columns)} weather years", fontsize=13, color=INK, weight="bold")
    fig.text(0.06, 0.915, "Band: 1-in-10 cold to 1-in-10 mild. LNG send-out held at this winter's average.",
             fontsize=10, color=INK2)
    fig.text(0.06, 0.02, "Daily withdrawal model (HDD, wind, calendar, storage fullness, LNG), fitted on winters "
             f"{region.first_winter}-{str(region.first_winter + 1)[2:]} to {start.year - 1}-{str(start.year)[2:]}. Historical weather trend-adjusted to today's climate.\n"
             f"Band shows weather uncertainty only. Backtest: forecast draws about {bias:.0f} TWh too much on average.\n"
             f"{region.lng_note}",
             fontsize=7.5, color=INK2)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.87, bottom=0.16)

    region.figure.parent.mkdir(exist_ok=True)
    fig.savefig(region.figure)
    print(f"Saved {region.figure}")


if __name__ == "__main__":
    main(from_args())