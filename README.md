# Government left-right ideology vs. national happiness

A descriptive, correlational analysis of whether a country's government economic
left-right position is associated with its national happiness (life evaluation),
before and after controlling for GDP per capita and social support.

**Headline result:** it is not, in either specification. The association is
statistically indistinguishable from zero. By contrast, state fragility /
conflict status separates mean happiness by **1.32 points** on the 0–10 scale
(Welch p = 3.4e-09). See `output/summary.md` for the full numbers.

This is Phase 1 — the baseline ideology-vs-happiness check. Affordability and
welfare-effort composite (PCA) phases are separate and not in this repo.

## Contents

| Path | What it is |
|---|---|
| `build_dataset.py` | Ingests sources, maps to ISO3, builds both analysis panels |
| `analyze.py` | Statistics, figures, and `output/summary.md` |
| `tests/test_pipeline.py` | 19 targeted tests (see [Tests](#tests)) |
| `data/merged_dataset.csv` | Main panel: ideology vs. WHR 2023–2025 (n = 140) |
| `data/merged_dataset_contemporaneous.csv` | Time-matched panel (n = 124) |
| `data/contemporaneous_dropped.csv` | Countries the time-match cannot cover |
| `output/summary.md` | Full results, caveats, and sensitivity tables |
| `output/join_diagnostics.md` | Every country dropped or unmatched, both directions |

## Setup and running

Requires Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/pip install pandas openpyxl pyreadr plotly kaleido scipy statsmodels pycountry pytest

# Raw source data is not tracked (see .gitignore); fetch it first:
mkdir -p data
curl -sL --retry 3 "https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData" -o data/vdem.RData
curl -sL "https://files.worldhappiness.report/WHR26_Data_Figure_2.1.xlsx" -o data/WHR26_Data_Figure_2.1.xlsx

.venv/bin/python build_dataset.py   # writes data/*.csv, output/join_diagnostics.md
.venv/bin/python analyze.py         # writes output/summary.md and figures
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
`output/summary.md`: **Australia** (`govlr_year` 2019, so pre-dating the May 2022
change of government) and **Somalia** (`govlr_year` 1984 — a 41-year gap).

### Two specifications

1. **Main (2023–2025).** Ideology vs. WHR's published 2023–2025 three-year
   average. Maximum coverage (n = 140), maximum time misalignment.
2. **Contemporaneous.** Each country's happiness is taken from the WHR row
   matching *its own* `govlr_year`, so both variables describe the same period.
   Because WHR rows are themselves three-year trailing averages, this match is
   **approximate by construction**.

Neither is strictly better; they trade time alignment against coverage, so both
are reported.

### Coverage costs of the contemporaneous match

- WHR's panel starts in **2011**, so countries with `govlr_year` before then
  cannot be matched. WHR also published **no 2013 report**, so 2013 ideology
  readings have no row to match. The match is strict exact-year: no snapping to
  a neighbouring year. n = 140 → **124**; the 16 dropped countries and their
  `govlr_year` values are listed in `output/summary.md` and
  `data/contemporaneous_dropped.csv`.
- **WHR only publishes the six-factor "Explained by:" decomposition from 2019
  onward.** Earlier rows carry the life-evaluation score alone. Since most
  `govlr_year` values pre-date 2019, the *covariate-controlled* contemporaneous
  results rest on only **n = 33** countries (exactly the `govlr_year == 2019`
  set), against n = 124 for the raw correlation. Both sample sizes are reported
  per row; they are not interchangeable.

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
  years for Somalia). The contemporaneous specification fixes that at the cost
  of coverage, and its controlled estimate rests on n = 33.
- The covariate-controlled result does **not** clear p < 0.05 in either
  specification and should not be read as evidence of a relationship.
- The two FCS lists are **hand-transcribed from PDFs** — the single largest
  unverifiable input in the pipeline. Tests pin them (see below), which prevents
  silent drift but does not prove the transcription is correct.
- One WHR name maps to no ISO3 code by design (`North Cyprus`), as does
  `Somaliland Region`; both are excluded and reported.

## Tests

```bash
.venv/bin/python -m pytest tests/ -v
```

19 tests, deliberately scoped to things that would change a *published number*
rather than to coverage:

1. **ISO3 mapping** — every WHR country maps, except a pinned known-unmappable
   set; manual overrides don't silently contradict `pycountry` (catches an
   upstream rename).
2. **Latest-year selection** — `load_vdem_govlr` returns the newest year, and
   ignores rows where `govlr` is missing.
3. **Exact-year contemporaneous match** — asserts the matched happiness is the
   `Year == govlr_year` row, and that a 2013 or pre-2011 reading lands in
   `dropped` rather than snapping to a neighbouring year.
4. **Residual/label alignment** — regression test for the mislabelling bug
   above; asserts the surviving identifiers, not just the count.
5. **Partial correlation agrees with OLS** — p-values must match to tolerance on
   both panels. This is the test that caught the degrees-of-freedom bug.
6. **FCS list integrity** — well-formed ISO3 codes, `XKX` handled deliberately,
   pinned list sizes (36 / 38) and pinned symmetric difference, plus the
   headline 1.324-point gap pinned directly.

## Licence and data terms

Code in this repository may be reused freely. The V-Dem, World Happiness Report,
and World Bank source data remain subject to their providers' own terms and
citation requirements — cite them directly, not this repository, when reusing
the underlying data.
