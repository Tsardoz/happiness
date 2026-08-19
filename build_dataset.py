"""
Build the country-level analysis panel joining:
  - World Happiness Report 2026 (2023-2025 three-year-average row per country)
  - V-Dem/V-Party government economic left-right ideology (v2xpas_economic_government)

Key caveat (see PLAN / summary.md): v2xpas_economic_government is derived from the
V-Party dataset, which has never been updated past 2019. There is no V-Dem/V-Party
measure of government ideology for 2023-2025. We therefore use each country's LATEST
available (year, value) pair as a stale snapshot, and carry that year forward as
`govlr_year` so staleness is auditable downstream.

Outputs:
  - data/merged_dataset.csv                analysis panel (inner join on ISO3)
  - data/merged_dataset_year_aligned.csv   happiness re-matched to each country's govlr_year
  - data/year_aligned_dropped.csv          countries the year-aligned match cannot cover
  - output/join_diagnostics.md             countries present in one source but not the other
"""
import re
from pathlib import Path

import pandas as pd
import pycountry
import pyreadr

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUTPUT = BASE / "output"
OUTPUT.mkdir(exist_ok=True)

WHR_XLSX = DATA / "WHR26_Data_Figure_2.1.xlsx"
VDEM_RDATA = DATA / "vdem.RData"

GOV_LR_COL = "v2xpas_economic_government"
REGION_COL = "e_regionpol_6C"

REGION_LABELS = {
    1.0: "Eastern Europe & Central Asia",
    2.0: "Latin America & Caribbean",
    3.0: "Middle East & North Africa",
    4.0: "Sub-Saharan Africa",
    5.0: "Western Europe & North America",
    6.0: "Asia & Pacific",
}

NORDIC_ISO3 = {"FIN", "ISL", "DNK", "SWE", "NOR"}

# Manual overrides for WHR country names that pycountry's fuzzy search either
# mismatches or cannot resolve at all. Values of None mean "known non-standard
# entity with no ISO 3166-1 alpha-3 code" -> will show up as unmatched.
MANUAL_ISO3_OVERRIDES = {
    # Entries below use the exact strings as they appear in the WHR26 file
    # (verified by direct inspection), plus a few common synonyms in case a
    # future WHR edition or V-Dem country_name spells them differently.
    "Congo": "COG",  # WHR's "Congo" = Republic of the Congo (Brazzaville)
    "DR Congo": "COD",
    "Democratic Republic of the Congo": "COD",
    "Republic of the Congo": "COG",
    "Côte d\u2019Ivoire": "CIV",  # curly apostrophe, as used by WHR26
    "Cote d'Ivoire": "CIV",
    "Ivory Coast": "CIV",
    "Hong Kong SAR of China": "HKG",
    "Hong Kong S.A.R. of China": "HKG",
    "Lao PDR": "LAO",
    "Laos": "LAO",
    "Republic of Moldova": "MDA",
    "Moldova": "MDA",
    "Russian Federation": "RUS",
    "Russia": "RUS",
    "Türkiye": "TUR",
    "Turkiye": "TUR",
    "Turkey": "TUR",
    "Viet Nam": "VNM",
    "Vietnam": "VNM",
    "Republic of Korea": "KOR",
    "South Korea": "KOR",
    "Czechia": "CZE",
    "North Macedonia": "MKD",
    "Eswatini": "SWZ",
    "Swaziland": "SWZ",
    "Taiwan Province of China": "TWN",
    "State of Palestine": "PSE",
    "Palestinian Territories": "PSE",
    "Kosovo": "XKX",  # non-ISO, but matches V-Dem's own code for Kosovo
    "North Cyprus": None,  # no official ISO3 code; flagged as unmatched if present
    "Iran": "IRN",
    "Syria": "SYR",
    "Venezuela": "VEN",
    "Bolivia": "BOL",
    "Tanzania": "TZA",
    "Gambia": "GMB",
    "The Gambia": "GMB",
    "Cape Verde": "CPV",
    "Myanmar": "MMR",
    "Burma": "MMR",
    "Somaliland Region": None,  # breakaway region, no ISO3; kept distinct from Somalia
}


def country_name_to_iso3(name: str) -> str | None:
    if name in MANUAL_ISO3_OVERRIDES:
        return MANUAL_ISO3_OVERRIDES[name]
    try:
        return pycountry.countries.lookup(name).alpha_3
    except LookupError:
        pass
    # try stripping parenthetical qualifiers, e.g. "Congo (Brazzaville)"
    stripped = re.sub(r"\s*\(.*\)\s*", "", name).strip()
    if stripped != name:
        try:
            return pycountry.countries.lookup(stripped).alpha_3
        except LookupError:
            pass
    return None


def load_whr() -> pd.DataFrame:
    df = pd.read_excel(WHR_XLSX)
    df = df[df["Year"] == 2025].copy()
    df["iso3"] = df["Country name"].apply(country_name_to_iso3)
    keep_cols = [
        "Country name",
        "iso3",
        "Life evaluation (3-year average)",
        "Explained by: Log GDP per capita",
        "Explained by: Social support",
        "Explained by: Healthy life expectancy",
        "Explained by: Freedom to make life choices",
        "Explained by: Generosity",
        "Explained by: Perceptions of corruption",
    ]
    df = df[keep_cols].rename(
        columns={
            "Country name": "whr_country_name",
            "Life evaluation (3-year average)": "happiness",
            "Explained by: Log GDP per capita": "gdp_contrib",
            "Explained by: Social support": "social_support_contrib",
            "Explained by: Healthy life expectancy": "life_expectancy_contrib",
            "Explained by: Freedom to make life choices": "freedom_contrib",
            "Explained by: Generosity": "generosity_contrib",
            "Explained by: Perceptions of corruption": "corruption_contrib",
        }
    )
    return df


def load_whr_panel() -> pd.DataFrame:
    """Full 2011-2025 WHR panel (one row per country-year), ISO3-mapped, for
    the year-aligned (govlr_year-matched) specification. Unlike load_whr(),
    this keeps every year and the `Year` column instead of filtering to 2025.
    """
    df = pd.read_excel(WHR_XLSX)
    df["iso3"] = df["Country name"].apply(country_name_to_iso3)
    keep_cols = [
        "Country name",
        "iso3",
        "Year",
        "Life evaluation (3-year average)",
        "Explained by: Log GDP per capita",
        "Explained by: Social support",
        "Explained by: Healthy life expectancy",
        "Explained by: Freedom to make life choices",
        "Explained by: Generosity",
        "Explained by: Perceptions of corruption",
    ]
    df = df[keep_cols].rename(
        columns={
            "Country name": "whr_country_name",
            "Life evaluation (3-year average)": "happiness",
            "Explained by: Log GDP per capita": "gdp_contrib",
            "Explained by: Social support": "social_support_contrib",
            "Explained by: Healthy life expectancy": "life_expectancy_contrib",
            "Explained by: Freedom to make life choices": "freedom_contrib",
            "Explained by: Generosity": "generosity_contrib",
            "Explained by: Perceptions of corruption": "corruption_contrib",
        }
    )
    df = df.dropna(subset=["iso3"])
    # Guard against the same ISO3-collision risk as load_whr(), but per year.
    df = df.drop_duplicates(subset=["Year", "iso3"], keep="first")
    return df


def build_year_aligned(merged_2025: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Year-aligned specification: for each of the countries already in the
    2023-2025 joined sample (`merged_2025`), replace the WHR-derived columns
    with the WHR row whose reporting year equals the country's own
    `govlr_year`.

    IMPORTANT -- what this alignment does and does not do. WHR's published
    figure is a 3-year trailing average, and V-Party codings are
    election-anchored. So this matches the ENDING YEAR of the happiness window
    to the year the ideology score was coded; it does NOT measure happiness
    during the tenure of the government being coded. A country with
    `govlr_year` = 2019 is paired with a happiness window covering roughly
    2017-2019, much of which can predate the coded government entirely. The
    name is deliberately "year-aligned" rather than "contemporaneous" for that
    reason.

    Coverage: WHR's panel starts at 2011, so countries with `govlr_year` < 2011
    cannot be matched. The WHR 2026 "Data for Figure 2.1" workbook also
    contains no `Year == 2013` row, so 2013 ideology readings have no row to
    match -- that is a gap in this workbook's panel, NOT an absence of a 2013
    edition of the report (World Happiness Report 2013 was published).
    Unmatched countries are returned separately as `dropped`.
    """
    panel = load_whr_panel()
    base = merged_2025[
        ["iso3", "whr_country_name", "vdem_country_name", "govlr", "govlr_year",
         "region_code", "region_label", "is_nordic"]
    ].copy()

    merged = base.merge(
        panel.drop(columns=["whr_country_name"]),
        left_on=["iso3", "govlr_year"],
        right_on=["iso3", "Year"],
        how="left",
    )
    matched = merged[merged["Year"].notna()].drop(columns=["Year"]).reset_index(drop=True)
    dropped = (
        merged[merged["Year"].isna()][["iso3", "whr_country_name", "govlr_year"]]
        .sort_values("govlr_year")
        .reset_index(drop=True)
    )
    return matched, dropped


def load_vdem_govlr() -> pd.DataFrame:
    res = pyreadr.read_r(str(VDEM_RDATA))
    vdem = res["vdem"]
    cols = ["country_name", "country_text_id", "year", GOV_LR_COL, REGION_COL]
    sub = vdem[cols].dropna(subset=[GOV_LR_COL]).copy()
    sub = sub.sort_values("year")
    latest = sub.groupby("country_text_id", as_index=False).tail(1)
    latest = latest.rename(
        columns={
            "country_name": "vdem_country_name",
            "country_text_id": "iso3",
            "year": "govlr_year",
            GOV_LR_COL: "govlr",
            REGION_COL: "region_code",
        }
    )
    latest["region_label"] = latest["region_code"].map(REGION_LABELS)
    latest["is_nordic"] = latest["iso3"].isin(NORDIC_ISO3)
    latest["govlr_year"] = latest["govlr_year"].astype(int)
    return latest[
        ["iso3", "vdem_country_name", "govlr", "govlr_year", "region_code", "region_label", "is_nordic"]
    ]


def build() -> None:
    whr = load_whr()
    vdem = load_vdem_govlr()

    unmatched_whr = whr[whr["iso3"].isna()]
    whr_matched = whr.dropna(subset=["iso3"])

    # Guard against duplicate ISO3 mappings colliding (e.g. Somaliland -> SOM
    # colliding with Somalia itself). Keep first, report the rest as a note.
    dup_iso3 = whr_matched[whr_matched.duplicated("iso3", keep=False)]
    whr_matched = whr_matched.drop_duplicates("iso3", keep="first")

    merged = whr_matched.merge(vdem, on="iso3", how="inner")

    whr_only = sorted(set(whr_matched["iso3"]) - set(vdem["iso3"]))
    vdem_only = sorted(set(vdem["iso3"]) - set(whr_matched["iso3"]))
    whr_only_names = (
        whr_matched[whr_matched["iso3"].isin(whr_only)][["iso3", "whr_country_name"]]
        .sort_values("iso3")
    )
    vdem_only_names = (
        vdem[vdem["iso3"].isin(vdem_only)][["iso3", "vdem_country_name"]].sort_values("iso3")
    )

    merged.to_csv(DATA / "merged_dataset.csv", index=False)

    lines = []
    lines.append("# Join diagnostics: WHR 2026 x V-Dem/V-Party government left-right")
    lines.append("")
    lines.append(
        f"- WHR 2026 countries (2023-2025 row): {len(whr)} "
        f"({len(unmatched_whr)} could not be mapped to an ISO3 code)"
    )
    lines.append(f"- V-Dem/V-Party countries with a usable `{GOV_LR_COL}` value (any year): {len(vdem)}")
    lines.append(f"- Countries present in both, joined on ISO3: **{len(merged)}**")
    lines.append("")
    lines.append("## `govlr_year` distribution in the joined sample (staleness check)")
    lines.append("")
    year_counts = merged["govlr_year"].value_counts().sort_index(ascending=False)
    lines.append("| Year | Countries |")
    lines.append("|---|---|")
    for yr, cnt in year_counts.items():
        lines.append(f"| {yr} | {cnt} |")
    lines.append("")
    lines.append(
        f"- Countries with `govlr_year >= 2017`: {(merged['govlr_year'] >= 2017).sum()} "
        f"of {len(merged)}"
    )
    lines.append("")
    lines.append("## WHR countries with no ISO3 match (dropped before join)")
    lines.append("")
    if len(unmatched_whr):
        for _, row in unmatched_whr.iterrows():
            lines.append(f"- {row['whr_country_name']}")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("## In WHR (with ISO3) but not in V-Dem/V-Party gov-lr data")
    lines.append("")
    if len(whr_only_names):
        for _, row in whr_only_names.iterrows():
            lines.append(f"- {row['iso3']}: {row['whr_country_name']}")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("## In V-Dem/V-Party gov-lr data but not in WHR 2026")
    lines.append("")
    if len(vdem_only_names):
        for _, row in vdem_only_names.iterrows():
            lines.append(f"- {row['iso3']}: {row['vdem_country_name']}")
    else:
        lines.append("- (none)")
    lines.append("")
    if len(dup_iso3):
        lines.append("## Note: duplicate ISO3 mappings on the WHR side (first kept, rest dropped)")
        lines.append("")
        for _, row in dup_iso3.iterrows():
            lines.append(f"- {row['iso3']}: {row['whr_country_name']}")
        lines.append("")

    (OUTPUT / "join_diagnostics.md").write_text("\n".join(lines))

    print(f"Wrote {DATA / 'merged_dataset.csv'} with {len(merged)} rows")
    print(f"Wrote {OUTPUT / 'join_diagnostics.md'}")

    # --- Year-aligned (govlr_year-matched) specification --------------------
    matched_aligned, dropped_aligned = build_year_aligned(merged)
    matched_aligned.to_csv(DATA / "merged_dataset_year_aligned.csv", index=False)
    dropped_aligned.to_csv(DATA / "year_aligned_dropped.csv", index=False)
    print(
        f"Wrote {DATA / 'merged_dataset_year_aligned.csv'} with {len(matched_aligned)} rows "
        f"({len(dropped_aligned)} dropped for lacking a WHR row at their govlr_year)"
    )


if __name__ == "__main__":
    build()
