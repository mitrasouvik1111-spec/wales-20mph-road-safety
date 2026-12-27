"""Did Wales' 20mph default limit reduce road casualties?

Difference-in-differences on DfT STATS19 police collision records (2021-2025 + 2026 provisional):
Welsh council areas vs English ones, before vs after 17 September 2023.

Usage:  python run.py --data path/to/folder_with_stats19_csvs
"""
import argparse
import json
import warnings
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyfixest as pf
from matplotlib.ticker import PercentFormatter

warnings.filterwarnings("ignore")
ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"
RED, NAVY, GREY, TEAL = "#c0392b", "#1b365d", "#8a8f98", "#16a085"
POLICY = pd.Timestamp("2023-09-17")

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 110, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlesize": 11, "axes.grid": True, "grid.alpha": .25,
})


def run_sql(con, name, **fmt):
    sql = (ROOT / "sql" / name).read_text(encoding="utf-8")
    for k, v in fmt.items():
        sql = sql.replace("{" + k + "}", v)
    con.execute(sql)


def save(fig, name):
    fig.savefig(REPORTS / name, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- models
OUTCOMES = {
    "coll_built":   "Injury collisions, 20/30mph roads",
    "cas_built":    "Casualties, 20/30mph roads",
    "ksi_built":    "Killed or seriously injured, 20/30mph roads",
    "pedcyc_built": "Pedestrian & cyclist casualties, 20/30mph roads",
    "cas_fast":     "Placebo: casualties on 40mph+ roads",
}


def _fit(df, y, terms):
    """Poisson pseudo-ML with council-area and month fixed effects, SEs clustered by council area."""
    return pf.fepois(f"{y} ~ {terms} | la + mkey", data=df, vcov={"CRV1": "la"})


def _ci(m, term):
    b, se = float(m.coef()[term]), float(m.se()[term])
    return np.expm1(b), np.expm1(b - 1.96 * se), np.expm1(b + 1.96 * se), float(m.pvalue()[term])


def did(panel, y):
    eff, lo, hi, p = _ci(_fit(panel, y, "treat"), "treat")
    return {"outcome": y, "label": OUTCOMES[y], "effect": eff, "lo": lo, "hi": hi, "p": p}


def event_study(panel, y, ref="2023Q2"):
    p = panel.copy()
    p["q"] = pd.PeriodIndex(p["month"], freq="Q").astype(str)
    qs = [q for q in sorted(p["q"].unique()) if q != ref]
    names = {}
    for q in qs:
        names[q] = "w_" + q.replace("Q", "q")
        p[names[q]] = ((p["q"] == q) & (p["wales"] == 1)).astype(int)
    m = _fit(p, y, " + ".join(names.values()))
    rows = [{"q": ref, "eff": 0.0, "lo": 0.0, "hi": 0.0}]
    for q in qs:
        eff, lo, hi, _ = _ci(m, names[q])
        rows.append({"q": q, "eff": eff, "lo": lo, "hi": hi})
    return pd.DataFrame(rows).sort_values("q").reset_index(drop=True)


def pre_trend_test(panel, y):
    """Wales-specific linear trend in the pre-period only (should be ~0 for a credible DiD)."""
    p = panel[panel["post"] == 0].copy()
    p["wt"] = p["wales"] * ((p["month"].dt.year - 2021) * 12 + p["month"].dt.month) / 12
    eff, lo, hi, pv = _ci(_fit(p, y, "wt"), "wt")
    return {"per_year": eff, "p": pv}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    args = ap.parse_args()
    data = Path(args.data)
    REPORTS.mkdir(exist_ok=True)

    def files(kind):
        fs = [data / f"{kind}-last-5-years.csv", data / f"{kind}-provisional-2026.csv"]
        return "[" + ", ".join(f"'{f.as_posix()}'" for f in fs if f.exists()) + "]"

    con = duckdb.connect()
    run_sql(con, "01_load.sql", collision_files=files("collision"), casualty_files=files("casualty"))
    run_sql(con, "02_panel.sql")
    run_sql(con, "03_descriptive.sql")

    R = {}
    R["collisions"], R["date_min"], R["date_max"] = con.execute(
        "select count(*), min(d)::varchar, max(d)::varchar from collisions").fetchall()[0]
    R["casualties"] = con.execute("select count(*) from casualties").fetchall()[0][0]
    R["council_areas"] = dict(con.execute("select nation, count(*) from la_list group by 1").fetchall())

    panel = con.execute("select * from panel").df()
    panel["month"] = pd.to_datetime(panel["month"])
    panel["mkey"] = panel["month"].dt.strftime("%Y-%m")
    panel["treat"] = panel["wales"] * panel["post"]
    R["panel_rows"] = len(panel)
    R["panel_months"] = int(panel["month"].nunique())

    # ---- 1. did the roads actually change?
    mix = con.execute("select * from speed_mix").df()
    mix["quarter"] = pd.to_datetime(mix["quarter"])
    W, E = mix["nation"] == "W", mix["nation"] == "E"
    R["share20_wales_2023Q2"] = float(mix.loc[W & (mix["quarter"] == pd.Timestamp("2023-04-01")), "share_20"].iloc[0])
    R["share20_wales_2025"] = float(mix.loc[W & (mix["quarter"].dt.year == 2025), "share_20"].mean())
    R["share20_england_2025"] = float(mix.loc[E & (mix["quarter"].dt.year == 2025), "share_20"].mean())

    fig, ax = plt.subplots(figsize=(9, 4.2))
    for nat, col, lab in [("W", RED, "Wales"), ("E", NAVY, "England")]:
        s = mix[mix["nation"] == nat]
        ax.plot(s["quarter"], s["share_20"], marker="o", ms=4, color=col, lw=2, label=lab)
    ax.axvline(POLICY, color=GREY, ls="--", lw=1)
    ax.text(POLICY, .45, "  20mph default\n  17 Sep 2023", color=GREY, fontsize=9, va="top")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylim(0, None)
    ax.set_title("Overnight, most Welsh built-up roads became 20mph")
    ax.set_ylabel("Collisions on 20/30mph roads\nthat were on a 20mph road")
    ax.legend(frameon=False, loc="center left")
    save(fig, "1_speed_limit_switch.png")

    # ---- 2. indexed trends
    nm = con.execute("select * from nation_monthly").df()
    nm["month"] = pd.to_datetime(nm["month"])
    nm["q"] = nm["month"].dt.to_period("Q").dt.to_timestamp()
    nq = nm.groupby(["nation", "q"])[["cas_built", "cas_fast", "ksi_built"]].sum().reset_index()
    nq = nq[nq.groupby(["nation", "q"])["cas_built"].transform("size") > 0]
    # drop partial quarters (2023Q3 lacks Sept) for the chart
    nq = nq[nq["q"] != pd.Timestamp("2023-07-01")]
    pre = nq[nq["q"] < pd.Timestamp("2023-07-01")]
    base = pre.groupby("nation")[["cas_built", "cas_fast"]].mean()
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, col_, ttl in [(axs[0], "cas_built", "Casualties on 20/30mph roads (where the limit changed)"),
                          (axs[1], "cas_fast", "Casualties on 40mph+ roads (no change: placebo)")]:
        for nat, c, lab in [("W", RED, "Wales"), ("E", NAVY, "England")]:
            s = nq[nq["nation"] == nat]
            ax.plot(s["q"], 100 * s[col_] / base.loc[nat, col_], color=c, lw=2, marker="o", ms=3, label=lab)
        ax.axvline(POLICY, color=GREY, ls="--", lw=1)
        ax.axhline(100, color="black", lw=.6)
        ax.set_title(ttl, fontsize=10)
    axs[0].set_ylabel("Index, Apr 2021-Jun 2023 average = 100")
    axs[0].legend(frameon=False, loc="lower left")
    fig.suptitle("Welsh casualties on built-up roads fell away from England's after 20mph; faster roads didn't",
                 fontweight="bold", y=1.02)
    save(fig, "2_trends_wales_vs_england.png")

    # ---- 3. DiD estimates
    res = pd.DataFrame([did(panel, y) for y in OUTCOMES])
    res.to_csv(REPORTS / "did_results.csv", index=False)
    R["did"] = res.set_index("outcome")[["effect", "lo", "hi", "p"]].round(4).to_dict("index")

    fig, ax = plt.subplots(figsize=(9, 3.8))
    ys = np.arange(len(res))[::-1]
    cols = [GREY if o == "cas_fast" else RED for o in res["outcome"]]
    for y_, (_, r), c in zip(ys, res.iterrows(), cols):
        ax.errorbar(r["effect"], y_, xerr=[[r["effect"] - r["lo"]], [r["hi"] - r["effect"]]],
                    fmt="none", ecolor=c, elinewidth=2, capsize=4)
    ax.scatter(res["effect"], ys, color=cols, s=60, zorder=3)
    for y_, e in zip(ys, res["effect"]):
        ax.text(e, y_ + .22, f"{e:+.0%}", ha="center", fontsize=9, fontweight="bold")
    ax.set_yticks(ys, res["label"])
    ax.set_ylim(-.6, len(res) - .3)
    ax.axvline(0, color="black", lw=.8)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Change in Wales relative to England after Sept 2023 (95% CI)")
    ax.set_title("Difference-in-differences: council area and month fixed effects")
    save(fig, "3_did_estimates.png")

    # ---- 4. event study + pre-trend
    ev = event_study(panel, "cas_built")
    ev.to_csv(REPORTS / "event_study_casualties.csv", index=False)
    R["pre_trend_cas_built"] = {k: round(v, 4) for k, v in pre_trend_test(panel, "cas_built").items()}
    R["pre_trend_ksi_built"] = {k: round(v, 4) for k, v in pre_trend_test(panel, "ksi_built").items()}
    pre_ev = ev[ev["q"] < "2023Q3"]
    R["event_pre_max_abs"] = float(pre_ev["eff"].abs().max())
    R["event_post_mean"] = float(ev[ev["q"] > "2023Q3"]["eff"].mean())

    fig, ax = plt.subplots(figsize=(11, 4.2))
    x = np.arange(len(ev))
    post_mask = (ev["q"] > "2023Q3").to_numpy()
    for msk, c in [(~post_mask, NAVY), (post_mask, RED)]:
        ax.errorbar(x[msk], ev["eff"][msk], yerr=[(ev["eff"] - ev["lo"])[msk], (ev["hi"] - ev["eff"])[msk]],
                    fmt="o", color=c, ecolor=c, elinewidth=1.5, capsize=3, ms=5)
    ax.axhline(0, color="black", lw=.8)
    pol_x = ev.index[ev["q"] == "2023Q3"][0] + .5
    ax.axvline(pol_x, color=GREY, ls="--", lw=1)
    ax.text(pol_x, ax.get_ylim()[1] * .9, "  20mph default", color=GREY, fontsize=9)
    ax.set_xticks(x, ev["q"], rotation=60, fontsize=8)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylabel("Wales vs England, relative to 2023 Q2")
    ax.set_title("Event study: no gap before the change, a lasting gap after it (casualties on 20/30mph roads)")
    save(fig, "4_event_study.png")

    # ---- 5. before / after numbers for Wales
    ba = con.execute("select * from before_after").df()
    ba.to_csv(REPORTS / "before_after.csv", index=False)
    w = ba[ba["nation"] == "W"].set_index("period")
    e = ba[ba["nation"] == "E"].set_index("period")
    R["wales_cas_built_per_year"] = {p: round(float(w.loc[p, "cas_built_per_year"])) for p in ["before", "after"]}
    R["wales_ksi_built_per_year"] = {p: round(float(w.loc[p, "ksi_built_per_year"])) for p in ["before", "after"]}
    R["wales_raw_change_cas_built"] = float(w.loc["after", "cas_built_per_year"] / w.loc["before", "cas_built_per_year"] - 1)
    R["england_raw_change_cas_built"] = float(e.loc["after", "cas_built_per_year"] / e.loc["before", "cas_built_per_year"] - 1)
    # casualties avoided per year = after-period count x (1/(1+effect) - 1)
    eff = R["did"]["cas_built"]["effect"]
    R["wales_casualties_avoided_per_year"] = round(float(w.loc["after", "cas_built_per_year"]) * (1 / (1 + eff) - 1))
    effk = R["did"]["ksi_built"]["effect"]
    R["wales_ksi_avoided_per_year"] = round(float(w.loc["after", "ksi_built_per_year"]) * (1 / (1 + effk) - 1))

    # ---- 6. who gets hurt: deprivation
    dep = con.execute("select * from deprivation").df()
    dep.to_csv(REPORTS / "deprivation.csv", index=False)
    dep["child_share"] = dep["child_pedestrians"] / dep["child_pedestrians"].sum()
    dep["all_share"] = dep["casualties"] / dep["casualties"].sum()
    R["child_ped_ratio_most_vs_least_deprived"] = float(dep.loc[dep.imd_decile == 1, "child_pedestrians"].iloc[0]
                                                        / dep.loc[dep.imd_decile == 10, "child_pedestrians"].iloc[0])
    R["all_cas_ratio_most_vs_least_deprived"] = float(dep.loc[dep.imd_decile == 1, "casualties"].iloc[0]
                                                      / dep.loc[dep.imd_decile == 10, "casualties"].iloc[0])

    hm = con.execute("select * from dow_hour").df().pivot(index="dow", columns="hour", values="n").fillna(0)
    hm = hm.loc[[2, 3, 4, 5, 6, 7, 1]]
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw={"width_ratios": [1, 1.5], "wspace": .25})
    ax = axs[0]
    xb = dep["imd_decile"]
    ax.bar(xb - .2, dep["child_share"], .4, color=RED, label="Child pedestrians (under 16)")
    ax.bar(xb + .2, dep["all_share"], .4, color=GREY, label="All casualties")
    ax.axhline(.1, color="black", lw=.6, ls=":")
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("Home-area deprivation decile (1 = most deprived)")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_title(f"Child pedestrians from the most deprived areas:\n"
                 f"{R['child_ped_ratio_most_vs_least_deprived']:.1f}x the least deprived")
    ax.legend(frameon=False, fontsize=8)
    ax = axs[1]
    im = ax.imshow(hm.values, aspect="auto", cmap="Reds")
    ax.set_yticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    ax.set_title("When collisions happen (GB, 2025):\nweekday school-run and commute peaks")
    fig.colorbar(im, ax=ax, label="Collisions", shrink=.8)
    save(fig, "5_who_and_when.png")
    peak = hm.stack().idxmax()
    R["peak_dow_hour"] = [int(peak[0]), int(peak[1])]

    (REPORTS / "summary.json").write_text(json.dumps(R, indent=1, default=float), encoding="utf-8")
    print(json.dumps(R, indent=1, default=float))


if __name__ == "__main__":
    main()
