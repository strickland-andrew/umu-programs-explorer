"""Data loading and preparation for the UMU program explorer."""

from pathlib import Path
import pandas as pd

AWLEVELS = {
    5: "Bachelor's",
    7: "Master's",
    17: "Doctorate - Research/Scholarship",
    18: "Doctorate - Professional Practice",
    19: "Doctorate - Other",
}

SECTOR_MAP = {
    1: "Public",
    2: "Private nonprofit",
    3: "Private for-profit",
}

SECTOR_PREFIXES = {
    1: "PUBLIC",
    2: "PRIVATE_NONPROFIT",
    3: "PRIVATE_FOR_PROFIT",
}


def _require_file(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(
            f"Required data file not found: {path}\n"
            "Check the project folder structure in README.md."
        )
    return path


def _clean_soc_codes(series: pd.Series) -> pd.Series:
    return (
        series.astype(str)
        .str.strip()
        .str.replace('="', "", regex=False)
        .str.replace('"', "", regex=False)
        .str.replace(r"\.0$", "", regex=True)
    )


def _add_sector_metrics(base: pd.DataFrame, source: pd.DataFrame,
                        suffix: str = "") -> pd.DataFrame:
    """Add school counts and completions by IPEDS sector."""
    grouped = source.groupby(["CIPCODE", "AWLEVEL", "SECTOR"]).agg(
        schools=("UNITID", "nunique"),
        completions=("CTOTALT", "sum"),
    ).reset_index()

    school_wide = grouped.pivot_table(
        index=["CIPCODE", "AWLEVEL"],
        columns="SECTOR",
        values="schools",
        aggfunc="sum",
        fill_value=0,
    )
    completion_wide = grouped.pivot_table(
        index=["CIPCODE", "AWLEVEL"],
        columns="SECTOR",
        values="completions",
        aggfunc="sum",
        fill_value=0,
    )

    for sector, prefix in SECTOR_PREFIXES.items():
        school_col = f"{prefix}_SCHOOLS{suffix}"
        completion_col = f"{prefix}_COMPLETIONS{suffix}"
        base[school_col] = [
            school_wide.loc[(r.CIPCODE, r.AWLEVEL), sector]
            if (r.CIPCODE, r.AWLEVEL) in school_wide.index
            and sector in school_wide.columns else 0
            for r in base[["CIPCODE", "AWLEVEL"]].itertuples(index=False)
        ]
        base[completion_col] = [
            completion_wide.loc[(r.CIPCODE, r.AWLEVEL), sector]
            if (r.CIPCODE, r.AWLEVEL) in completion_wide.index
            and sector in completion_wide.columns else 0
            for r in base[["CIPCODE", "AWLEVEL"]].itertuples(index=False)
        ]

    return base


def load_analysis_data(data_dir="data", state="OH", umu_unitid=204185,
                       start_year=2021, end_year=2025):
    """
    Load source files and return:
      1. final_candidates: program-level metrics used by the scatterplot.
      2. school_programs: school-level completions used by the click-through table.

    Expected files:
      data/IPEDS_Schools.xlsx
      data/IPEDS/c{end_year}_a.csv
      data/IPEDS/c{start_year}_a.csv
      data/CIP/CIP2020_SOC2018_Crosswalk.xlsx
      data/BLS/projections2025.csv
    """
    data_dir = Path(data_dir)

    schools_file = _require_file(data_dir / "IPEDS_Schools.xlsx")
    current_completions_file = _require_file(
        data_dir / "IPEDS" / f"c{end_year}_a.csv"
    )
    prior_completions_file = _require_file(
        data_dir / "IPEDS" / f"c{start_year}_a.csv"
    )
    crosswalk_file = _require_file(
        data_dir / "CIP" / "CIP2020_SOC2018_Crosswalk.xlsx"
    )
    projections_file = _require_file(data_dir / "BLS" / "projections2025.csv")

    # Institution comparison group
    schools = pd.read_excel(schools_file, sheet_name="All Colleges")
    required_school_cols = {"UNITID", "INSTNM", "CITY", "STABBR", "SECTOR"}
    missing = required_school_cols - set(schools.columns)
    if missing:
        raise ValueError(f"IPEDS_Schools.xlsx is missing columns: {sorted(missing)}")

    schools["UNITID"] = pd.to_numeric(schools["UNITID"], errors="coerce")
    ohio_schools = schools[schools["STABBR"] == state].copy()
    competitor_ids = ohio_schools["UNITID"].dropna().astype(int).unique()
    competitor_schools = schools[schools["UNITID"].isin(competitor_ids)].copy()

    # Current-year completions and candidate programs
    completions = pd.read_csv(
        current_completions_file,
        usecols=["UNITID", "CIPCODE", "AWLEVEL", "CTOTALT"],
    )
    completions["UNITID"] = pd.to_numeric(completions["UNITID"], errors="coerce")
    completions = completions[
        completions["UNITID"].isin(competitor_ids)
        & completions["AWLEVEL"].isin(AWLEVELS)
    ].copy()
    completions["DEGREE_LEVEL"] = completions["AWLEVEL"].map(AWLEVELS)
    completions["CTOTALT"] = pd.to_numeric(
        completions["CTOTALT"], errors="coerce"
    ).fillna(0)

    programs = completions.groupby(
        ["CIPCODE", "AWLEVEL", "DEGREE_LEVEL"], as_index=False
    ).agg(
        SCHOOLS_OFFERING=("UNITID", "nunique"),
        TOTAL_COMPLETIONS=("CTOTALT", "sum"),
    )

    umu_programs = completions.loc[
        completions["UNITID"] == umu_unitid, ["CIPCODE", "AWLEVEL"]
    ].drop_duplicates()
    programs = programs.merge(
        umu_programs.assign(UMU_OFFERS=True),
        on=["CIPCODE", "AWLEVEL"],
        how="left",
    )
    programs["UMU_OFFERS"] = programs["UMU_OFFERS"].fillna(False).astype(bool)
    candidate_programs = programs[~programs["UMU_OFFERS"]].copy()

    # CIP-to-SOC crosswalk and program titles
    cip_soc = pd.read_excel(crosswalk_file, sheet_name="CIP-SOC").rename(
        columns={
            "CIP2020Code": "CIPCODE",
            "CIP2020Title": "CIPTITLE",
            "SOC2018Code": "SOC_CODE",
            "SOC2018Title": "SOC_TITLE",
        }
    )
    cip_soc["SOC_CODE"] = _clean_soc_codes(cip_soc["SOC_CODE"])
    cip_titles = cip_soc[["CIPCODE", "CIPTITLE"]].drop_duplicates("CIPCODE")
    candidate_occupations = candidate_programs.merge(
        cip_soc, on="CIPCODE", how="left"
    )

    # BLS projections
    projections = pd.read_csv(projections_file).rename(
        columns={
            "Occupation Code": "SOC_CODE",
            "Occupation Title": "OCCUPATION",
            "Employment 2025": "PROJECTED_EMPLOYMENT_2025",
            "Employment 2035": "PROJECTED_EMPLOYMENT_2035",
            "Employment Change, 2025-2035": "PROJECTED_EMPLOYMENT_CHANGE",
            "Employment Percent Change, 2025-2035": "PROJECTED_GROWTH",
            "Occupational Openings, 2025-2035 Annual Average": "ANNUAL_OPENINGS",
            "Median Annual Wage 2025": "PROJECTED_MEDIAN_WAGE",
        }
    )
    projections["SOC_CODE"] = _clean_soc_codes(projections["SOC_CODE"])

    projection_cols = [
        "PROJECTED_EMPLOYMENT_2025",
        "PROJECTED_EMPLOYMENT_2035",
        "PROJECTED_EMPLOYMENT_CHANGE",
        "PROJECTED_GROWTH",
        "ANNUAL_OPENINGS",
    ]
    for col in projection_cols:
        if col not in projections.columns:
            projections[col] = pd.NA
        projections[col] = pd.to_numeric(projections[col], errors="coerce")

    candidate_projections = candidate_occupations.merge(
        projections[["SOC_CODE", "OCCUPATION"] + projection_cols],
        on="SOC_CODE",
        how="left",
    )
    candidate_projections = candidate_projections[
        candidate_projections["SOC_CODE"] != "99-9999"
    ].copy()

    projection_summary = candidate_projections.groupby(
        ["CIPCODE", "AWLEVEL", "DEGREE_LEVEL"], as_index=False
    ).agg(
        PROJECTED_EMPLOYMENT_2025=(
            "PROJECTED_EMPLOYMENT_2025", lambda x: x.sum(min_count=1)
        ),
        PROJECTED_EMPLOYMENT_2035=(
            "PROJECTED_EMPLOYMENT_2035", lambda x: x.sum(min_count=1)
        ),
        PROJECTED_GROWTH=("PROJECTED_GROWTH", "mean"),
        ANNUAL_OPENINGS=("ANNUAL_OPENINGS", lambda x: x.sum(min_count=1)),
    )
    projection_summary["PROJECTED_EMPLOYMENT_CHANGE"] = (
        projection_summary["PROJECTED_EMPLOYMENT_2035"]
        - projection_summary["PROJECTED_EMPLOYMENT_2025"]
    )

    final_candidates = candidate_programs.merge(
        projection_summary,
        on=["CIPCODE", "AWLEVEL", "DEGREE_LEVEL"],
        how="left",
    )

    # Prior-year program counts and completions
    prior_completions = pd.read_csv(
        prior_completions_file,
        usecols=["UNITID", "CIPCODE", "AWLEVEL", "CTOTALT"],
    )
    prior_completions["UNITID"] = pd.to_numeric(
        prior_completions["UNITID"], errors="coerce"
    )
    prior_completions = prior_completions[
        prior_completions["UNITID"].isin(competitor_ids)
        & prior_completions["AWLEVEL"].isin(AWLEVELS)
    ].copy()
    prior_completions["DEGREE_LEVEL"] = prior_completions["AWLEVEL"].map(AWLEVELS)
    prior_completions["CTOTALT"] = pd.to_numeric(
        prior_completions["CTOTALT"], errors="coerce"
    ).fillna(0)

    programs_prior = prior_completions.groupby(
        ["CIPCODE", "AWLEVEL", "DEGREE_LEVEL"], as_index=False
    ).agg(
        SCHOOLS_OFFERING_2021=("UNITID", "nunique"),
        TOTAL_COMPLETIONS_2021=("CTOTALT", "sum"),
    )
    final_candidates = final_candidates.merge(
        programs_prior,
        on=["CIPCODE", "AWLEVEL", "DEGREE_LEVEL"],
        how="left",
    )
    final_candidates["SCHOOL_CHANGE"] = (
        final_candidates["SCHOOLS_OFFERING"]
        - final_candidates["SCHOOLS_OFFERING_2021"]
    )
    final_candidates["COMPLETION_CHANGE"] = (
        final_candidates["TOTAL_COMPLETIONS"]
        - final_candidates["TOTAL_COMPLETIONS_2021"]
    )
    final_candidates["COMPLETION_PERCENT_CHANGE"] = (
        final_candidates["COMPLETION_CHANGE"]
        / final_candidates["TOTAL_COMPLETIONS_2021"] * 100
    )
    final_candidates.loc[
        final_candidates["TOTAL_COMPLETIONS_2021"] == 0,
        "COMPLETION_PERCENT_CHANGE",
    ] = pd.NA

    final_candidates = final_candidates.merge(
        cip_titles, on="CIPCODE", how="left"
    )
    final_candidates = final_candidates[
        final_candidates["CIPTITLE"].notna()
    ].copy()

    # Sector-level counts for current and prior years
    school_sectors = competitor_schools[["UNITID", "SECTOR"]].drop_duplicates(
        "UNITID"
    )
    current_sector_data = completions.merge(
        school_sectors, on="UNITID", how="left"
    )
    prior_sector_data = prior_completions.merge(
        school_sectors, on="UNITID", how="left"
    )

    final_candidates = _add_sector_metrics(
        final_candidates, current_sector_data
    )
    final_candidates = _add_sector_metrics(
        final_candidates, prior_sector_data, suffix="_2021"
    )

    for prefix in SECTOR_PREFIXES.values():
        final_candidates[f"{prefix}_SCHOOL_CHANGE"] = (
            final_candidates[f"{prefix}_SCHOOLS"]
            - final_candidates[f"{prefix}_SCHOOLS_2021"]
        )
        final_candidates[f"{prefix}_COMPLETION_CHANGE"] = (
            final_candidates[f"{prefix}_COMPLETIONS"]
            - final_candidates[f"{prefix}_COMPLETIONS_2021"]
        )
        final_candidates[f"{prefix}_COMPLETION_PERCENT_CHANGE"] = (
            final_candidates[f"{prefix}_COMPLETION_CHANGE"]
            / final_candidates[f"{prefix}_COMPLETIONS_2021"] * 100
        )
        final_candidates.loc[
            final_candidates[f"{prefix}_COMPLETIONS_2021"] == 0,
            f"{prefix}_COMPLETION_PERCENT_CHANGE",
        ] = pd.NA

    # School-level rows for the click-through detail table
    school_detail = competitor_schools[
        ["UNITID", "INSTNM", "CITY", "STABBR", "SECTOR"]
    ].drop_duplicates("UNITID").copy()
    school_detail["SECTOR_NAME"] = school_detail["SECTOR"].map(SECTOR_MAP)

    school_programs = completions.merge(
        school_detail[
            ["UNITID", "INSTNM", "CITY", "STABBR", "SECTOR_NAME"]
        ],
        on="UNITID",
        how="left",
    )
    school_programs = school_programs.groupby(
        [
            "CIPCODE", "AWLEVEL", "DEGREE_LEVEL", "UNITID",
            "INSTNM", "CITY", "STABBR", "SECTOR_NAME",
        ],
        as_index=False,
        dropna=False,
    ).agg(COMPLETIONS=("CTOTALT", "sum"))

    # Add 2021 school-level completions
    prior_school_programs = prior_completions.groupby(
        ["CIPCODE", "AWLEVEL", "UNITID"],
        as_index=False,
    ).agg(COMPLETIONS_2021=("CTOTALT", "sum"))

    school_programs = school_programs.merge(
        prior_school_programs,
        on=["CIPCODE", "AWLEVEL", "UNITID"],
        how="left",
    )

    school_programs["COMPLETIONS_2021"] = (
        school_programs["COMPLETIONS_2021"].fillna(0)
    )

    prior_baseline = school_programs["COMPLETIONS_2021"].where(
        school_programs["COMPLETIONS_2021"] > 0
    )

    school_programs["COMPLETION_PERCENT_CHANGE"] = (
        (school_programs["COMPLETIONS"] - school_programs["COMPLETIONS_2021"])
        / prior_baseline
        * 100
    )

    school_programs = school_programs.merge(
        cip_titles, on="CIPCODE", how="left"
    )

    print(
        f"Prepared {len(final_candidates):,} candidate programs "
        f"and {school_programs['UNITID'].nunique():,} school records "
        f"for {state}."
    )
    return final_candidates, school_programs
