# Government left-right ideology vs. national happiness

Code and data for **Part 1** of a three-part series on what actually predicts
national happiness, published on Medium: *[article title — link to follow]*.

Part 1 (this repo) tests the obvious hypothesis: does the economic left-right
position of a country's government predict how its citizens rate their lives?
Part 2 turns to affordability outcomes — housing, healthcare, childcare,
education — and Part 3 asks which of those carries the weight. Those phases are
separate work and are not in this repository.

A descriptive, correlational analysis of whether a country's government economic
left-right position is associated with its national happiness (life evaluation),
before and after controlling for GDP per capita and social support.

**Headline result:** no statistically significant association appears in either
specification, under conventional or heteroskedasticity-robust inference. That
is a failure to reject, not a demonstration that the association is zero — the
controlled interval still spans roughly [-0.31, 0.02]. By contrast, state
fragility / conflict status separates mean happiness by **1.32 points** on the
0–10 scale (Welch p = 3.4e-09), though that is an unadjusted group comparison
on a subset of the FCS list, not a causal estimate. See `output/summary.md` for
the full numbers.

## Contents

| Path | What it is |
|---|---|
| `build_dataset.py` | Ingests sources, maps to ISO3, builds both analysis panels |
| `analyze.py` | Statistics, figures, and `output/summary.md` |
| `tests/test_pipeline.py` | 21 targeted test cases in 8 groups (see [Tests](#tests)) |
| `data/merged_dataset.csv` | Main panel: ideology vs. WHR 2023–2025 (n = 140) |
| `data/merged_dataset_year_aligned.csv` | Year-aligned panel (n = 124) |
| `data/year_aligned_dropped.csv` | Countries the year-aligned match cannot cover |
| `output/summary.md` | Full results, caveats, and sensitivity tables |
| `output/join_diagnostics.md` | Every country dropped or unmatched, both directions |
| `output/scatter_raw.{html,png}` | Main-spec raw scatter (ideology vs. happiness) |
| `output/scatter_residualized.{html,png}` | Main-spec added-variable (residualized) scatter |
| `output/scatter_raw_year_aligned.{html,png}` | Year-aligned raw scatter |
| `LICENSE` | MIT licence covering the code in this repository |

## Setup and running

Requires Python 3.12.

```bash
git clone https://github.com/Tsardoz/happiness.git
cd happiness

python3.12 -m venv .venv
.venv/bin/pip install pandas openpyxl pyreadr plotly kaleido scipy statsmodels pycountry pytest

# Raw source data is not tracked (see .gitignore); fetch it first:
mkdir -p data
curl -sL --retry 3 "https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData" -o data/vdem.RData
curl -sL --retry 3 "https://files.worldhappiness.report/WHR26_Data_Figure_2.1.xlsx" -o data/WHR26_Data_Figure_2.1.xlsx

.venv/bin/python build_dataset.py   # writes data/*.csv, output/join_diagnostics.md
.venv/bin/python analyze.py         # writes output/summary.md and scatter_*.{html,png}
.venv/bin/python -m pytest tests/ -v
```

## Data sources

**V-Dem Country-Year Full+Others v16** — government ideology.
`https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData`
(accessed 2026-08-19). Citation: Coppedge et al. (2026), *V-Dem Country-Year
Dataset v16*, https://doi.org/10.23696/vdemds26.

**World Happiness Report 2026, Data for Figure 2.1** — happiness and the six
explanatory factors, country-year panel 2011–2025.
`https://files.worldhappiness.report/WHR26_Data_Figure_2.1.xlsx`
(accessed 2026-08-19). Citation: Helliwell, Layard, Sachs, De Neve, Aknin &
Wang (eds.) (2026), *World Happiness Report 2026*, University of Oxford:
Wellbeing Research Centre.

**World Bank Fragile and Conflict-affected Situations (FCS)** — two vintages,
both hand-transcribed to ISO3 sets in `analyze.py` (accessed 2026-08-19):

- FY26: `https://thedocs.worldbank.org/en/doc/5c7e4e268baaafa6ef38d924be9279be-0090082025/original/FCSListFY26.pdf`
- FY19 ("Harmonized List of Fragile Situations FY 19", within the historical memo):
  `https://thedocs.worldbank.org/en/doc/b7176d1485821af6f7638e63e266c717-0090082025/original/FCSList-FY06toFY25.pdf`

## Methodology

### The ideology measure, and why it is not what was originally specified

`v2exlrgen_osp` — the variable this analysis was originally designed around —
**does not exist in V-Dem v16**. The closest defensible analogue is
`v2xpas_economic_government`, V-Dem's Government Coalition Economic Left-Right
Index: a seat/vote-share-weighted average of governing parties' expert-coded
economic left-right position (`v2pariglef`), derived from the V-Party dataset.
Higher = more economically right-wing.

**This variable stops in 2019.** V-Party has not been updated since, so there is
no V-Dem/V-Party measure of government ideology for WHR's 2023–2025 window. This
is a hard data ceiling, not a solvable engineering problem.

Each country is therefore assigned its **latest available** observation, and that
year is carried through the pipeline as `govlr_year` so the staleness is auditable
per country. `govlr_year` ranges 1984–2019 (median 2017). Worked examples in
`output/summary.md`: **Australia** (`govlr_year` 2019, so pre-dating both the May
2022 change of government and the May 2026 budget's negative gearing and capital
gains changes — neither is visible to this measure) and **Somalia**
(`govlr_year` 1984 — a 41-year gap).

### Two specifications

1. **Main (2023–2025).** Ideology vs. WHR's published 2023–2025 three-year
   average. Maximum coverage (n = 140), maximum time misalignment.
2. **Year-aligned.** Each country's happiness is taken from the WHR row whose
   reporting year equals *its own* `govlr_year`.

Neither is strictly better; they trade time alignment against coverage, so both
are reported.

### Why "year-aligned" and not "contemporaneous"

This specification was previously called *contemporaneous*. That name overstated
what it does, for two reasons:

- **WHR rows are three-year trailing averages.** The `Year` column labels the
  *end* of the window, so the `govlr_year = 2019` row averages roughly 2017–2019.
- **V-Party codings are election-anchored.** `govlr` describes the coalition
  formed at a given election, not a continuously-updated annual reading.

So a country coded in 2019 is paired with a happiness window that may
substantially predate the government being coded — up to two of its three years
can fall under the previous government. The match aligns the **ending year** of
the happiness window with the ideology coding year; it does **not** measure
happiness during that government's tenure, and should not be presented as a
same-period comparison.

### Coverage costs of the year-aligned match

- WHR's panel starts in **2011**, so countries with `govlr_year` before then
  cannot be matched. The WHR 2026 "Data for Figure 2.1" workbook also contains
  **no `Year == 2013` row** (its panel runs 2011, 2012, 2014, …, 2025), so the 9
  countries with `govlr_year = 2013` have nothing to match against. That is a
  gap in this workbook's panel, **not** an absence of a 2013 edition of the
  report — World Happiness Report 2013 was published. The match is strict
  exact-year: no snapping to a neighbouring year. n = 140 → **124**; the 16
  dropped countries and their `govlr_year` values are listed in
  `output/summary.md` and `data/year_aligned_dropped.csv`.
- **WHR only publishes the six-factor "Explained by:" decomposition from 2019
  onward.** Earlier rows carry the life-evaluation score alone. Since most
  `govlr_year` values pre-date 2019, the *covariate-controlled* year-aligned
  results rest on only **n = 33** countries (exactly the `govlr_year == 2019`
  set), against n = 124 for the raw correlation. Both sample sizes are reported
  per row; they are not interchangeable. Note that this subset is *selected*,
  not merely small.

### Separating re-timing from re-sampling

Comparing the two specifications head-to-head changes the happiness period *and*
the sample (140 → 124 raw, 140 → 33 controlled), so any difference between them
is not attributable to timing alone. `summary.md` therefore reports a **third
column**: the main 2023–2025 happiness values restricted to the year-aligned
sample membership. Reading across then isolates each effect.

On the raw correlation, re-sampling moves r by +0.031 and re-timing by only
+0.006. On the controlled coefficient, re-sampling accounts for the entire sign
flip (-0.6093 → +0.1273 while still using 2023–2025 happiness), with re-timing
contributing -0.0197. The headline conclusion is unchanged, but the *reason* is
now attributable.

### Controls, and the affine-transform assumption

GDP per capita and social support are controlled for using WHR's
`Explained by: ...` columns. These are affine transforms of the raw covariates
(coefficient × (value − Dystopia baseline)), and OLS is invariant to affine
transformation of a regressor — **but only if a single pooled coefficient and a
single global Dystopia baseline are applied to every country**, which is how
WHR's published methodology works. If a future WHR edition regionally- or
period-adjusts that baseline, the equivalence would break *silently*. The
assumption is stated explicitly in `output/summary.md` so it stays auditable.

### Time-matched conflict classification

Fragility is not fixed over time, so the FCS exclusion is run against two
vintages: **FY26** (period-appropriate for 2023–2025 happiness) and **FY19**
(period-appropriate for when `govlr` was coded). Within the joined sample the
lists disagree on 12 countries — 7 added, 5 dropped.

**Ukraine is the load-bearing case:** FCS in FY26 (post-2022 invasion) but not in
FY19, which pre-dates it. Its `govlr` was coded at or before 2019, i.e. pre-war.
Neither classification is simply wrong — they answer different questions — so
both are reported rather than one being chosen.

### Statistical corrections made during review

- **Partial-correlation degrees of freedom.** The partial correlation's p-value
  and CI previously came from `scipy.stats.pearsonr` on the residuals, which
  assumes df = n − 2 and so ignored the degrees of freedom already spent
  partialling out the covariates. This made p slightly anti-conservative and
  disagreed with the algebraically equivalent OLS t-test. Now uses
  **df = n − 2 − k** (matching OLS residual df) and Fisher-z
  SE = 1/√(n − k − 3). Main-spec partial p: 0.0776 → **0.0798**, now identical
  to the OLS p. A test asserts the two paths agree.
- **Residual/label alignment.** Residuals are computed on the covariate-complete
  subset; `partial_correlation` now returns that surviving index so figure
  labels are subset to match. Previously labels came from the full frame, which
  would have silently mislabelled every point on the residualized scatter as
  soon as any covariate was missing.
- **Small-n confidence intervals.** The Fisher-z SE is `+inf` at n = 3 and `nan`
  below, which silently produced a `[-1, 1]` interval. Now returns explicit NaN
  below a minimum, and the sensitivity guard checks the covariate-complete
  count (the quantity actually consumed) rather than the raw count.
- **Bootstrap independence.** `spearman_with_ci` previously re-seeded from a
  fixed seed on every call, so every bootstrap in a run drew *identical*
  resampling indices — reproducible but not independent. Now spawns a child
  stream from one run-level `SeedSequence`: independent draws, still
  deterministic (reproducibility depends on call order, which `main()` fixes).
- **Heteroskedasticity-robust inference.** Conventional OLS standard errors
  assume homoskedastic errors, which cross-country data routinely violates.
  `ols_with_hc3` now reports **HC3** robust p-values and CIs alongside the
  conventional ones for both specifications; the point estimate is unchanged, so
  the two p-values describe one estimate under two variance assumptions. On the
  main controlled coefficient HC3 is the more conservative of the two
  (p = 0.0798 → **0.0959**), i.e. the conventional figure slightly overstates
  the evidence. The partial correlation stays tied to the *conventional* t-test
  by construction, which is what the OLS-agreement test pins.

### Other conventions

- Joins are on **ISO3**, never country-name strings. `pycountry` plus an
  explicit override dict handles WHR's spellings ("Türkiye", "Côte d'Ivoire",
  "Lao PDR", "DR Congo", …). Kosovo uses `XKX` to match V-Dem's own non-ISO
  code. Countries present in one source but not the other are **reported, not
  silently dropped** — see `output/join_diagnostics.md`.
- Regions use V-Dem's `e_regionpol_6C`; the Nordic exclusion is a separate
  hand-specified set, since the Nordics sit inside a large heterogeneous region.

## Interpretation limits

- **Correlational only. No causal claim in either direction.** Reverse causality
  is at least as plausible: a country's happiness or economic performance may
  shape which government it elects.
- The main specification compares variables measured 4+ years apart (up to 41
  years for Somalia). The year-aligned specification narrows that gap at the cost
  of coverage, and its controlled estimate rests on a *selected* n = 33 (exactly
  the `govlr_year == 2019` countries).
- The covariate-controlled result does **not** clear p < 0.05 in either
  specification, under conventional or HC3 inference, and should not be read as
  evidence of a relationship. It is equally not evidence that the association is
  zero — the intervals remain wide.
- **Results are country-weighted, not population-weighted.** Every country
  contributes one observation, so Iceland and India carry equal weight. These are
  associations across national observations, not statements about the average
  person; a population-weighted analysis could differ substantially.
- **The FCS descriptive gap covers a selected subset of the FCS list.** The
  1.32-point difference is computed over only the **21** FY26 FCS countries that
  survive into the joined sample, out of **38** on the published FY26 list. The
  other 17 drop out for two different reasons: **Afghanistan** alone has a WHR
  2023–2025 score but no usable `v2xpas_economic_government` value, so it is lost
  to the ISO3 join; the remaining 16 (South Sudan, Syria, Sudan, Haiti, Central
  African Republic, Burundi, Eritrea, …) are not reported in WHR's 2023–2025
  window at all. The excluded countries are not a random subset — and some
  absences plausibly track the severity of fragility itself — so the gap
  describes this analytical sample and is not representative of all FCS countries.
- **All confidence intervals understate total uncertainty.** They treat the
  V-Party expert-coded ideology estimates and the Gallup-derived WHR national
  means as *observed without error*. Both carry real measurement uncertainty
  (V-Dem publishes credible intervals; WHR publishes sampling intervals around
  each national average, typically ~1,000 respondents per country-year; three-year
  averaging smooths further). None of it is propagated, so the intervals reflect
  regression sampling variability only. Measurement error in `govlr` would, if
  anything, attenuate the estimated association toward zero.
- The two FCS lists are **hand-transcribed from PDFs** — the single largest
  unverifiable input in the pipeline. Tests pin them (see below), which prevents
  silent drift but does not prove the transcription is correct.
- One WHR name maps to no ISO3 code by design (`North Cyprus`), as does
  `Somaliland Region`; both are excluded and reported.

## Tests

```bash
.venv/bin/python -m pytest tests/ -v
```

21 test cases in 8 groups, deliberately scoped to things that would change a
*published number* rather than to coverage:

1. **ISO3 mapping** — every WHR country maps, except a pinned known-unmappable
   set; manual overrides don't silently contradict `pycountry` (catches an
   upstream rename).
2. **Latest-year selection** — `load_vdem_govlr` returns the newest year, and
   ignores rows where `govlr` is missing.
3. **Exact-year year-aligned match** — asserts the matched happiness is the
   `Year == govlr_year` row, and that a 2013 or pre-2011 reading lands in
   `dropped` rather than snapping to a neighbouring year.
4. **Residual/label alignment** — regression test for the mislabelling bug
   above; asserts the surviving identifiers, not just the count.
5. **Partial correlation agrees with OLS** — p-values must match to tolerance on
   both panels. This is the test that caught the degrees-of-freedom bug.
6. **FCS list integrity** — well-formed ISO3 codes, `XKX` handled deliberately,
   pinned list sizes (36 / 38) and pinned symmetric difference, plus the
   headline 1.324-point gap pinned directly.
7. **HC3 changes inference, not the estimate** — the robust path must return the
   same coefficient and sample as the conventional fit, with its own p-value and
   a CI that brackets the estimate.
8. **Same-sample comparison is not vacuous** — pins that the third column really
   uses 2023–2025 happiness on the year-aligned membership (124 / 33), that its
   happiness values differ from the year-aligned ones, and that re-sampling alone
   flips the sign of the controlled coefficient.

## Licence and data terms

The **code** in this repository is released under the MIT Licence — see
[`LICENSE`](LICENSE) (Copyright (c) 2026 Andrew Walsh).

The MIT grant covers this repository's own code and generated outputs only. It
does **not** relicense the underlying data. The V-Dem, World Happiness Report, and
World Bank sources remain subject to their providers' own terms and citation
requirements: cite them directly, not this repository, when reusing the
underlying data. See [Data sources](#data-sources) for the citations.

Note that the raw source files are deliberately untracked (see `.gitignore`); the
tracked `data/*.csv` files are derived panels, and the two World Bank FCS lists
are hand-transcribed into `analyze.py` rather than redistributed.
