import calendar
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from regions import PROCESSED

STORAGE = PROCESSED / "us_storage_weekly.csv"
WEATHER = PROCESSED / "weather_us_daily.csv"
LNG = PROCESSED / "us_lng_exports_monthly.csv"
FIRST_WINTER = 2010
FIRST_WEATHER_YEAR = 1991
FEATURES = ["hdd", "holiday"]
MONTHS = (12, 1, 2, 3)
LNG_PER_BCFD = 7.0
RELEASE_LAG = 6
LNG_LAG_MONTHS = 3
NORMAL_YEARS = 15
METHODS = ["perfect", "wx_known", "fair", "five_year", "persistence"]


def daily_weather():
    return pd.read_csv(WEATHER, index_col=0, parse_dates=True)


def weekly_weather(w):
    full = w["hdd"].resample("W-FRI").count() == 7
    return w[["hdd", "cdd"]].resample("W-FRI").sum()[full]


def lng_monthly():
    return pd.read_csv(LNG, parse_dates=["month"]).set_index("month")["bcf_per_day"]

def holiday_flag(idx):
    m, d = idx.month, idx.day
    return (((m == 11) & (d >= 23) & (d <= 29)) | ((m == 12) & (d >= 24)) | ((m == 1) & (d <= 7))).astype(float)

def load(w):
    s = pd.read_csv(STORAGE, parse_dates=["week_ending"])
    s = s[s["region"] == "lower48"].set_index("week_ending")[["storage_bcf", "net_withdrawal_bcf"]]
    df = s.join(weekly_weather(w), how="inner")
    month = (df.index - pd.Timedelta(days=3)).to_period("M").to_timestamp()
    df["lng"] = lng_monthly().reindex(month).to_numpy()
    df["lng_known"] = df["lng"].notna()
    df["lng"] = df["lng"].ffill()
    df.loc[df.index < "2016-02-01", "lng"] = 0.0
    df["y"] = df["net_withdrawal_bcf"]
    m, d = df.index.month, df.index.day
    df["holiday"] = holiday_flag(df.index)
    df["winter"] = np.where(m >= 7, df.index.year, df.index.year - 1)
    md = m * 100 + d
    keep = ((md >= 1101) | (md <= 331)) & (df["winter"] >= FIRST_WINTER)
    return df[keep].dropna(subset=["y", "hdd", "lng"])


def design(d):
    X = d[FEATURES].copy()
    for mo in MONTHS:
        X[f"m{mo}"] = (d.index.month == mo).astype(float)
    return X


def target(d):
    return d["y"] - LNG_PER_BCFD * d["lng"]


def fit(train):
    X = design(train)
    Z = pd.concat([X, pd.get_dummies(train["winter"], prefix="w", dtype=float)], axis=1)
    y = target(train)
    reg = LinearRegression(fit_intercept=False).fit(Z, y)
    coef = pd.Series(reg.coef_, index=Z.columns)
    resid = y - reg.predict(Z)
    return coef[X.columns], coef.drop(X.columns), reg.score(Z, y), resid.std()


def free_lng_coefficient(train):
    X = design(train).assign(lng=train["lng"])
    Z = pd.concat([X, pd.get_dummies(train["winter"], prefix="w", dtype=float)], axis=1)
    reg = LinearRegression(fit_intercept=False).fit(Z, train["y"])
    return pd.Series(reg.coef_, index=Z.columns)["lng"]


def predict(d, beta, level):
    return design(d) @ beta + level + LNG_PER_BCFD * d["lng"]


def known_lng(lng, asof):
    cutoff = (asof.to_period("M") - LNG_LAG_MONTHS).to_timestamp()
    return float(lng[lng.index <= cutoff].iloc[-1])

def known_weeks(cur, asof):
    return cur[cur.index + pd.Timedelta(days=RELEASE_LAG) <= asof]

def winter_trend(w, W):
    s = w.loc[:f"{W}-06-30"]
    s = s[s.index.month.isin(MONTHS)]
    winter = s.index.year - (s.index.month < 7)
    h = s["hdd"].groupby(winter).mean()
    h = h[(h.index >= FIRST_WEATHER_YEAR) & (h.index < W)]
    return np.polyfit(h.index, h.values, 1)[0]


def normal_hdd(w, W, weeks):
    base = w.loc[str(W - NORMAL_YEARS):str(W - 1)]
    n = base.groupby([base.index.month, base.index.day])["hdd"].mean()
    n = (n + winter_trend(w, W) * (NORMAL_YEARS / 2 + 1)).clip(lower=0)
    days = [pd.date_range(wk - pd.Timedelta(days=6), wk) for wk in weeks]
    return pd.Series([n.loc[list(zip(d.month, d.day))].sum() for d in days], index=weeks)


def backtest(df, w, lng):
    rows = []
    for W in sorted(df["winter"].unique()):
        prior = df[df["winter"] < W]
        cur = df[df["winter"] == W]
        asof = pd.Timestamp(W, 12, 15)
        known = known_weeks(cur, asof)
        if prior["winter"].nunique() < 2 or known.empty:
            continue
        late = cur[cur.index > known.index.max()]
        if late.empty or late.index.max() < pd.Timestamp(W + 1, 3, 25):
            continue
        beta = fit(prior)[0]
        flat = known_lng(lng, asof)
        early = known.assign(lng=flat)
        level = float((target(early) - design(early) @ beta).mean())
        level_actual = float((target(known) - design(known) @ beta).mean())
        norm = normal_hdd(w, W, late.index)
        past = []
        for v in sorted(prior["winter"].unique())[-5:]:
            p = prior[prior["winter"] == v]
            past.append(p[p.index > known.index.max() - pd.DateOffset(years=W - v)]["y"].mean())
        rows.append({
            "winter": f"{W}-{str(W + 1)[2:]}",
            "last_known": known.index.max().date(),
            "weeks": len(late),
            "five_n": len(past),
            "lng_held": flat,
            "actual": late["y"].sum(),
            "perfect": predict(late, beta, level_actual).sum(),
            "wx_known": predict(late.assign(lng=flat), beta, level).sum(),
            "fair": predict(late.assign(hdd=norm.to_numpy(), lng=flat), beta, level).sum(),
            "five_year": np.mean(past) * len(late),
            "persistence": known["y"].mean() * len(late),
        })
    return pd.DataFrame(rows).set_index("winter")

def shift_year(d, years):
    y = d.year - years
    day = 28 if d.month == 2 and d.day == 29 and not calendar.isleap(y) else d.day
    return pd.Timestamp(y, d.month, day)

def year_hdd(w, weeks, Y, W, slope):
    out = []
    for wk in weeks:
        days = pd.date_range(wk - pd.Timedelta(days=6), wk)
        hist = [shift_year(d, W - Y) for d in days]
        out.append((w["hdd"].reindex(hist).to_numpy() + slope * (W - Y)).clip(min=0).sum())
    return np.array(out)


def forecast(df, w, lng, W):
    cur = df[df["winter"] == W]
    last = cur.index.max()
    beta = fit(df[(df["winter"] < W) & df["lng_known"]])[0]
    flat = float(lng.iloc[-1])
    early = cur.assign(lng=flat)
    level = float((target(early) - design(early) @ beta).mean())
    slope = winter_trend(w, W)
    weeks = pd.date_range(last + pd.Timedelta(days=7), pd.Timestamp(W + 1, 3, 31), freq="W-FRI")
    future = pd.DataFrame({"holiday": holiday_flag(weeks), "lng": flat}, index=weeks)
    start = float(cur["storage_bcf"].iloc[-1])
    ends = {}
    for Y in range(FIRST_WEATHER_YEAR, W):
        d = future.assign(hdd=year_hdd(w, weeks, Y, W, slope))
        ends[Y] = start - predict(d, beta, level).sum()
    return pd.Series(ends), start, last, flat, level, weeks

def main():
    w = daily_weather()
    df = load(w)
    lng = lng_monthly()
    published = df[df["lng_known"]]
    print(f"{len(df)} winter weeks, winters {df['winter'].min()} to {df['winter'].max()}")

    beta, levels, r2, sd = fit(published)
    print(f"\nLNG imposed at {LNG_PER_BCFD:.0f} Bcf/week per Bcf/d (free estimate {free_lng_coefficient(published):.2f})")
    print(f"R2 {r2:.3f} on withdrawal net of LNG, residual std {sd:.1f} Bcf/week")
    print("\nCoefficients (Bcf/week per unit):")
    print(beta.round(3).to_string())

    bt = backtest(df, w, lng)
    err = bt[METHODS].sub(bt["actual"], axis=0)
    print("\nWithdrawal from the first unpublished week after 15 Dec to end-March (Bcf):")
    print(bt[["last_known", "weeks", "lng_held", "actual"] + METHODS].round(1).to_string())
    print("\nError (Bcf), positive = forecast drew too much:")
    print(err.round(0).to_string())
    print("\nMean absolute error (Bcf):")
    print(err.abs().mean().round(0).to_string())
    print("\nMean error (Bcf):")
    print(err.mean().round(0).to_string())
    full = bt["five_n"] == 5
    wins = int((err.loc[full, "fair"].abs() < err.loc[full, "five_year"].abs()).sum())
    print(f"\nWinters with a full five year history ({int(full.sum())}), mean absolute error (Bcf):")
    print(err[full].abs().mean().round(0).to_string())
    print(f"fair beats five_year in {wins} of {int(full.sum())}")
    bt.join(err.add_suffix("_err")).round(1).to_csv(PROCESSED / "us_backtest.csv")
    W = int(df["winter"].max())
    ends, start, last, flat, level, weeks = forecast(df, w, lng, W)
    avg5 = np.mean([df[df["winter"] == v]["storage_bcf"].iloc[-1] for v in range(W - 5, W)])
    print(f"\nForecast from {last.date()}: {start:.0f} Bcf, {len(weeks)} weeks to {weeks[-1].date()}, "
          f"LNG held at {flat:.2f} Bcf/d, winter level {level:+.1f} Bcf/week")
    print(f"End of march storage across {len(ends)} weather years, weather uncertainty only (Bcf):")
    for p in (0.1, 0.5, 0.9):
        v = ends.quantile(p)
        print(f"  P{int(100 * p)}: {v:.0f} ({v - avg5:+.0f} vs 5-year average {avg5:.0f})")
    print(f"  coldest year {ends.idxmin()}-{str(ends.idxmin() + 1)[2:]}: {ends.min():.0f}, "
          f"mildest {ends.idxmax()}-{str(ends.idxmax() + 1)[2:]}: {ends.max():.0f}")
    pd.DataFrame({"end_bcf": ends}).round(1).to_csv(PROCESSED / "us_forecast_end_march.csv")


if __name__ == "__main__":
    main()