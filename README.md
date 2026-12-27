# Did Wales' 20mph limit make roads safer? A difference-in-differences on 583,000 police collision records

On **17 September 2023** Wales became the first UK nation to make **20mph the default limit** on most roads that had been 30mph. It was one of the most argued-about policies in recent UK politics. This project measures what happened to road casualties, using the Department for Transport's police collision records and England as the comparison group.

**Tools:** SQL (DuckDB) to clean and aggregate 583k collisions and 741k casualties into a council-area-by-month panel. Python (pyfixest, pandas, matplotlib) for fixed-effects Poisson difference-in-differences, an event study and the charts.

---

## Key findings

| | Result |
|---|---|
| Did the roads actually change? | Collisions on Welsh 20/30mph roads that happened on a **20mph** road: **13% → 78%**. England: steady at about 28% |
| Casualties on 20/30mph roads | **−19%** relative to England (95% CI −27% to −10%) |
| Killed or seriously injured | **−15%** (CI −24% to −4%) |
| Pedestrians and cyclists | **−23%** (CI −31% to −14%), the largest fall |
| Placebo: 40mph+ roads (not changed) | **+5%**, not significant (CI −2% to +12%) |
| Before the policy, was Wales already diverging? | No: Wales-specific pre-trend of +1.7% a year, p = 0.50 |
| In people | About **410 fewer casualties a year** on Welsh built-up roads, **about 90 of them killed or seriously injured** |

---

## 1. The policy really changed the roads

![Speed limit switch](reports/1_speed_limit_switch.png)

Before trusting any effect, I checked that the treatment happened. Within a quarter, the share of collisions on Welsh 20/30mph roads that happened under a 20mph limit jumped from 13% to over 60%, then settled near **78%**. England barely moved.

This also shapes the method. Because the recorded speed limit *is* the policy, I count outcomes on **"built-up roads" = 20mph or 30mph combined**. That covers the same streets before and after, whichever limit they carry.

## 2. Welsh casualties fell away from England's, but only where the limit changed

![Trends](reports/2_trends_wales_vs_england.png)

- **Left:** casualties on 20/30mph roads, indexed to the pre-policy average. Wales and England track each other until autumn 2023, then Wales drops to 70–80 while England stays near 90–95.
- **Right:** casualties on **40mph+ roads**, which the policy didn't touch. Wales is noisier (smaller numbers) but shows no break. If the fall on built-up roads were caused by something else, such as weather, policing or a reporting change, it would show here too.

Raw numbers: casualties on Welsh built-up roads fell from **2,366 a year to 1,784 (−25%)**; England's fell 7% over the same period.

## 3. Difference-in-differences

![DiD estimates](reports/3_did_estimates.png)

Poisson regression on 19,344 council-area-months (290 English and 22 Welsh council areas × 62 months), with **council-area fixed effects** (each area's own baseline) and **month fixed effects** (anything that hit the whole country, such as weather, fuel prices or post-Covid traffic recovery). Standard errors are clustered by council area.

| Outcome (20/30mph roads unless stated) | Effect | 95% CI | p |
|---|---|---|---|
| Injury collisions | **−19%** | −28% to −10% | <0.001 |
| Casualties | **−19%** | −27% to −10% | <0.001 |
| Killed or seriously injured (severity-adjusted) | **−15%** | −24% to −4% | 0.007 |
| Pedestrian and cyclist casualties | **−23%** | −31% to −14% | <0.001 |
| Placebo: casualties on 40mph+ roads | +5% | −2% to +12% | 0.17 |

## 4. Event study: no gap before, a lasting gap after

![Event study](reports/4_event_study.png)

The same model with a separate Wales effect for every quarter, relative to 2023 Q2:
- **Before September 2023**, every quarter's confidence interval covers zero. Wales and England were moving together, which is the key assumption a difference-in-differences relies on. A formal test of a Wales-only pre-trend gives +1.7% a year (p = 0.50).
- **After**, the gap opens straight away and holds at about −15% to −28% for **11 quarters**, through mid-2026. It isn't fading.

## 5. Who gets hurt, and when

![Who and when](reports/5_who_and_when.png)

- **Child pedestrians from the most deprived tenth of neighbourhoods are 4.8× as many as from the least deprived** (all casualties: 1.8×). Built-up-road safety is an inequality issue, which is part of why pedestrian outcomes matter most here.
- Collisions peak on **weekday afternoons (3–6pm)**, with Friday 3pm the busiest hour of the week, and a sharp 8am peak. Those are the school-run and commute hours, when 20mph streets carry the most children.

---

## Method

| Step | Detail |
|---|---|
| Data | DfT STATS19 road safety open data: every police-reported injury collision in Great Britain. Collision and casualty files for 2021–2025 (published) plus 2026 (provisional) |
| Cleaning (SQL) | Dates parsed; each collision mapped to its council area (ONS code) and nation; deduplicated on collision index; casualties joined by collision ([`sql/01_load.sql`](sql/01_load.sql)) |
| Panel (SQL) | Council area × month, Apr 2021 (after lockdowns) to Jun 2026 (last complete provisional month). September 2023 is dropped as a part-treated month. Council areas must appear in all six years, so boundary or code changes can't create fake zero months ([`sql/02_panel.sql`](sql/02_panel.sql)) |
| Severity | Police forces record injury severity in different ways. I use DfT's **severity-adjusted** probability that each casualty was serious, so a mix of recording systems can't create or hide an effect |
| Model | Poisson pseudo-maximum likelihood with council-area and month fixed effects; standard errors clustered by council area (`pyfixest.fepois`) |
| Checks | Placebo on unchanged roads (40mph+); quarterly event study; pre-period Wales-specific trend test |
| Comparison group | England. Scotland is left out because it is rolling out its own 20mph programme |

## Limitations

- **No traffic volumes.** These are casualty counts, not rates per mile driven. If Welsh traffic on built-up roads fell relative to England's, part of the effect would be less driving rather than safer driving. The placebo on faster roads argues against a broad Wales-wide traffic fall, but can't rule out a fall on built-up roads specifically.
- **Police-reported injuries only.** STATS19 misses some injuries, especially minor ones and cyclist-only falls. That matters only if reporting in Wales changed relative to England at the same moment.
- **The policy was revised.** After a 2024 review, Welsh councils returned some roads to 30mph. The estimate is the effect of the policy *as it was actually applied*, which by 2025 still meant about 78% of built-up-road collisions were on 20mph roads.
- **2026 is provisional** and may be revised by DfT.
- **England isn't untreated.** Some English councils expanded 20mph zones during the period (England's share rose from 22% to 29%), which, if anything, makes the Welsh effect *understated*.

## Run it yourself

```bash
pip install -r requirements.txt
# Download into one folder (rename to drop the "dft-road-casualty-statistics-" prefix):
#   collision-last-5-years.csv, casualty-last-5-years.csv,
#   collision-provisional-2026.csv, casualty-provisional-2026.csv
# from https://www.gov.uk/government/statistical-data-sets/road-safety-open-data
python run.py --data path/to/folder      # about 1 minute
```

Raw data isn't committed. Every chart and table in `reports/` is rebuilt by `run.py`, with headline numbers in [`reports/summary.json`](reports/summary.json).

```
├── run.py                   # panel → fixed-effects Poisson DiD, event study, placebo, charts
├── sql/
│   ├── 01_load.sql          # load and clean collisions and casualties
│   ├── 02_panel.sql         # council area × month panel, built-up vs faster roads
│   └── 03_descriptive.sql   # speed-limit mix, trends, before/after, deprivation, time of day
└── reports/                 # charts (PNG), result tables (CSV), summary.json
```

*Source: Department for Transport, Road Safety Data (STATS19), licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).*
