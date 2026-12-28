import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from regions import EUROPE, from_args, month_day

STORAGE = EUROPE.storage
WEATHER = EUROPE.weather
FEATURES = ["hdd", "hdd_prev", "wind", "weekend", "holiday", "full_pct", "lng"]
METHODS = ["perfect", "wx_known", "lng_known", "fair", "prior_avg", "persistence"]


def storage_path(*, region=EUROPE):
    return STORAGE if region is EUROPE else region.storage


def lng_daily(*, region=EUROPE):
    parts = {}
    for f in sorted(region.lng_dir.glob("*.csv")):
        s = pd.read_csv(f, parse_dates=["day"]).groupby("day")["sendout_gwh"].sum()
        parts[f.stem] = s
        t = pd.DataFrame(parts)
        t = t.reindex(pd.date_range(t.index.min(), t.index.max()))
        t = t.ffill(limit=3).interpolate(limit_area="inside").fillna(0)
    return t.sum(axis=1) / 1000

def load(*, region=EUROPE):
    s = pd.read_csv(storage_path(region=region), index_col=0, parse_dates=True)
    w = pd.read_csv(WEATHER if region is EUROPE else region.weather, index_col=0, parse_dates=True)
    s = s[["storage_twh", region.capacity_column, "net_withdrawal_gwh"]]
    df = s.rename(columns={region.capacity_column: "capacity_twh"}).join(w, how="inner")
    lng = lng_daily() if region is EUROPE else lng_daily(region=region)
    df["lng"] = lng.reindex(df.index)
    df["y"] = df["net_withdrawal_gwh"] / 1000
    df["full_pct"] = (100 * df["storage_twh"] / df["capacity_twh"]).shift(1)
    df["hdd_prev"] = df["hdd"].shift(1)
    df["wind"] = df["wind_max_kmh"]
    df["weekend"] = (df.index.day_of_week>= 5).astype(float)
    md = df.index.month * 100 + df.index.day
    df["holiday"] = ((md >= month_day(region.holidays[0])) | (md <= month_day(region.holidays[1]))).astype(float)
    df["winter"] = np.where(df.index.month >= 7, df.index.year, df.index.year - 1)
    in_winter = (md >= month_day(region.winter_start)) | (md <= month_day(region.winter_end))
    keep = in_winter & (df["winter"] >= region.first_winter)
    return df[keep].dropna(subset=FEATURES + ["y"]), w


def design(d, *, region=EUROPE):
    X = d[FEATURES].copy()
    for m in region.month_effects:
        X[f"m{m}"] = (d.index.month == m).astype(float)
    return X


def fit(train, *, region=EUROPE):
    X = design(train, region=region)
    Z = pd.concat([X, pd.get_dummies(train["winter"], prefix="w", dtype=float)], axis=1)
    reg = LinearRegression(fit_intercept=False).fit(Z, train["y"])
    coef = pd.Series(reg.coef_, index=Z.columns)
    resid = train["y"] - reg.predict(Z)
    return coef[X.columns], coef.drop(X.columns), reg.score(Z, train["y"]), resid.std()


def split(d, *, region=EUROPE):
    md = d.index.month * 100 + d.index.day
    early = (md >= month_day(region.winter_start)) & (md <= month_day(region.early_end))
    return d[early], d[~early]


def simulate(late, beta, level, storage, capacity, *, region=EUROPE):
    out = []
    for _, row in design(late, region=region).iterrows():
        row["full_pct"] = 100 * storage / capacity
        y = float(row @ beta) + level
        storage -= y
        out.append(y)
    return pd.Series(out, index=late.index)

def winter_trend(w, W, *, region=EUROPE):
    s = w.loc[:f"{W}-06-30"]
    s = s[s.index.month.isin(region.month_effects)]
    winter = s.index.year - (s.index.month < 7)
    h = s["hdd"].groupby(winter).mean()
    h = h[(h.index >= region.first_weather_year) & (h.index < W)]
    return np.polyfit(h.index, h.values, 1)[0]

def normals(w, W, years=15, *, region=EUROPE):
    base = w.loc[str(W - years):str(W - 1)]
    n = base.groupby([base.index.month, base.index.day])[["hdd", "wind_max_kmh"]].mean()
    n["hdd"] = (n["hdd"] + winter_trend(w, W, region=region) * (years / 2 + 1)).clip(lower=0)
    return n

def scenario(late, norm, normal_wx, lng_flat):
    d = late.copy()
    if normal_wx:
        keys = list(zip(d.index.month, d.index.day))
        d["hdd"] = norm.loc[keys, "hdd"].to_numpy()
        d["wind"] = norm.loc[keys, "wind_max_kmh"].to_numpy()
        d["hdd_prev"] = d["hdd"].shift(1).fillna(d["hdd"].iloc[0])
    if lng_flat is not None:
        d["lng"] = lng_flat
    return d



def backtest(df, w, *, region=EUROPE):
    winters = sorted(df["winter"].unique())
    rows = []
    for W in winters:
        prior = [v for v in winters if v < W]
        early, late = split(df[df["winter"] == W], region=region)
        if len(prior) < 2 or late.empty or late.index.max() < pd.Timestamp(W + 1, *region.winter_end):
            continue
        norm = normals(w, W, region=region)
        beta = fit(df[df["winter"].isin(prior)], region=region)[0]
        level = (early["y"] - design(early, region=region) @ beta).mean()
        start = early["storage_twh"].iloc[-1]
        cap = late["capacity_twh"].iloc[0]
        flat = early["lng"].mean()

        def run(normal_wx, lng_flat):
            d = scenario(late, norm, normal_wx, lng_flat)
            return simulate(d, beta, level, start, cap, region=region).sum()
        prior_draws = [split(df[df["winter"] == v], region=region)[1]["y"].sum() for v in prior[-5:]]
        rows.append({
            "winter": f"{W}-{str(W + 1)[2:]}",
            "actual": late["y"].sum(),
            "perfect": run(False, None),
            "wx_known": run(False, flat),
            "lng_known": run(True, None),
            "fair": run(True, flat),
            "prior_avg": np.mean(prior_draws),
            "prior_n": len(prior_draws),
            "persistence": early["y"].mean() * len(late),
            "lng_early": flat,
            "lng_late": late["lng"].mean(),
        })
    return pd.DataFrame(rows).set_index("winter")


def main(region=EUROPE):
    df, w = load(region=region)
    print(f"{len(df)} winter days, winters {df['winter'].min()} to {df['winter'].max()}")

    beta, levels, r2, sd = fit(df, region=region)
    print(f"\nAll winters: R2 {r2:.3f}, residual std {sd:.3f} TWh/d")
    print("\nCoefficients (TWh/d per unit):")
    print(beta.round(4).to_string())
    print("\nWinter levels (TWh/d):")
    print(levels.round(2).to_string())

    bt = backtest(df, w, region=region)
    early_from, early_to, late_to = [pd.Timestamp(2001, *md) for md in
                                     (region.winter_start, region.early_end, region.winter_end)]
    late_from = early_to + pd.Timedelta(days=1)
    err = bt[METHODS].sub(bt["actual"], axis=0)
    print(f"\nLNG send-out, TWh/d ({early_from:%-d %b} to {early_to:%-d %b} vs "
          f"{late_from:%-d %b} to {late_to:%-d %b}):")
    print(bt[["lng_early", "lng_late"]].round(2).to_string())
    print(f"\nWithdrawal {late_from:%-d %b} to {late_to:%-d %b} (TWh):")
    print(bt[["actual"] + METHODS].round(1).to_string())
    print("\nError (TWh), positive = forecast too high:")
    print(err.round(1).to_string())
    print("\nMean absolute error (TWh):")
    print(err.abs().mean().round(1).to_string())
    full = bt["prior_n"] == 5
    print(f"\nMean absolute error, {full.sum()} winters with a full five-year average (TWh):")
    print(err[full].abs().mean().round(1).to_string())  
    print("\nMean error (TWh), positive = forecast too high on average:")
    print(err.mean().round(1).to_string())
    bt.join(err.add_suffix("_err")).round(2).to_csv(region.backtest)


if __name__ == "__main__":
    main(from_args())