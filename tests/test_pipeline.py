"""
Targeted tests for the ideology-vs-happiness pipeline.

Scope is deliberately narrow: these cover the things that would silently
change a *published number* if they broke, not general code coverage. In
particular the two hand-transcribed World Bank FCS lists are the largest
unverifiable input in the pipeline, so they are pinned (test 6) -- pinning
does not prove the transcription is correct, but it does mean a later edit
cannot quietly move the headline FCS happiness gap.

Run with:  .venv/bin/python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pycountry
import pytest

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import analyze as A  # noqa: E402
import build_dataset as B  # noqa: E402

DATA = BASE / "data"
COV_COLS = ["gdp_contrib", "social_support_contrib"]

# WHR country names with no ISO 3166-1 alpha-3 code. These are deliberately
# unmappable, not oversights, and are expected to be dropped from the join.
KNOWN_UNMAPPABLE = {"North Cyprus", "Somaliland Region"}


# ---------------------------------------------------------------------------
# 1. ISO3 mapping
# ---------------------------------------------------------------------------

def test_every_whr_2025_country_maps_to_iso3():
    """A WHR rename must not silently drop a country from the join."""
    whr = pd.read_excel(B.WHR_XLSX)
    names = whr.loc[whr["Year"] == 2025, "Country name"].unique()
    unmapped = sorted(
        n for n in names
        if B.country_name_to_iso3(n) is None and n not in KNOWN_UNMAPPABLE
    )
    assert unmapped == [], f"WHR 2025 countries with no ISO3 mapping: {unmapped}"


def test_full_whr_panel_unmappables_are_only_the_known_ones():
    """The year-aligned spec uses the whole 2011-2025 panel, so unmappable
    names there matter too. Any new one should fail loudly rather than be
    silently excluded."""
    whr = pd.read_excel(B.WHR_XLSX)
    unmapped = {
        n for n in whr["Country name"].unique() if B.country_name_to_iso3(n) is None
    }
    assert unmapped == KNOWN_UNMAPPABLE, (
        f"unexpected unmappable WHR names: {sorted(unmapped - KNOWN_UNMAPPABLE)}; "
        f"no longer unmappable: {sorted(KNOWN_UNMAPPABLE - unmapped)}"
    )


def test_manual_overrides_do_not_silently_contradict_pycountry():
    """If pycountry resolves an overridden name to a *different* code, the
    override is either wrong or masking an upstream rename. Overrides that
    pycountry cannot resolve at all are the legitimate use case."""
    conflicts = []
    for name, code in B.MANUAL_ISO3_OVERRIDES.items():
        if code is None:
            continue  # deliberately unmappable
        try:
            resolved = pycountry.countries.lookup(name).alpha_3
        except LookupError:
            continue  # this is exactly why the override exists
        if resolved != code:
            conflicts.append((name, code, resolved))
    assert conflicts == [], f"override disagrees with pycountry: {conflicts}"


# ---------------------------------------------------------------------------
# 2. load_vdem_govlr picks the latest year
# ---------------------------------------------------------------------------

def test_load_vdem_govlr_takes_latest_year(monkeypatch):
    synthetic = pd.DataFrame(
        {
            "country_name": ["Testland"] * 3 + ["Otherland"] * 2,
            "country_text_id": ["TST"] * 3 + ["OTH"] * 2,
            # deliberately not in chronological order
            "year": [2016.0, 2011.0, 2019.0, 2015.0, 2013.0],
            A.__dict__.get("GOV_LR_COL", B.GOV_LR_COL): [0.2, 0.9, 0.7, 0.4, 0.1],
            B.REGION_COL: [5.0] * 3 + [4.0] * 2,
        }
    )
    monkeypatch.setattr(B.pyreadr, "read_r", lambda _p: {"vdem": synthetic})

    out = B.load_vdem_govlr().set_index("iso3")

    assert out.loc["TST", "govlr_year"] == 2019
    assert out.loc["TST", "govlr"] == pytest.approx(0.7)
    assert out.loc["OTH", "govlr_year"] == 2015
    assert out.loc["OTH", "govlr"] == pytest.approx(0.4)


def test_load_vdem_govlr_ignores_rows_missing_govlr(monkeypatch):
    """A NaN in the most recent year must not become the 'latest' value."""
    synthetic = pd.DataFrame(
        {
            "country_name": ["Testland"] * 2,
            "country_text_id": ["TST"] * 2,
            "year": [2015.0, 2019.0],
            B.GOV_LR_COL: [0.42, np.nan],
            B.REGION_COL: [5.0, 5.0],
        }
    )
    monkeypatch.setattr(B.pyreadr, "read_r", lambda _p: {"vdem": synthetic})

    out = B.load_vdem_govlr().set_index("iso3")
    assert out.loc["TST", "govlr_year"] == 2015
    assert out.loc["TST", "govlr"] == pytest.approx(0.42)


# ---------------------------------------------------------------------------
# 3. Year-aligned match is exact-year, with no neighbour-year fallback
# ---------------------------------------------------------------------------

def _panel_row(iso3, name, year, happiness):
    return {
        "whr_country_name": name,
        "iso3": iso3,
        "Year": year,
        "happiness": happiness,
        "gdp_contrib": 1.0,
        "social_support_contrib": 1.0,
        "life_expectancy_contrib": 1.0,
        "freedom_contrib": 1.0,
        "generosity_contrib": 1.0,
        "corruption_contrib": 1.0,
    }


def test_year_aligned_match_is_exact_year_and_drops_unmatched(monkeypatch):
    # The WHR26 Figure 2.1 workbook has no Year == 2013 row, mirroring the real
    # panel. (The 2013 edition of the report exists; the workbook row does not.)
    panel = pd.DataFrame(
        [
            _panel_row("AAA", "Aland", 2012, 5.0),
            _panel_row("AAA", "Aland", 2014, 6.0),
            _panel_row("AAA", "Aland", 2019, 7.0),
            _panel_row("BBB", "Bland", 2019, 4.0),
        ]
    )
    monkeypatch.setattr(B, "load_whr_panel", lambda: panel)

    merged_2025 = pd.DataFrame(
        [
            # exact hit on 2014
            {"iso3": "AAA", "whr_country_name": "Aland", "vdem_country_name": "Aland",
             "govlr": 0.5, "govlr_year": 2014, "region_code": 5.0,
             "region_label": "x", "is_nordic": False},
            # 2013 has no WHR row -> must drop, NOT snap to 2012 or 2014
            {"iso3": "BBB", "whr_country_name": "Bland", "vdem_country_name": "Bland",
             "govlr": 0.6, "govlr_year": 2013, "region_code": 4.0,
             "region_label": "y", "is_nordic": False},
        ]
    )

    matched, dropped = B.build_year_aligned(merged_2025)

    assert matched["iso3"].tolist() == ["AAA"]
    # the 2014 value, not 2012's 5.0 or 2019's 7.0
    assert matched.iloc[0]["happiness"] == pytest.approx(6.0)
    assert dropped["iso3"].tolist() == ["BBB"]
    assert dropped.iloc[0]["govlr_year"] == 2013
    assert "Year" not in matched.columns


def test_year_aligned_drops_pre_2011_govlr_years(monkeypatch):
    panel = pd.DataFrame([_panel_row("AAA", "Aland", 2011, 5.0)])
    monkeypatch.setattr(B, "load_whr_panel", lambda: panel)

    merged_2025 = pd.DataFrame(
        [{"iso3": "AAA", "whr_country_name": "Aland", "vdem_country_name": "Aland",
          "govlr": 0.5, "govlr_year": 1984, "region_code": 4.0,
          "region_label": "y", "is_nordic": False}]
    )
    matched, dropped = B.build_year_aligned(merged_2025)
    assert len(matched) == 0
    assert dropped["govlr_year"].tolist() == [1984]


# ---------------------------------------------------------------------------
# 4. partial_correlation residual/label alignment
# ---------------------------------------------------------------------------

def test_partial_correlation_returns_index_aligned_to_residuals():
    """This is the regression test for the mislabelled-scatter bug: residuals
    are computed on the covariate-complete subset, so the returned index must
    identify exactly those rows."""
    df = pd.DataFrame(
        {
            "iso3": ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"],
            "happiness": [5.0, 6.0, 7.0, 4.0, 5.5, 6.5],
            "govlr": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
            "gdp_contrib": [1.0, 2.0, np.nan, 4.0, 5.0, 6.0],
            "social_support_contrib": [1.0, 2.0, 3.0, np.nan, 5.0, 6.0],
        }
    )
    res = A.partial_correlation(df, "happiness", "govlr", COV_COLS)

    # CCC and DDD each have one missing covariate and must be excluded.
    assert len(res["index"]) == 4
    assert df.loc[res["index"], "iso3"].tolist() == ["AAA", "BBB", "EEE", "FFF"]
    assert len(res["resid_x"]) == len(res["index"])
    assert len(res["resid_y"]) == len(res["index"])
    assert res["n"] == 4
    # And the labels a caller would derive are the surviving ones, not the
    # first four rows of the full frame.
    assert df.loc[res["index"], "iso3"].tolist() != df["iso3"].tolist()[:4]


def test_pearson_ci_is_nan_below_minimum_n():
    """Fisher-z SE = 1/sqrt(n-3) is inf at n=3; must not emit a [-1, 1] CI."""
    res = A.pearson_with_ci(np.array([1.0, 2.0, 3.0]), np.array([2.0, 1.0, 4.0]))
    assert res["n"] == 3
    assert np.isnan(res["ci_low"]) and np.isnan(res["ci_high"])


# ---------------------------------------------------------------------------
# 5. Partial correlation agrees with OLS
# ---------------------------------------------------------------------------

def test_partial_correlation_p_matches_ols_p_on_real_data():
    """Two independent code paths for the same quantity; they must not diverge.
    The partial-correlation t-test and the OLS t-test on the same coefficient
    are algebraically equivalent, so the p-values should match tightly."""
    df = pd.read_csv(DATA / "merged_dataset.csv")
    partial = A.partial_correlation(df, "happiness", "govlr", COV_COLS)
    model = A.ols_controlled(df, "happiness", "govlr", COV_COLS)

    assert partial["p"] == pytest.approx(model.pvalues["govlr"], rel=1e-6)
    # Sign must agree too: a partial r and the OLS slope point the same way.
    assert np.sign(partial["r"]) == np.sign(model.params["govlr"])
    assert partial["n"] == int(model.nobs)


def test_partial_correlation_p_matches_ols_p_year_aligned():
    """Same check on the covariate-sparse year-aligned frame, where the
    dropna() paths in the two functions could plausibly diverge."""
    df = pd.read_csv(DATA / "merged_dataset_year_aligned.csv")
    partial = A.partial_correlation(df, "happiness", "govlr", COV_COLS)
    model = A.ols_controlled(df, "happiness", "govlr", COV_COLS)

    assert partial["n"] == int(model.nobs)
    assert partial["p"] == pytest.approx(model.pvalues["govlr"], rel=1e-6)


def test_hc3_matches_conventional_coefficient_but_own_pvalue():
    """HC3 must not change the point estimate -- only the inference. This pins
    that the robust path reports the *same* coefficient (so the two p-values in
    summary.md describe one estimate, not two) while producing its own p-value
    from a different variance estimator."""
    df = pd.read_csv(DATA / "merged_dataset.csv")
    model, hc3_p, (lo, hi) = A.ols_with_hc3(df, "happiness", "govlr", COV_COLS)

    # Same estimate, same sample.
    assert model.params["govlr"] == pytest.approx(-0.6093, abs=5e-4)
    assert int(model.nobs) == 140
    # Robust inference is a genuinely different number here, and in this dataset
    # it is the more conservative one.
    assert hc3_p != pytest.approx(model.pvalues["govlr"], rel=1e-6)
    assert hc3_p > model.pvalues["govlr"]
    # CI must still bracket the point estimate.
    assert lo < model.params["govlr"] < hi


# ---------------------------------------------------------------------------
# 7. Same-sample comparison separates re-timing from re-sampling
# ---------------------------------------------------------------------------

def test_same_sample_restriction_isolates_retiming():
    """The published side-by-side table claims to separate the effect of
    re-timing from the effect of re-sampling. That only holds if the middle
    column really is the main specification's happiness values on the
    year-aligned membership, so pin both the membership and the resulting
    figures."""
    main = pd.read_csv(DATA / "merged_dataset.csv")
    aligned = pd.read_csv(DATA / "merged_dataset_year_aligned.csv")

    same_raw = main[main["iso3"].isin(set(aligned["iso3"]))]
    assert len(same_raw) == len(aligned) == 124

    cov_iso3 = set(
        aligned.loc[aligned[["happiness", "govlr"] + COV_COLS].dropna().index, "iso3"]
    )
    same_cov = main[main["iso3"].isin(cov_iso3)]
    assert len(same_cov) == 33

    # The middle column must use 2023-2025 happiness, not the matched-year
    # values: if these ever became equal the comparison would be vacuous.
    merged = same_raw.merge(aligned, on="iso3", suffixes=("_main", "_aligned"))
    assert not np.allclose(merged["happiness_main"], merged["happiness_aligned"])

    # Re-sampling alone flips the sign of the controlled coefficient, which is
    # the substantive point of adding this column.
    full_model = A.ols_controlled(main, "happiness", "govlr", COV_COLS)
    same_model = A.ols_controlled(same_cov, "happiness", "govlr", COV_COLS)
    assert full_model.params["govlr"] < 0 < same_model.params["govlr"]


# ---------------------------------------------------------------------------
# 6. FCS set integrity (pins the hand-transcribed lists)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,fcs", [("FY19", A.FCS_FY19_ISO3), ("FY26", A.FCS_FY26_ISO3)])
def test_fcs_codes_are_wellformed(name, fcs):
    bad = sorted(c for c in fcs if not (isinstance(c, str) and len(c) == 3 and c.isupper() and c.isalpha()))
    assert bad == [], f"{name} contains malformed codes: {bad}"


@pytest.mark.parametrize("name,fcs", [("FY19", A.FCS_FY19_ISO3), ("FY26", A.FCS_FY26_ISO3)])
def test_fcs_codes_are_real_iso3_except_deliberate_exceptions(name, fcs):
    """XKX (Kosovo) is not ISO 3166-1; it is used deliberately to match V-Dem's
    own code. Anything else non-ISO is a transcription error."""
    deliberate_non_iso = {"XKX"}
    unknown = sorted(
        c for c in fcs
        if c not in deliberate_non_iso and pycountry.countries.get(alpha_3=c) is None
    )
    assert unknown == [], f"{name} contains non-ISO3 codes: {unknown}"


def test_fcs_list_sizes_are_pinned():
    """Transcribed from PDFs; pinned so an edit cannot drift unnoticed."""
    assert len(A.FCS_FY19_ISO3) == 36
    assert len(A.FCS_FY26_ISO3) == 38


def test_fcs_fy19_vs_fy26_difference_is_pinned():
    """Pins the full-list symmetric difference. XKX appears only in FY19,
    which is what makes the Kosovo handling load-bearing."""
    assert sorted(A.FCS_FY26_ISO3 - A.FCS_FY19_ISO3) == [
        "BFA", "CMR", "ETH", "NER", "NGA", "STP", "UKR", "VEN",
    ]
    assert sorted(A.FCS_FY19_ISO3 - A.FCS_FY26_ISO3) == [
        "CIV", "DJI", "GMB", "LBR", "TGO", "XKX",
    ]
    # Ukraine is the case the write-up leans on: FCS in FY26, not in FY19.
    assert "UKR" in A.FCS_FY26_ISO3
    assert "UKR" not in A.FCS_FY19_ISO3


def test_fcs_sample_restricted_diff_matches_published_counts():
    """Pins the in-sample figures quoted in summary.md (7 added / 5 dropped),
    which differ from the full-list diff because some FCS countries are not
    in the joined sample at all."""
    df = pd.read_csv(DATA / "merged_dataset.csv")
    diff = A.fcs_classification_diff(df, A.FCS_FY19_ISO3, A.FCS_FY26_ISO3)
    assert diff["n_added"] == 7
    assert diff["n_dropped"] == 5
    assert diff["ukraine_in_sample"] is True


def test_headline_fcs_gap_is_pinned():
    """The single number most likely to be quoted from this analysis."""
    df = pd.read_csv(DATA / "merged_dataset.csv")
    s = A.fcs_descriptive_comparison(df, A.FCS_FY26_ISO3)
    assert s["n_fcs"] == 21
    assert s["n_non_fcs"] == 119
    assert s["mean_fcs"] == pytest.approx(4.531, abs=5e-4)
    assert s["mean_non_fcs"] == pytest.approx(5.855, abs=5e-4)
    assert s["diff_non_minus_fcs"] == pytest.approx(1.324, abs=5e-4)
    assert s["t_p"] < 1e-6
