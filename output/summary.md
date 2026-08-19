# Government left-right ideology vs. national happiness

## Caveats (read first)

1. **Ideology data is stale, not contemporaneous.** `v2exlrgen_osp` (the variable originally requested) does not exist in V-Dem v16. The closest analogue, `v2xpas_economic_government` (V-Party-based, seat/vote-share-weighted average of governing parties' economic left-right position), is only available through **2019** because the V-Party dataset has never been updated since. Each country's value here is its **latest available year** (`govlr_year`, ranging 1984-2019, median around 2017), compared against WHR's **2023-2025** happiness average. This is a same-variable, different-period comparison, not the aligned 2023-2025-vs-2023-2025 comparison originally specified.
2. **Affine-transform assumption for the covariate control.** Controlling for WHR's `Explained by: Log GDP per capita` / `Explained by: Social support` columns is treated as equivalent to controlling for raw log GDP per capita / raw social support. This holds *only if* WHR applies one pooled regression coefficient and one global Dystopia baseline to every country (as its published methodology does) rather than a regionally- or period-adjusted baseline; if that assumption changes in a future WHR edition, this shortcut would silently stop being valid.
3. **Correlational only, no causal claim.** No causal direction is implied. Reverse causality is plausible: a country's happiness or economic performance may shape which government it elects, rather than government ideology shaping happiness.

## `govlr_year` distribution (staleness detail)

Per-country year of the latest available `v2xpas_economic_government` observation used as `govlr` in this analysis. Distribution across the joined sample (n = 140):

| Year | Countries |
|---|---|
| 2019 | 33 |
| 2018 | 22 |
| 2017 | 20 |
| 2016 | 28 |
| 2015 | 14 |
| 2014 | 6 |
| 2013 | 9 |
| 2012 | 1 |
| 2011 | 2 |
| 2007 | 1 |
| 2006 | 1 |
| 2003 | 1 |
| 1997 | 1 |
| 1984 | 1 |

**Worked example - Australia:** `govlr_year` = 2019, coded `govlr` = 0.703. Australia's most recent V-Party coding predates the May 2022 change of government (from the Liberal-National Coalition to a Labor government), so the ideology value used here reflects the pre-2022 Coalition government, not the government in office during any part of WHR's 2023-2025 happiness window. This is a concrete instance of the staleness problem described in caveat 1 above, not a special case limited to Australia.

**Worst case - Somalia:** `govlr_year` = 1984, i.e. a **41-year gap** between when its government ideology was coded and the end of WHR's 2023-2025 happiness window. This is disclosed inside the `1984-2019` range in caveat 1 above, but is called out separately here because a gap of that size is not meaningfully a measurement of the same political period at all. It is excluded entirely from the contemporaneous specification below (WHR's panel starts in 2011).

## Headline: state fragility vs. government ideology as explanations of happiness

This is a **descriptive mean comparison, not a correlation**: it groups countries by World Bank FY26 Fragile and Conflict-affected Situations (FCS) status (source: [World Bank FY26 FCS list](https://thedocs.worldbank.org/en/doc/5c7e4e268baaafa6ef38d924be9279be-0090082025/original/FCSListFY26.pdf?lang=en), accessed 2026-08-19; FY26 is the most recent edition published under the classic unified FCS methodology before the World Bank split it into separate FCV lists starting FY2027) and compares mean WHR happiness between the two groups, to give a sense of how much of the cross-country happiness range tracks state fragility/conflict versus how much (essentially none, per the correlations above and below) tracks government ideology.

- FCS countries in the joined sample: n = 21, mean happiness = 4.531 (SD = 0.672)
- Non-FCS countries: n = 119, mean happiness = 5.855 (SD = 1.020)
- Difference (non-FCS minus FCS) = 1.324 points on the 0-10 life evaluation scale
- Welch's t-test: t = 7.611, p = 3.44e-09
- Mann-Whitney U (rank-based, distribution-free check): U = 2106.0, p = 5.87e-07
- For comparison, the raw govlr-happiness Pearson r above is -0.012 (not significant, p = 0.8848). FCS status separates mean happiness by 1.32 points (Welch t-test p = 3.44e-09, Mann-Whitney p = 5.87e-07); government ideology does not separate happiness by a statistically distinguishable amount at all in this sample.

## Sample

- n = 140 countries joined on ISO3 (see `join_diagnostics.md` for countries dropped or unmatched on either side).

## Raw bivariate correlation (uncontrolled)

- Pearson r = -0.012, 95% CI [-0.178, 0.154], p = 0.8848, n = 140
- Spearman rho = -0.039, 95% bootstrap CI [-0.206, 0.129], p = 0.6490, n = 140
- See `scatter_raw.html` / `.png`.

## Controlled for log GDP per capita + social support

- OLS coefficient on govlr = -0.6093, 95% CI [-1.2920, 0.0734], p = 0.0798, n = 140
- Partial correlation (residualized) r = -0.150, 95% CI [-0.309, 0.018], p = 0.0798, n = 140
- This does not clear the conventional p < 0.05 threshold (p = 0.0798). It should not be interpreted as evidence of a relationship between government ideology and happiness once GDP and social support are controlled for. The point estimate and confidence interval are reported above as given, without further characterization.
- Full OLS R-squared = 0.713
- See `scatter_residualized.html` / `.png` (added-variable plot).

## Sensitivity checks

Leave-one-region-out (using V-Dem's `e_regionpol_6C`), a Nordic-specific exclusion, a restriction to less-stale ideology readings (`govlr_year >= 2017`), and two time-matched Fragile and Conflict-affected Situations (FCS) exclusions: the World Bank FY26 list (matching WHR's 2023-2025 happiness period, as used in the Headline section above) and the World Bank FY19 "Harmonized List of Fragile Situations" (matching the ~2015-2019 period `govlr` was mostly coded in):

| Exclusion | n | raw Pearson r | raw 95% CI | raw Spearman rho | n (partial) | partial r (GDP+social support) |
|---|---|---|---|---|---|---|
| None (full sample) | 140 | -0.012 | [-0.18, 0.15] | -0.039 | 140 | -0.150 |
| Excl. Eastern Europe & Central Asia | 113 | 0.036 | [-0.15, 0.22] | 0.026 | 113 | -0.121 |
| Excl. Latin America & Caribbean | 120 | -0.024 | [-0.20, 0.16] | -0.053 | 120 | -0.141 |
| Excl. Middle East & North Africa | 125 | 0.013 | [-0.16, 0.19] | -0.009 | 125 | -0.105 |
| Excl. Sub-Saharan Africa | 105 | -0.122 | [-0.31, 0.07] | -0.123 | 105 | -0.275 |
| Excl. Western Europe & North America | 116 | -0.014 | [-0.20, 0.17] | -0.044 | 116 | -0.137 |
| Excl. Asia & Pacific | 121 | -0.021 | [-0.20, 0.16] | -0.063 | 121 | -0.140 |
| Excl. Nordics (FIN/ISL/DNK/SWE/NOR) | 135 | 0.008 | [-0.16, 0.18] | -0.024 | 135 | -0.129 |
| Restrict to govlr_year >= 2017 | 75 | -0.095 | [-0.32, 0.13] | -0.117 | 75 | -0.112 |
| Excl. FCS (FY26, happiness-period 2023-2025) | 119 | -0.173 | [-0.34, 0.01] | -0.165 | 119 | -0.095 |
| Excl. FCS (FY19, ideology-period, contemporaneous w/ govlr) | 121 | -0.074 | [-0.25, 0.11] | -0.069 | 121 | -0.162 |

- Dropping the 5 Nordic countries shifts the raw Pearson r from -0.012 to 0.008 (change of -0.020). This is a small shift, suggesting the raw association is not solely an artifact of the Nordic cluster.
- Dropping the 21 World Bank **FY26** FCS countries (happiness-period; 119 of 140 remain) shifts the raw Pearson r from -0.012 to -0.173 (change of +0.160) and the partial r (GDP+social support) from -0.150 to -0.095. This is a non-trivial shift, so conflict/fragility status is a meaningful part of what the uncontrolled and controlled correlations pick up.
- Dropping the World Bank **FY19** FCS countries instead (ideology-period; 121 of 140 remain) shifts the raw Pearson r from -0.012 to -0.074 (change of +0.061) and the partial r from -0.150 to -0.162. This differs noticeably from the FY26-based exclusion above, which is expected given the classification differences listed below (Ukraine in particular).

Mechanically, this divergence is expected rather than contradictory: FCS countries span nearly the full range of `govlr` while clustering at low happiness, so including them adds scatter that flattens the raw slope toward zero, and removing them lets the (still weak) raw relationship show through more clearly, whereas the GDP and social-support controls were already absorbing much of that same fragility-driven variance in the controlled specification, so excluding FCS countries there leaves less left-over variance for `govlr` to explain and the partial correlation shrinks further toward zero. This is offered as a descriptive observation about how the two statistics respond to this exclusion, not a tested claim about the underlying mechanism.

- Countries dropped by the FY26 FCS exclusion (World Bank FY26 list, ISO3 codes present in this joined sample, n = 21): Burkina Faso, Cameroon, Chad, Comoros, Congo, DR Congo, Ethiopia, Iraq, Lebanon, Libya, Mali, Mozambique, Myanmar, Niger, Nigeria, Somalia, State of Palestine, Ukraine, Venezuela, Yemen, Zimbabwe

### FY19 vs. FY26 FCS classification differences

Fragility/conflict status is not fixed over time, and the two lists disagree on 12 countries within this joined sample (both sourced and dated as noted in the code comments above `FCS_FY19_ISO3` / `FCS_FY26_ISO3`):

- Newly FCS as of FY26 (not FCS in FY19), n = 7: BFA (Burkina Faso), CMR (Cameroon), ETH (Ethiopia), NER (Niger), NGA (Nigeria), UKR (Ukraine), VEN (Venezuela)
- No longer FCS as of FY26 (was FCS in FY19), n = 5: CIV (Côte d’Ivoire), GMB (Gambia), LBR (Liberia), TGO (Togo), XKX (Kosovo)

**Ukraine is the clearest case:** it is classified FCS in the FY26 list (Russia's full-scale invasion began February 2022) but was **not** on the FY19 list, since that predates the invasion. Ukraine's `govlr` was coded from V-Party data at or before 2019, i.e. before the war, so the FY19 (ideology-period) exclusion correctly treats pre-war Ukraine as non-fragile for the purpose of matching conflict status to when `govlr` was actually measured, while the FY26 (happiness-period) exclusion correctly treats Ukraine as fragile for the purpose of matching conflict status to when the happiness score was measured. Neither choice is simply "wrong"; they answer different questions, which is why both are reported above rather than picking one.

## Contemporaneous specification: ideology and happiness measured in the same period

All results above compare `govlr` (measured in `govlr_year`, mostly 2015-2019) against WHR's 2023-2025 happiness average -- a 4+ year gap. This section instead matches each country's happiness value to the WHR row for its own `govlr_year`, so ideology and happiness are measured in the same period. WHR's published happiness figure is itself a 3-year trailing average (e.g. the `govlr_year = 2019` row is WHR's average over 2017-2019), so this match is **approximate by construction**, not an exact same-year comparison.

### Coverage cost

- Contemporaneous n = 124, vs. n = 140 in the main (2023-2025) specification above (16 countries dropped).
- WHR's panel starts at 2011, so countries with `govlr_year` before 2011 cannot be matched at all; a few countries with `govlr_year` >= 2011 are also dropped because WHR did not report that specific country in that specific year (e.g. no WHR report was published at all in 2013).

Dropped countries (n = 16), by `govlr_year`:

| ISO3 | Country | govlr_year |
|---|---|---|
| SOM | Somalia | 1984 |
| LBR | Liberia | 1997 |
| YEM | Yemen | 2003 |
| PSE | State of Palestine | 2006 |
| MDG | Madagascar | 2007 |
| LUX | Luxembourg | 2013 |
| MLT | Malta | 2013 |
| KWT | Kuwait | 2013 |
| MRT | Mauritania | 2013 |
| GIN | Guinea | 2013 |
| CMR | Cameroon | 2013 |
| CHN | China | 2013 |
| MLI | Mali | 2013 |
| JOR | Jordan | 2013 |
| LAO | Lao PDR | 2016 |
| GMB | Gambia | 2017 |

### Raw bivariate correlation (uncontrolled, contemporaneous)

- Pearson r = 0.025, 95% CI [-0.152, 0.200], p = 0.7854, n = 124
- Spearman rho = 0.020, 95% bootstrap CI [-0.163, 0.202], p = 0.8271, n = 124
- See `scatter_raw_contemporaneous.html` / `.png`.

### Controlled for log GDP per capita + social support (contemporaneous)

**Additional coverage cost specific to this covariate-controlled contemporaneous result:** WHR's panel only includes the six-factor "Explained by:" decomposition (GDP per capita, social support, etc.) from **2019 onward**; earlier years carry only the life-evaluation score itself. Since most `govlr_year` values are pre-2019, the GDP/social-support-controlled results below use only n = 33 countries (those with `govlr_year` = 2019), not the full contemporaneous n = 124 used for the raw correlation above.
- **Flag: this covariate-controlled contemporaneous sample (n = 33) is well below 100 countries.** Treat these controlled contemporaneous estimates as considerably less stable than either the raw contemporaneous correlation or the main specification's controlled estimate.

- OLS coefficient on govlr = 0.1076, 95% CI [-1.8840, 2.0993], p = 0.9127, n = 33
- Partial correlation (residualized) r = 0.021, 95% CI [-0.336, 0.372], p = 0.9127, n = 33
- This does not clear the conventional p < 0.05 threshold (p = 0.9127). It should not be interpreted as evidence of a relationship between government ideology and happiness once GDP and social support are controlled for. The point estimate and confidence interval are reported above as given, without further characterization.
- Full OLS R-squared = 0.585

### Sensitivity checks (contemporaneous)

Leave-one-region-out, a Nordic-specific exclusion, and the World Bank FY19 FCS exclusion (period-appropriate for this specification, since `govlr_year` is the matched period). **Two sample sizes are reported per row and they are not interchangeable:** `n` is the raw-correlation sample, while `n (partial)` is the covariate-complete subset the partial correlation actually uses. The latter falls as low as 22 here, because only `govlr_year = 2019` rows carry WHR's GDP/social-support decomposition:

| Exclusion | n | raw Pearson r | raw 95% CI | raw Spearman rho | n (partial) | partial r (GDP+social support) |
|---|---|---|---|---|---|---|
| None (full sample) | 124 | 0.025 | [-0.15, 0.20] | 0.020 | 33 | 0.021 |
| Excl. Eastern Europe & Central Asia | 97 | 0.057 | [-0.14, 0.25] | 0.059 | 27 | 0.107 |
| Excl. Latin America & Caribbean | 104 | 0.041 | [-0.15, 0.23] | 0.023 | 29 | -0.081 |
| Excl. Middle East & North Africa | 113 | 0.032 | [-0.15, 0.22] | 0.027 | 33 | 0.021 |
| Excl. Sub-Saharan Africa | 97 | -0.083 | [-0.28, 0.12] | -0.070 | 25 | 0.009 |
| Excl. Western Europe & North America | 102 | 0.024 | [-0.17, 0.22] | 0.014 | 22 | 0.117 |
| Excl. Asia & Pacific | 107 | 0.027 | [-0.16, 0.22] | 0.017 | 29 | 0.058 |
| Excl. Nordics (FIN/ISL/DNK/SWE/NOR) | 119 | 0.053 | [-0.13, 0.23] | 0.040 | 31 | 0.123 |
| Excl. FCS (FY19, ideology-period, contemporaneous w/ govlr) | 111 | 0.011 | [-0.18, 0.20] | 0.010 | 31 | 0.065 |

**The Nordic exclusion row is weaker than its label implies in this specification.** Only 2 of the 5 Nordic countries (DNK, FIN) have `govlr_year = 2019`, so they are the only Nordics present in the covariate-complete subset at all. ISL, NOR, SWE were already absent from it (`govlr_year` 2017/2017/2018), so the `partial r` on that row reflects dropping 2 countries, not 5. The raw columns on the same row do exclude all 5. The label states the intended exclusion; this note states what the covariate-controlled statistic can actually see.

### Side-by-side comparison: contemporaneous vs. 2023-2025 (main) specification

| Metric | 2023-2025 (main) | Contemporaneous |
|---|---|---|
| n (raw correlation) | 140 | 124 |
| n (covariate-controlled) | 140 | 33 |
| Raw Pearson r [95% CI] | -0.012 [-0.178, 0.154] | 0.025 [-0.152, 0.200] |
| Raw Pearson p | 0.8848 | 0.7854 |
| Raw Spearman rho | -0.039 | 0.020 |
| Partial r (GDP+social support) [95% CI] | -0.150 [-0.309, 0.018] | 0.021 [-0.336, 0.372] |
| Partial r p | 0.0798 | 0.9127 |
| OLS coefficient on govlr | -0.6093 | 0.1076 |

**Does the conclusion change under contemporaneous matching?** No. In both the main (2023-2025) and contemporaneous specifications, the raw and GDP/social-support-controlled correlations between government ideology and happiness are small in magnitude and not statistically significant at conventional thresholds. Fixing the multi-year gap between ideology and happiness measurement does not surface a relationship that the staleness was hypothetically masking.
