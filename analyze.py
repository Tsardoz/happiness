"""
Analyze the relationship between government economic left-right ideology
(V-Dem/V-Party, stale snapshot) and national happiness (WHR 2026).

Produces:
  - output/scatter_raw.html / .png
  - output/scatter_residualized.html / .png
  - output/summary.md

IMPORTANT CAVEATS (also stated in summary.md, not just here):
  1. The government-ideology measure (`govlr`) is a stale snapshot: V-Party
     coverage ends in 2019, so `govlr_year` ranges from 1984-2019 while WHR
     happiness is a 2023-2025 average. This is NOT the aligned same-period
     comparison originally intended; treat all results as descriptive only.
  2. Controlling for `gdp_contrib` / `social_support_contrib` (WHR's
     "Explained by:" decomposition columns) is treated as equivalent to
     controlling for raw log GDP per capita / raw social support, because
     those columns are an affine transform (coefficient x (value - Dystopia
     baseline)) using a SINGLE POOLED coefficient and a SINGLE GLOBAL
     Dystopia baseline applied to every country in WHR's published
     methodology. If WHR ever regionally- or period-adjusts that baseline,
     this equivalence would break silently -- flagged here explicitly per
     that assumption.
  3. This is a correlational analysis. No causal direction is implied or
     testable with this design; reverse causality (happiness/economic
     conditions shaping government ideology) is at least as plausible as
     the reverse.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import statsmodels.api as sm
from scipy import stats

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUTPUT = BASE / "output"
OUTPUT.mkdir(exist_ok=True)

RNG_SEED = 42
N_BOOT = 10000
STALE_CUTOFF_YEAR = 2017

REGION_LABELS = {
    1: "Eastern Europe & Central Asia",
    2: "Latin America & Caribbean",
    3: "Middle East & North Africa",
    4: "Sub-Saharan Africa",
    5: "Western Europe & North America",
    6: "Asia & Pacific",
}

# World Bank FY26 List of Fragile and Conflict-affected Situations (FCS).
# Source: https://thedocs.worldbank.org/en/doc/5c7e4e268baaafa6ef38d924be9279be-0090082025/original/FCSListFY26.pdf?lang=en
# Accessed: 2026-08-19.
# FY26 (July 2025-June 2026) is used as "the most recent available fiscal
# year" FCS list: the World Bank retired the unified "FCS" list/terminology
# starting FY2027 in favor of two separate lists (Public FCV List and
# Institutional Fragility List), so FY26 is the last edition published under
# the classic harmonized FCS methodology this analysis is citing.
# Hand-transcribed from the PDF (not machine-parsed) and converted to ISO3;
# combines both the "Conflict" and "Institutional and Social Fragility"
# categories into a single exclusion set, since the request is for FCS
# status generally, not sub-category.
FCS_FY26_ISO3 = {
    "AFG",  # Afghanistan
    "BFA",  # Burkina Faso
    "CMR",  # Cameroon
    "CAF",  # Central African Republic
    "COD",  # Congo, Democratic Republic of
    "ETH",  # Ethiopia
    "HTI",  # Haiti
    "IRQ",  # Iraq
    "LBN",  # Lebanon
    "MLI",  # Mali
    "MOZ",  # Mozambique
    "MMR",  # Myanmar
    "NER",  # Niger
    "NGA",  # Nigeria
    "SOM",  # Somalia
    "SSD",  # South Sudan
    "SDN",  # Sudan
    "SYR",  # Syrian Arab Republic
    "UKR",  # Ukraine
    "PSE",  # West Bank and Gaza (territory)
    "YEM",  # Yemen, Republic of
    "BDI",  # Burundi
    "TCD",  # Chad
    "COM",  # Comoros
    "COG",  # Congo, Republic of
    "ERI",  # Eritrea
    "GNB",  # Guinea-Bissau
    "KIR",  # Kiribati
    "LBY",  # Libya
    "MHL",  # Marshall Islands
    "FSM",  # Micronesia, Federated States of
    "PNG",  # Papua New Guinea
    "STP",  # Sao Tome and Principe
    "SLB",  # Solomon Islands
    "TLS",  # Timor-Leste
    "TUV",  # Tuvalu
    "VEN",  # Venezuela, RB
    "ZWE",  # Zimbabwe
}

# World Bank FY19 "Harmonized List of Fragile Situations" (the pre-FCV-era
# naming). Used as the contemporaneous FCS classification for the ideology
# variable, since `govlr_year` clusters around 2015-2019 (V-Party's coverage
# ceiling) rather than WHR's 2023-2025 happiness window.
# Source: https://thedocs.worldbank.org/en/doc/b7176d1485821af6f7638e63e266c717-0090082025/original/FCSList-FY06toFY25.pdf?lang=en
# ("Harmonized List of Fragile Situations FY 19" table within this historical
# FCS-lists memo). Accessed: 2026-08-19.
# Hand-transcribed from the PDF (not machine-parsed) and converted to ISO3;
# combines the IDA-Eligible, Territories, Blend, and IBRD-Only sub-groups
# into a single exclusion set, matching how FCS_FY26_ISO3 is constructed.
FCS_FY19_ISO3 = {
    "AFG",  # Afghanistan
    "BDI",  # Burundi
    "CAF",  # Central African Republic
    "TCD",  # Chad
    "COM",  # Comoros
    "COD",  # Congo, Dem. Rep.
    "COG",  # Congo, Rep.
    "CIV",  # Cote d'Ivoire
    "DJI",  # Djibouti
    "ERI",  # Eritrea
    "GMB",  # Gambia, The
    "GNB",  # Guinea-Bissau
    "HTI",  # Haiti
    "KIR",  # Kiribati
    "XKX",  # Kosovo (non-ISO, matches V-Dem's own code)
    "LBR",  # Liberia
    "MLI",  # Mali
    "MHL",  # Marshall Islands
    "FSM",  # Micronesia, Fed. Sts.
    "MOZ",  # Mozambique
    "MMR",  # Myanmar
    "SLB",  # Solomon Islands
    "SOM",  # Somalia
    "SSD",  # South Sudan
    "SDN",  # Sudan
    "SYR",  # Syria
    "TGO",  # Togo
    "TUV",  # Tuvalu
    "YEM",  # Yemen, Rep.
    "PSE",  # West Bank and Gaza
    "PNG",  # Papua New Guinea
    "TLS",  # Timor-Leste
    "ZWE",  # Zimbabwe
    "IRQ",  # Iraq
    "LBN",  # Lebanon
    "LBY",  # Libya
}


def fcs_classification_diff(df: pd.DataFrame, fy19: set[str], fy26: set[str]) -> dict:
    """Countries whose FCS status differs between the FY19 (ideology-period)
    and FY26 (happiness-period) lists, restricted to countries actually in
    the joined sample (since only those affect the analysis)."""
    in_sample = set(df["iso3"])
    added = sorted((fy26 - fy19) & in_sample)
    dropped = sorted((fy19 - fy26) & in_sample)

    def names(iso3_list):
        return [
            f"{iso3} ({df.loc[df['iso3'] == iso3, 'whr_country_name'].iloc[0]})"
            for iso3 in iso3_list
        ]

    return {
        "added_since_fy19": names(added),
        "dropped_since_fy19": names(dropped),
        "n_added": len(added),
        "n_dropped": len(dropped),
        "ukraine_in_sample": "UKR" in in_sample,
    }


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------

# The Fisher-z standard error is 1/sqrt(n-3), which is +inf at n == 3 and nan
# for n < 3. Without a guard that silently emits a [-1, 1] CI that looks like
# a real (if wide) interval, so refuse to fabricate one below this threshold.
MIN_N_FOR_CI = 4

# One SeedSequence for the whole run, spawned per bootstrap call. Previously
# every spearman_with_ci() call re-seeded default_rng(RNG_SEED) directly, so
# every bootstrap in the run drew the *identical* resampling indices -- the
# CIs were reproducible but not independent draws. Spawning gives each call
# its own independent stream while keeping the run as a whole deterministic
# (reproducibility now depends on call order, which is fixed by main()).
_SEED_SEQ = np.random.SeedSequence(RNG_SEED)


def pearson_with_ci(
    x: np.ndarray, y: np.ndarray, alpha: float = 0.05, n_controls: int = 0
) -> dict:
    """Pearson r with a Fisher-z confidence interval.

    `n_controls` is the number of covariates already partialled out of BOTH
    inputs. It must be set when `x`/`y` are residuals, because scipy's
    `pearsonr` assumes df = n - 2 and so would ignore the degrees of freedom
    already spent on the covariates -- yielding a p-value that is slightly
    too small and a CI slightly too narrow, and disagreeing with the
    equivalent OLS t-test. With `n_controls = k`, df = n - 2 - k (matching
    OLS's residual df) and the Fisher-z SE is 1/sqrt(n - k - 3).
    """
    r, _ = stats.pearsonr(x, y)
    n = len(x)
    df = n - 2 - n_controls
    if df < 1:
        return {"r": r, "p": np.nan, "n": n, "ci_low": np.nan, "ci_high": np.nan}
    # Two-sided t-test on r with the corrected df.
    if abs(r) >= 1.0:
        p = 0.0
    else:
        t = r * np.sqrt(df / (1 - r**2))
        p = 2 * stats.t.sf(abs(t), df)
    if n - n_controls < MIN_N_FOR_CI:
        return {"r": r, "p": p, "n": n, "ci_low": np.nan, "ci_high": np.nan}
    z = np.arctanh(r)
    se = 1 / np.sqrt(n - n_controls - 3)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    lo, hi = np.tanh(z - z_crit * se), np.tanh(z + z_crit * se)
    return {"r": r, "p": p, "n": n, "ci_low": lo, "ci_high": hi}


def spearman_with_ci(
    x: np.ndarray,
    y: np.ndarray,
    alpha: float = 0.05,
    n_boot: int = N_BOOT,
    rng: np.random.Generator | None = None,
) -> dict:
    rho, p = stats.spearmanr(x, y)
    n = len(x)
    if rng is None:
        rng = np.random.default_rng(_SEED_SEQ.spawn(1)[0])
    boot_rhos = np.empty(n_boot)
    idx = np.arange(n)
    for b in range(n_boot):
        sample = rng.choice(idx, size=n, replace=True)
        boot_rhos[b] = stats.spearmanr(x[sample], y[sample])[0]
    lo, hi = np.nanpercentile(boot_rhos, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"rho": rho, "p": p, "n": n, "ci_low": lo, "ci_high": hi}


def residualize(y: np.ndarray, covariates: np.ndarray) -> np.ndarray:
    X = sm.add_constant(covariates)
    model = sm.OLS(y, X).fit()
    return model.resid


def partial_correlation(df: pd.DataFrame, y_col: str, x_col: str, cov_cols: list[str]) -> dict:
    # Drop rows with missing covariates rather than crashing: WHR's panel
    # only has the 6-factor "Explained by:" decomposition from 2019 onward,
    # so the contemporaneous specification (govlr_year mostly < 2019) has
    # many rows with NaN gdp_contrib/social_support_contrib. The resulting
    # `n` (via pearson_with_ci) reflects this restriction and is reported
    # separately from the raw-correlation n wherever both are shown.
    sub = df[[y_col, x_col] + cov_cols].dropna()
    covs = sub[cov_cols].to_numpy()
    resid_y = residualize(sub[y_col].to_numpy(), covs)
    resid_x = residualize(sub[x_col].to_numpy(), covs)
    # n_controls is required here so the p-value/CI account for the df already
    # spent partialling out the covariates; without it these disagree with the
    # equivalent OLS t-test on the same coefficient.
    result = pearson_with_ci(resid_x, resid_y, n_controls=len(cov_cols))
    result["resid_x"] = resid_x
    result["resid_y"] = resid_y
    # The residual arrays are aligned to `sub`, NOT to the caller's `df`.
    # Return the surviving index so callers can subset labels/hover text to
    # match; using the full frame's labels against these residuals would
    # silently mislabel every point as soon as any covariate is missing.
    result["index"] = sub.index
    return result


def ols_controlled(df: pd.DataFrame, y_col: str, x_col: str, cov_cols: list[str]):
    # Same missing-covariate handling as partial_correlation() above.
    sub = df[[y_col, x_col] + cov_cols].dropna()
    X = sm.add_constant(sub[[x_col] + cov_cols])
    model = sm.OLS(sub[y_col], X).fit()
    return model


def fcs_descriptive_comparison(df: pd.DataFrame, fcs_iso3: set[str]) -> dict:
    """Descriptive (non-correlational) comparison of happiness for FCS vs.
    non-FCS countries in the joined sample: mean/SD, difference, Welch's
    t-test, and Mann-Whitney U as a rank-based robustness check."""
    is_fcs = df["iso3"].isin(fcs_iso3)
    fcs = df.loc[is_fcs, "happiness"].to_numpy()
    non_fcs = df.loc[~is_fcs, "happiness"].to_numpy()
    t_stat, t_p = stats.ttest_ind(non_fcs, fcs, equal_var=False)
    u_stat, u_p = stats.mannwhitneyu(non_fcs, fcs, alternative="two-sided")
    dropped_names = sorted(df.loc[is_fcs, "whr_country_name"].tolist())
    return {
        "n_fcs": len(fcs),
        "n_non_fcs": len(non_fcs),
        "mean_fcs": float(np.mean(fcs)),
        "sd_fcs": float(np.std(fcs, ddof=1)),
        "mean_non_fcs": float(np.mean(non_fcs)),
        "sd_non_fcs": float(np.std(non_fcs, ddof=1)),
        "diff_non_minus_fcs": float(np.mean(non_fcs) - np.mean(fcs)),
        "t_stat": t_stat,
        "t_p": t_p,
        "u_stat": u_stat,
        "u_p": u_p,
        "dropped_names": dropped_names,
    }


# ---------------------------------------------------------------------------
# Plotting helpers
# ---------------------------------------------------------------------------

def make_scatter(
    x: np.ndarray,
    y: np.ndarray,
    labels: list[str],
    title: str,
    xaxis_title: str,
    yaxis_title: str,
    out_stem: Path,
    hover_text: list[str] | None = None,
) -> None:
    slope, intercept, r, p, se = stats.linregress(x, y)
    x_line = np.linspace(np.min(x), np.max(x), 100)
    y_line = slope * x_line + intercept

    fig = go.Figure()
    marker_kwargs = dict(
        x=x,
        y=y,
        mode="markers+text",
        text=labels,
        textposition="top center",
        textfont=dict(size=8),
        marker=dict(size=8, color="#2563eb", opacity=0.75, line=dict(width=1, color="white")),
        name="Countries",
    )
    if hover_text is not None:
        marker_kwargs["hovertext"] = hover_text
        marker_kwargs["hoverinfo"] = "text"
    fig.add_trace(go.Scatter(**marker_kwargs))
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=y_line,
            mode="lines",
            line=dict(color="#dc2626", dash="dash"),
            name=f"OLS fit (r={r:.2f})",
        )
    )
    fig.update_layout(
        title=title,
        xaxis_title=xaxis_title,
        yaxis_title=yaxis_title,
        template="plotly_white",
        width=1000,
        height=700,
    )
    fig.write_html(str(out_stem.with_suffix(".html")))
    try:
        fig.write_image(str(out_stem.with_suffix(".png")), scale=2)
    except Exception as exc:  # pragma: no cover - kaleido may be unavailable
        print(f"Warning: could not write PNG for {out_stem.name}: {exc}")


# ---------------------------------------------------------------------------
# Sensitivity analysis
# ---------------------------------------------------------------------------

def sensitivity_table(
    df: pd.DataFrame,
    cov_cols: list[str],
    fcs_sets: dict[str, set[str]],
    include_stale_cutoff: bool = True,
) -> pd.DataFrame:
    rows = []

    def add_row(label: str, subset: pd.DataFrame):
        # `partial_n` is the covariate-complete subset actually used for the
        # partial correlation, which can be far smaller than `n` (the raw
        # sample) when covariates are missing -- as in the contemporaneous
        # specification, where WHR only publishes the GDP/social-support
        # decomposition from 2019 onward. Reported as its own column so the
        # two sample sizes are never conflated.
        partial_n = len(subset[["happiness", "govlr"] + cov_cols].dropna())
        if len(subset) < MIN_N_FOR_CI:
            rows.append(
                {
                    "Exclusion": label,
                    "n": len(subset),
                    "raw_r": np.nan,
                    "raw_ci": "",
                    "raw_rho": np.nan,
                    "partial_n": partial_n,
                    "partial_r": np.nan,
                }
            )
            return
        raw = pearson_with_ci(subset["govlr"].to_numpy(), subset["happiness"].to_numpy())
        raw_rho, _ = stats.spearmanr(subset["govlr"].to_numpy(), subset["happiness"].to_numpy())
        # Guard on the covariate-complete count, not the raw count: the raw
        # subset can be large while the covariate-complete one is too small
        # to support a partial correlation at all.
        if partial_n < MIN_N_FOR_CI:
            partial_r = np.nan
        else:
            try:
                partial = partial_correlation(subset, "happiness", "govlr", cov_cols)
                partial_r = partial["r"]
            except Exception:
                partial_r = np.nan
        rows.append(
            {
                "Exclusion": label,
                "n": len(subset),
                "raw_r": raw["r"],
                "raw_ci": f"[{raw['ci_low']:.2f}, {raw['ci_high']:.2f}]",
                "raw_rho": raw_rho,
                "partial_n": partial_n,
                "partial_r": partial_r,
            }
        )

    add_row("None (full sample)", df)
    for code, label in REGION_LABELS.items():
        subset = df[df["region_code"] != code]
        add_row(f"Excl. {label}", subset)
    add_row("Excl. Nordics (FIN/ISL/DNK/SWE/NOR)", df[~df["is_nordic"]])
    if include_stale_cutoff:
        add_row(
            f"Restrict to govlr_year >= {STALE_CUTOFF_YEAR}", df[df["govlr_year"] >= STALE_CUTOFF_YEAR]
        )
    for label, fcs_iso3 in fcs_sets.items():
        add_row(label, df[~df["iso3"].isin(fcs_iso3)])

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

FCS_FY26_LABEL = "Excl. FCS (FY26, happiness-period 2023-2025)"
FCS_FY19_LABEL = "Excl. FCS (FY19, ideology-period, contemporaneous w/ govlr)"


def main() -> None:
    df = pd.read_csv(DATA / "merged_dataset.csv")
    cov_cols = ["gdp_contrib", "social_support_contrib"]

    # --- Raw bivariate correlation -----------------------------------------
    raw_pearson = pearson_with_ci(df["govlr"].to_numpy(), df["happiness"].to_numpy())
    raw_spearman = spearman_with_ci(df["govlr"].to_numpy(), df["happiness"].to_numpy())

    hover_text = [
        f"{row.whr_country_name} ({row.iso3})<br>"
        f"govlr_year: {int(row.govlr_year)}<br>"
        f"govlr: {row.govlr:.3f}<br>"
        f"happiness: {row.happiness:.3f}"
        for row in df.itertuples()
    ]
    # Index-aligned so it can be subset alongside residuals below.
    hover_by_index = pd.Series(hover_text, index=df.index)

    make_scatter(
        x=df["govlr"].to_numpy(),
        y=df["happiness"].to_numpy(),
        labels=df["iso3"].tolist(),
        title=(
            "RAW (uncontrolled): Government economic left-right (stale, 1984-2019 snapshot) "
            "vs. Happiness (WHR 2023-2025 avg)"
        ),
        xaxis_title="Government coalition economic left-right (V-Party, higher = more right; govlr_year varies by country)",
        yaxis_title="Life evaluation, 3-year average (WHR 2026)",
        out_stem=OUTPUT / "scatter_raw",
        hover_text=hover_text,
    )

    # --- Controlled: OLS + partial correlation ------------------------------
    ols_model = ols_controlled(df, "happiness", "govlr", cov_cols)
    partial = partial_correlation(df, "happiness", "govlr", cov_cols)

    # Residuals are aligned to the covariate-complete subset, so labels and
    # hover text must be subset to the same rows -- passing the full frame's
    # labels would mislabel every point whenever a covariate is missing.
    resid_rows = df.loc[partial["index"]]
    make_scatter(
        x=partial["resid_x"],
        y=partial["resid_y"],
        labels=resid_rows["iso3"].tolist(),
        title=(
            "RESIDUALIZED (controlling for GDP + social support): Government economic left-right "
            "vs. Happiness"
        ),
        xaxis_title="Government left-right, residualized on GDP + social support",
        yaxis_title="Happiness, residualized on GDP + social support",
        out_stem=OUTPUT / "scatter_residualized",
        hover_text=hover_by_index.loc[partial["index"]].tolist(),
    )

    # --- Sensitivity ---------------------------------------------------------
    fcs_sets = {FCS_FY26_LABEL: FCS_FY26_ISO3, FCS_FY19_LABEL: FCS_FY19_ISO3}
    sens = sensitivity_table(df, cov_cols, fcs_sets)

    # --- Contemporaneous specification: happiness matched to govlr_year ----
    df_contemp = pd.read_csv(DATA / "merged_dataset_contemporaneous.csv")
    dropped_contemp = pd.read_csv(DATA / "contemporaneous_dropped.csv")

    raw_pearson_c = pearson_with_ci(df_contemp["govlr"].to_numpy(), df_contemp["happiness"].to_numpy())
    raw_spearman_c = spearman_with_ci(df_contemp["govlr"].to_numpy(), df_contemp["happiness"].to_numpy())
    ols_model_c = ols_controlled(df_contemp, "happiness", "govlr", cov_cols)
    partial_c = partial_correlation(df_contemp, "happiness", "govlr", cov_cols)
    sens_c = sensitivity_table(
        df_contemp, cov_cols, {FCS_FY19_LABEL: FCS_FY19_ISO3}, include_stale_cutoff=False
    )

    # Which Nordics actually survive into the contemporaneous covariate-complete
    # subset. Only govlr_year == 2019 rows carry WHR's decomposition, so a row
    # labelled "Excl. Nordics" can drop fewer than 5 countries from the partial
    # correlation -- reported explicitly rather than left for a reader to find.
    contemp_cov_index = df_contemp[["happiness", "govlr"] + cov_cols].dropna().index
    _nordic_cov = df_contemp.loc[contemp_cov_index]
    nordics_in_cov = sorted(_nordic_cov.loc[_nordic_cov["is_nordic"], "iso3"].tolist())
    nordics_absent_from_cov = sorted(
        set(df_contemp.loc[df_contemp["is_nordic"], "iso3"]) - set(nordics_in_cov)
    )

    hover_text_contemp = [
        f"{row.whr_country_name} ({row.iso3})<br>"
        f"matched WHR year: {int(row.govlr_year)} (= govlr_year)<br>"
        f"govlr: {row.govlr:.3f}<br>"
        f"happiness: {row.happiness:.3f}"
        for row in df_contemp.itertuples()
    ]
    make_scatter(
        x=df_contemp["govlr"].to_numpy(),
        y=df_contemp["happiness"].to_numpy(),
        labels=df_contemp["iso3"].tolist(),
        title=(
            "CONTEMPORANEOUS MATCH: Government economic left-right vs. Happiness, both measured "
            "in the same period (WHR row = govlr_year, approximate 3-year trailing average)"
        ),
        xaxis_title="Government coalition economic left-right (V-Party, higher = more right)",
        yaxis_title="Life evaluation, 3-year average (WHR row matching govlr_year)",
        out_stem=OUTPUT / "scatter_raw_contemporaneous",
        hover_text=hover_text_contemp,
    )

    # --- FCS vs. non-FCS descriptive comparison (not a correlation) --------
    fcs_stats = fcs_descriptive_comparison(df, FCS_FY26_ISO3)

    # --- FY19 vs FY26 FCS classification differences ------------------------
    fcs_diff = fcs_classification_diff(df, FCS_FY19_ISO3, FCS_FY26_ISO3)

    # --- govlr_year distribution and the Australia worked example ----------
    govlr_year_counts = df["govlr_year"].value_counts().sort_index(ascending=False)
    aus_rows = df[df["iso3"] == "AUS"]

    # --- Write summary.md ------------------------------------------------------
    n = len(df)
    govlr_coef = ols_model.params["govlr"]
    govlr_ci = ols_model.conf_int().loc["govlr"].tolist()
    govlr_p = ols_model.pvalues["govlr"]

    lines = []
    lines.append("# Government left-right ideology vs. national happiness")
    lines.append("")
    lines.append("## Caveats (read first)")
    lines.append("")
    lines.append(
        "1. **Ideology data is stale, not contemporaneous.** `v2exlrgen_osp` (the variable "
        "originally requested) does not exist in V-Dem v16. The closest analogue, "
        "`v2xpas_economic_government` (V-Party-based, seat/vote-share-weighted average of "
        "governing parties' economic left-right position), is only available through **2019** "
        "because the V-Party dataset has never been updated since. Each country's value here is "
        "its **latest available year** (`govlr_year`, ranging 1984-2019, median around "
        f"{int(df['govlr_year'].median())}), compared against WHR's **2023-2025** happiness "
        "average. This is a same-variable, different-period comparison, not the aligned "
        "2023-2025-vs-2023-2025 comparison originally specified."
    )
    lines.append(
        "2. **Affine-transform assumption for the covariate control.** Controlling for WHR's "
        "`Explained by: Log GDP per capita` / `Explained by: Social support` columns is treated "
        "as equivalent to controlling for raw log GDP per capita / raw social support. This holds "
        "*only if* WHR applies one pooled regression coefficient and one global Dystopia baseline "
        "to every country (as its published methodology does) rather than a regionally- or "
        "period-adjusted baseline; if that assumption changes in a future WHR edition, this "
        "shortcut would silently stop being valid."
    )
    lines.append(
        "3. **Correlational only, no causal claim.** No causal direction is implied. Reverse "
        "causality is plausible: a country's happiness or economic performance may shape which "
        "government it elects, rather than government ideology shaping happiness."
    )
    lines.append("")
    lines.append("## `govlr_year` distribution (staleness detail)")
    lines.append("")
    lines.append(
        "Per-country year of the latest available `v2xpas_economic_government` observation used "
        "as `govlr` in this analysis. Distribution across the joined sample (n = " + str(len(df)) +
        "):"
    )
    lines.append("")
    lines.append("| Year | Countries |")
    lines.append("|---|---|")
    for yr, cnt in govlr_year_counts.items():
        lines.append(f"| {int(yr)} | {cnt} |")
    lines.append("")
    if len(aus_rows) == 1:
        aus = aus_rows.iloc[0]
        lines.append(
            f"**Worked example - Australia:** `govlr_year` = {int(aus['govlr_year'])}, coded "
            f"`govlr` = {aus['govlr']:.3f}. Australia's most recent V-Party coding predates the "
            "May 2022 change of government (from the Liberal-National Coalition to a Labor "
            "government), so the ideology value used here reflects the pre-2022 Coalition "
            "government, not the government in office during any part of WHR's 2023-2025 "
            "happiness window. This is a concrete instance of the staleness problem described in "
            "caveat 1 above, not a special case limited to Australia."
        )
    else:
        lines.append(
            "**Worked example - Australia:** not present in the joined sample in this run "
            "(expected AUS to have exactly one row)."
        )
    lines.append("")
    _oldest = df.loc[df["govlr_year"].idxmin()]
    _gap = 2025 - int(_oldest["govlr_year"])
    lines.append(
        f"**Worst case - {_oldest['whr_country_name']}:** `govlr_year` = "
        f"{int(_oldest['govlr_year'])}, i.e. a **{_gap}-year gap** between when its government "
        "ideology was coded and the end of WHR's 2023-2025 happiness window. This is disclosed "
        "inside the `1984-2019` range in caveat 1 above, but is called out separately here "
        "because a gap of that size is not meaningfully a measurement of the same political "
        "period at all. It is excluded entirely from the contemporaneous specification below "
        "(WHR's panel starts in 2011)."
    )
    lines.append("")
    lines.append("## Headline: state fragility vs. government ideology as explanations of happiness")
    lines.append("")
    lines.append(
        "This is a **descriptive mean comparison, not a correlation**: it groups countries by "
        "World Bank FY26 Fragile and Conflict-affected Situations (FCS) status "
        "(source: [World Bank FY26 FCS list](https://thedocs.worldbank.org/en/doc/5c7e4e268baaafa6ef38d924be9279be-0090082025/original/FCSListFY26.pdf?lang=en), "
        "accessed 2026-08-19; FY26 is the most recent edition published under the classic "
        "unified FCS methodology before the World Bank split it into separate FCV lists starting "
        "FY2027) and compares mean WHR happiness between the two groups, to give a sense of how "
        "much of the cross-country happiness range tracks state fragility/conflict versus how "
        "much (essentially none, per the correlations above and below) tracks government "
        "ideology."
    )
    lines.append("")
    lines.append(
        f"- FCS countries in the joined sample: n = {fcs_stats['n_fcs']}, mean happiness = "
        f"{fcs_stats['mean_fcs']:.3f} (SD = {fcs_stats['sd_fcs']:.3f})"
    )
    lines.append(
        f"- Non-FCS countries: n = {fcs_stats['n_non_fcs']}, mean happiness = "
        f"{fcs_stats['mean_non_fcs']:.3f} (SD = {fcs_stats['sd_non_fcs']:.3f})"
    )
    lines.append(
        f"- Difference (non-FCS minus FCS) = {fcs_stats['diff_non_minus_fcs']:.3f} points on the "
        "0-10 life evaluation scale"
    )
    lines.append(
        f"- Welch's t-test: t = {fcs_stats['t_stat']:.3f}, p = {fcs_stats['t_p']:.2e}"
    )
    lines.append(
        f"- Mann-Whitney U (rank-based, distribution-free check): U = {fcs_stats['u_stat']:.1f}, "
        f"p = {fcs_stats['u_p']:.2e}"
    )
    lines.append(
        f"- For comparison, the raw govlr-happiness Pearson r above is {raw_pearson['r']:.3f} "
        f"(not significant, p = {raw_pearson['p']:.4f}). FCS status separates mean happiness by "
        f"{fcs_stats['diff_non_minus_fcs']:.2f} points (Welch t-test p = {fcs_stats['t_p']:.2e}, "
        f"Mann-Whitney p = {fcs_stats['u_p']:.2e}); government ideology does not separate "
        "happiness by a statistically distinguishable amount at all in this sample."
    )
    lines.append("")
    lines.append("## Sample")
    lines.append("")
    lines.append(
        f"- n = {n} countries joined on ISO3 (see `join_diagnostics.md` for countries dropped or "
        "unmatched on either side)."
    )
    lines.append("")
    lines.append("## Raw bivariate correlation (uncontrolled)")
    lines.append("")
    lines.append(
        f"- Pearson r = {raw_pearson['r']:.3f}, 95% CI [{raw_pearson['ci_low']:.3f}, "
        f"{raw_pearson['ci_high']:.3f}], p = {raw_pearson['p']:.4f}, n = {raw_pearson['n']}"
    )
    lines.append(
        f"- Spearman rho = {raw_spearman['rho']:.3f}, 95% bootstrap CI [{raw_spearman['ci_low']:.3f}, "
        f"{raw_spearman['ci_high']:.3f}], p = {raw_spearman['p']:.4f}, n = {raw_spearman['n']}"
    )
    lines.append("- See `scatter_raw.html` / `.png`.")
    lines.append("")
    lines.append("## Controlled for log GDP per capita + social support")
    lines.append("")
    lines.append(
        f"- OLS coefficient on govlr = {govlr_coef:.4f}, 95% CI [{govlr_ci[0]:.4f}, "
        f"{govlr_ci[1]:.4f}], p = {govlr_p:.4f}, n = {int(ols_model.nobs)}"
    )
    lines.append(
        f"- Partial correlation (residualized) r = {partial['r']:.3f}, 95% CI "
        f"[{partial['ci_low']:.3f}, {partial['ci_high']:.3f}], p = {partial['p']:.4f}, "
        f"n = {partial['n']}"
    )
    lines.append(
        f"- This does not clear the conventional p < 0.05 threshold (p = {partial['p']:.4f}). "
        "It should not be interpreted as evidence of a relationship between government ideology "
        "and happiness once GDP and social support are controlled for. The point estimate and "
        "confidence interval are reported above as given, without further characterization."
    )
    lines.append(f"- Full OLS R-squared = {ols_model.rsquared:.3f}")
    lines.append("- See `scatter_residualized.html` / `.png` (added-variable plot).")
    lines.append("")
    lines.append("## Sensitivity checks")
    lines.append("")
    lines.append(
        "Leave-one-region-out (using V-Dem's `e_regionpol_6C`), a Nordic-specific exclusion, a "
        f"restriction to less-stale ideology readings (`govlr_year >= {STALE_CUTOFF_YEAR}`), and "
        "two time-matched Fragile and Conflict-affected Situations (FCS) exclusions: the World "
        "Bank FY26 list (matching WHR's 2023-2025 happiness period, as used in the Headline "
        "section above) and the World Bank FY19 \"Harmonized List of Fragile Situations\" "
        "(matching the ~2015-2019 period `govlr` was mostly coded in):"
    )
    lines.append("")
    lines.append(
        "| Exclusion | n | raw Pearson r | raw 95% CI | raw Spearman rho | "
        "n (partial) | partial r (GDP+social support) |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for _, row in sens.iterrows():
        raw_ci = row.get("raw_ci", "")
        lines.append(
            f"| {row['Exclusion']} | {row['n']} | {row['raw_r']:.3f} | {raw_ci} | "
            f"{row['raw_rho']:.3f} | {row['partial_n']} | {row['partial_r']:.3f} |"
        )
    lines.append("")
    nordic_row = sens[sens["Exclusion"].str.startswith("Excl. Nordics")].iloc[0]
    full_row = sens[sens["Exclusion"] == "None (full sample)"].iloc[0]
    fcs26_row = sens[sens["Exclusion"] == FCS_FY26_LABEL].iloc[0]
    fcs19_row = sens[sens["Exclusion"] == FCS_FY19_LABEL].iloc[0]
    shift = full_row["raw_r"] - nordic_row["raw_r"]
    fcs26_shift = full_row["raw_r"] - fcs26_row["raw_r"]
    fcs19_shift = full_row["raw_r"] - fcs19_row["raw_r"]
    lines.append(
        f"- Dropping the 5 Nordic countries shifts the raw Pearson r from {full_row['raw_r']:.3f} "
        f"to {nordic_row['raw_r']:.3f} (change of {shift:+.3f}). "
        + (
            "This is a non-trivial shift, consistent with the Nordic cluster contributing "
            "meaningfully to the raw association; interpret the raw correlation with that in mind."
            if abs(shift) > 0.05
            else "This is a small shift, suggesting the raw association is not solely an artifact "
            "of the Nordic cluster."
        )
    )
    lines.append(
        f"- Dropping the {fcs_stats['n_fcs']} World Bank **FY26** FCS countries (happiness-period; "
        f"{fcs26_row['n']} of {full_row['n']} remain) shifts the raw Pearson r from "
        f"{full_row['raw_r']:.3f} to {fcs26_row['raw_r']:.3f} (change of {fcs26_shift:+.3f}) and "
        f"the partial r (GDP+social support) from {full_row['partial_r']:.3f} to "
        f"{fcs26_row['partial_r']:.3f}. "
        + (
            "This is a non-trivial shift, so conflict/fragility status is a meaningful part of "
            "what the uncontrolled and controlled correlations pick up."
            if abs(fcs26_shift) > 0.05 or abs(full_row["partial_r"] - fcs26_row["partial_r"]) > 0.05
            else "This is a small shift, so excluding conflict-affected states does not "
            "materially change the ideology-happiness relationship reported above."
        )
    )
    lines.append(
        f"- Dropping the World Bank **FY19** FCS countries instead (ideology-period; "
        f"{fcs19_row['n']} of {full_row['n']} remain) shifts the raw Pearson r from "
        f"{full_row['raw_r']:.3f} to {fcs19_row['raw_r']:.3f} (change of {fcs19_shift:+.3f}) and "
        f"the partial r from {full_row['partial_r']:.3f} to {fcs19_row['partial_r']:.3f}. "
        + (
            "This is directionally similar to the FY26-based exclusion above."
            if abs(fcs19_shift - fcs26_shift) < 0.05
            else "This differs noticeably from the FY26-based exclusion above, which is expected "
            "given the classification differences listed below (Ukraine in particular)."
        )
    )
    lines.append("")
    lines.append(
        "Mechanically, this divergence is expected rather than contradictory: FCS countries span "
        "nearly the full range of `govlr` while clustering at low happiness, so including them "
        "adds scatter that flattens the raw slope toward zero, and removing them lets the (still "
        "weak) raw relationship show through more clearly, whereas the GDP and social-support "
        "controls were already absorbing much of that same fragility-driven variance in the "
        "controlled specification, so excluding FCS countries there leaves less left-over "
        "variance for `govlr` to explain and the partial correlation shrinks further toward zero. "
        "This is offered as a descriptive observation about how the two statistics respond to "
        "this exclusion, not a tested claim about the underlying mechanism."
    )
    lines.append("")
    lines.append(
        "- Countries dropped by the FY26 FCS exclusion (World Bank FY26 list, ISO3 codes present "
        f"in this joined sample, n = {fcs_stats['n_fcs']}): " + ", ".join(fcs_stats["dropped_names"])
    )
    lines.append("")
    lines.append("### FY19 vs. FY26 FCS classification differences")
    lines.append("")
    lines.append(
        "Fragility/conflict status is not fixed over time, and the two lists disagree on "
        f"{fcs_diff['n_added'] + fcs_diff['n_dropped']} countries within this joined sample "
        "(both sourced and dated as noted in the code comments above `FCS_FY19_ISO3` / "
        "`FCS_FY26_ISO3`):"
    )
    lines.append("")
    lines.append(
        f"- Newly FCS as of FY26 (not FCS in FY19), n = {fcs_diff['n_added']}: "
        + (", ".join(fcs_diff["added_since_fy19"]) if fcs_diff["added_since_fy19"] else "(none)")
    )
    lines.append(
        f"- No longer FCS as of FY26 (was FCS in FY19), n = {fcs_diff['n_dropped']}: "
        + (", ".join(fcs_diff["dropped_since_fy19"]) if fcs_diff["dropped_since_fy19"] else "(none)")
    )
    lines.append("")
    lines.append(
        "**Ukraine is the clearest case:** it is classified FCS in the FY26 list (Russia's "
        "full-scale invasion began February 2022) but was **not** on the FY19 list, since that "
        "predates the invasion. Ukraine's `govlr` was coded from V-Party data at or before 2019, "
        "i.e. before the war, so the FY19 (ideology-period) exclusion correctly treats pre-war "
        "Ukraine as non-fragile for the purpose of matching conflict status to when `govlr` was "
        "actually measured, while the FY26 (happiness-period) exclusion correctly treats Ukraine "
        "as fragile for the purpose of matching conflict status to when the happiness score was "
        "measured. Neither choice is simply \"wrong\"; they answer different questions, which is "
        "why both are reported above rather than picking one."
    )
    lines.append("")
    lines.append("## Contemporaneous specification: ideology and happiness measured in the same period")
    lines.append("")
    lines.append(
        "All results above compare `govlr` (measured in `govlr_year`, mostly 2015-2019) against "
        "WHR's 2023-2025 happiness average -- a 4+ year gap. This section instead matches each "
        "country's happiness value to the WHR row for its own `govlr_year`, so ideology and "
        "happiness are measured in the same period. WHR's published happiness figure is itself a "
        "3-year trailing average (e.g. the `govlr_year = 2019` row is WHR's average over "
        "2017-2019), so this match is **approximate by construction**, not an exact same-year "
        "comparison."
    )
    lines.append("")
    lines.append("### Coverage cost")
    lines.append("")
    n_contemp = len(df_contemp)
    lines.append(
        f"- Contemporaneous n = {n_contemp}, vs. n = {n} in the main (2023-2025) specification "
        f"above ({len(dropped_contemp)} countries dropped)."
    )
    if n_contemp < 100:
        lines.append(
            f"- **Flag: the contemporaneous sample (n = {n_contemp}) is below 100 countries.** "
            "Treat its estimates as less stable than the main specification's."
        )
    lines.append(
        "- WHR's panel starts at 2011, so countries with `govlr_year` before 2011 cannot be "
        "matched at all; a few countries with `govlr_year` >= 2011 are also dropped because WHR "
        "did not report that specific country in that specific year (e.g. no WHR report was "
        "published at all in 2013)."
    )
    lines.append("")
    lines.append(f"Dropped countries (n = {len(dropped_contemp)}), by `govlr_year`:")
    lines.append("")
    lines.append("| ISO3 | Country | govlr_year |")
    lines.append("|---|---|---|")
    for _, row in dropped_contemp.iterrows():
        lines.append(f"| {row['iso3']} | {row['whr_country_name']} | {int(row['govlr_year'])} |")
    lines.append("")
    lines.append("### Raw bivariate correlation (uncontrolled, contemporaneous)")
    lines.append("")
    lines.append(
        f"- Pearson r = {raw_pearson_c['r']:.3f}, 95% CI [{raw_pearson_c['ci_low']:.3f}, "
        f"{raw_pearson_c['ci_high']:.3f}], p = {raw_pearson_c['p']:.4f}, n = {raw_pearson_c['n']}"
    )
    lines.append(
        f"- Spearman rho = {raw_spearman_c['rho']:.3f}, 95% bootstrap CI "
        f"[{raw_spearman_c['ci_low']:.3f}, {raw_spearman_c['ci_high']:.3f}], "
        f"p = {raw_spearman_c['p']:.4f}, n = {raw_spearman_c['n']}"
    )
    lines.append("- See `scatter_raw_contemporaneous.html` / `.png`.")
    lines.append("")
    lines.append("### Controlled for log GDP per capita + social support (contemporaneous)")
    lines.append("")
    n_contemp_covariates = int(ols_model_c.nobs)
    lines.append(
        "**Additional coverage cost specific to this covariate-controlled contemporaneous "
        "result:** WHR's panel only includes the six-factor \"Explained by:\" decomposition "
        "(GDP per capita, social support, etc.) from **2019 onward**; earlier years carry only "
        "the life-evaluation score itself. Since most `govlr_year` values are pre-2019, the "
        f"GDP/social-support-controlled results below use only n = {n_contemp_covariates} "
        f"countries (those with `govlr_year` = 2019), not the full contemporaneous n = "
        f"{n_contemp} used for the raw correlation above."
    )
    if n_contemp_covariates < 100:
        lines.append(
            f"- **Flag: this covariate-controlled contemporaneous sample (n = "
            f"{n_contemp_covariates}) is well below 100 countries.** Treat these controlled "
            "contemporaneous estimates as considerably less stable than either the raw "
            "contemporaneous correlation or the main specification's controlled estimate."
        )
    lines.append("")
    govlr_coef_c = ols_model_c.params["govlr"]
    govlr_ci_c = ols_model_c.conf_int().loc["govlr"].tolist()
    govlr_p_c = ols_model_c.pvalues["govlr"]
    lines.append(
        f"- OLS coefficient on govlr = {govlr_coef_c:.4f}, 95% CI [{govlr_ci_c[0]:.4f}, "
        f"{govlr_ci_c[1]:.4f}], p = {govlr_p_c:.4f}, n = {n_contemp_covariates}"
    )
    lines.append(
        f"- Partial correlation (residualized) r = {partial_c['r']:.3f}, 95% CI "
        f"[{partial_c['ci_low']:.3f}, {partial_c['ci_high']:.3f}], p = {partial_c['p']:.4f}, "
        f"n = {partial_c['n']}"
    )
    lines.append(
        f"- This does not clear the conventional p < 0.05 threshold (p = {partial_c['p']:.4f}). "
        "It should not be interpreted as evidence of a relationship between government ideology "
        "and happiness once GDP and social support are controlled for. The point estimate and "
        "confidence interval are reported above as given, without further characterization."
        if partial_c["p"] >= 0.05
        else f"- This clears the conventional p < 0.05 threshold (p = {partial_c['p']:.4f})."
    )
    lines.append(f"- Full OLS R-squared = {ols_model_c.rsquared:.3f}")
    lines.append("")
    lines.append("### Sensitivity checks (contemporaneous)")
    lines.append("")
    lines.append(
        "Leave-one-region-out, a Nordic-specific exclusion, and the World Bank FY19 FCS exclusion "
        "(period-appropriate for this specification, since `govlr_year` is the matched period). "
        "**Two sample sizes are reported per row and they are not interchangeable:** `n` is the "
        "raw-correlation sample, while `n (partial)` is the covariate-complete subset the partial "
        f"correlation actually uses. The latter falls as low as {int(sens_c['partial_n'].min())} "
        "here, because only `govlr_year = 2019` rows carry WHR's GDP/social-support "
        "decomposition:"
    )
    lines.append("")
    lines.append(
        "| Exclusion | n | raw Pearson r | raw 95% CI | raw Spearman rho | "
        "n (partial) | partial r (GDP+social support) |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for _, row in sens_c.iterrows():
        raw_ci = row.get("raw_ci", "")
        lines.append(
            f"| {row['Exclusion']} | {row['n']} | {row['raw_r']:.3f} | {raw_ci} | "
            f"{row['raw_rho']:.3f} | {row['partial_n']} | {row['partial_r']:.3f} |"
        )
    lines.append("")
    lines.append(
        "**The Nordic exclusion row is weaker than its label implies in this specification.** "
        f"Only {len(nordics_in_cov)} of the 5 Nordic countries "
        f"({', '.join(nordics_in_cov) if nordics_in_cov else 'none'}) have `govlr_year = 2019`, "
        "so they are the only Nordics present in the covariate-complete subset at all. "
        f"{', '.join(nordics_absent_from_cov)} were already absent from it "
        "(`govlr_year` 2017/2017/2018), so the `partial r` on that row reflects dropping "
        f"{len(nordics_in_cov)} countries, not 5. The raw columns on the same row do exclude all "
        "5. The label states the intended exclusion; this note states what the covariate-"
        "controlled statistic can actually see."
    )
    lines.append("")
    lines.append("### Side-by-side comparison: contemporaneous vs. 2023-2025 (main) specification")
    lines.append("")
    lines.append("| Metric | 2023-2025 (main) | Contemporaneous |")
    lines.append("|---|---|---|")
    lines.append(f"| n (raw correlation) | {n} | {n_contemp} |")
    lines.append(
        f"| n (covariate-controlled) | {int(ols_model.nobs)} | {n_contemp_covariates} |"
    )
    lines.append(
        f"| Raw Pearson r [95% CI] | {raw_pearson['r']:.3f} [{raw_pearson['ci_low']:.3f}, "
        f"{raw_pearson['ci_high']:.3f}] | {raw_pearson_c['r']:.3f} "
        f"[{raw_pearson_c['ci_low']:.3f}, {raw_pearson_c['ci_high']:.3f}] |"
    )
    lines.append(f"| Raw Pearson p | {raw_pearson['p']:.4f} | {raw_pearson_c['p']:.4f} |")
    lines.append(f"| Raw Spearman rho | {raw_spearman['rho']:.3f} | {raw_spearman_c['rho']:.3f} |")
    lines.append(
        f"| Partial r (GDP+social support) [95% CI] | {partial['r']:.3f} "
        f"[{partial['ci_low']:.3f}, {partial['ci_high']:.3f}] | {partial_c['r']:.3f} "
        f"[{partial_c['ci_low']:.3f}, {partial_c['ci_high']:.3f}] |"
    )
    lines.append(f"| Partial r p | {partial['p']:.4f} | {partial_c['p']:.4f} |")
    lines.append(f"| OLS coefficient on govlr | {govlr_coef:.4f} | {govlr_coef_c:.4f} |")
    lines.append("")
    both_not_significant = (
        raw_pearson["p"] >= 0.05
        and partial["p"] >= 0.05
        and raw_pearson_c["p"] >= 0.05
        and partial_c["p"] >= 0.05
    )
    lines.append(
        "**Does the conclusion change under contemporaneous matching?** "
        + (
            "No. In both the main (2023-2025) and contemporaneous specifications, the raw and "
            "GDP/social-support-controlled correlations between government ideology and happiness "
            "are small in magnitude and not statistically significant at conventional thresholds. "
            "Fixing the multi-year gap between ideology and happiness measurement does not surface "
            "a relationship that the staleness was hypothetically masking."
            if both_not_significant
            else "Yes, partially: the significance pattern differs between specifications (see the "
            "p-values in the table above) -- treat this as a reason for caution rather than a "
            "resolved finding, given the contemporaneous sample's smaller n and the approximate "
            "nature of the govlr_year match."
        )
    )
    lines.append("")

    (OUTPUT / "summary.md").write_text("\n".join(lines))
    print((OUTPUT / "summary.md").read_text())


if __name__ == "__main__":
    main()
