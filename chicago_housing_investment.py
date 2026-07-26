import pandas as pd
import geopandas as gpd
from pathlib import Path

YEARS_BACK = 3
BASE_PATH    = Path(os.getenv("MUSIC_PROJECT_PATH"))
# Housing need, by community area 
acs = pd.read_json("https://data.cityofchicago.org/resource/t68z-cikk.json")
acs["under_25_000"] = pd.to_numeric(acs["under_25_000"], errors="coerce")
acs["total_population"] = pd.to_numeric(acs["total_population"], errors="coerce")
acs["pct_under_25k"] = acs["under_25_000"] / acs["total_population"]

# drop unnecessary data

acs = acs.drop(columns=[
    "male_0_to_17", "male_18_to_24", "male_25_to_34", "male_35_to_49", "male_50_to_64", "male_65",
    "female_0_to_17", "female_18_to_24", "female_25_to_34", "female_35_to_49", "female_50_to_64", "female_65",
    "white", "black_or_african_american", "american_indian_or_alaska", "asian",
    "native_hawaiin_or_pacific", "other_race", "multiracial",
    "white_not_hispanic_or_latino", "hispanic_or_latino",
])


# Community area boundaries
boundaries = gpd.read_file("https://data.cityofchicago.org/resource/igwz-8jzy.geojson")

# filter to Chicago and the last N years
cdbg_path = r"C:\Users\blinksxoxo\Documents\Coding Projects\CDBG_PROGRAM_ACTIVITY_7483524436251125016.geojson"
cdbg = gpd.read_file(cdbg_path)
cdbg = cdbg[(cdbg["CITY"].str.upper() == "CHICAGO") & (cdbg["STATE"] == "IL")].copy()

cdbg["COMPLETED_DT"] = pd.to_datetime(cdbg["COMPLETED_DT"], errors="coerce")
cdbg = cdbg[(cdbg["COMPLETED_DT"].dt.year >= 1990) & (cdbg["COMPLETED_DT"].dt.year <= 2026)]

# HUD reporting lags; using last 3 years of data available
max_year = cdbg["COMPLETED_DT"].dt.year.max()
min_year = max_year - YEARS_BACK + 1
cdbg = cdbg[cdbg["COMPLETED_DT"].dt.year >= min_year]

cdbg = cdbg.set_crs(boundaries.crs, allow_override=True)

# determine $$ allocation
joined = gpd.sjoin(cdbg, boundaries[["community", "geometry"]], predicate="within")

# aggregate CDBG $ by community area, merge onto ACS table
cdbg_by_ca = joined.groupby("community")["ACTV_FUNDING_AMT"].sum().reset_index()
cdbg_by_ca.columns = ["community_area_name", "cdbg_dollars_last_3yrs"]

acs["community_area"] = acs["community_area"].astype(str).str.upper().str.strip()
cdbg_by_ca["community_area_name"] = cdbg_by_ca["community_area_name"].astype(str).str.upper().str.strip()
chicago_ca_housing_investment = acs.merge(cdbg_by_ca, left_on="community_area", right_on="community_area_name", how="left")
chicago_ca_housing_investment["cdbg_dollars_last_3yrs"] = chicago_ca_housing_investment["cdbg_dollars_last_3yrs"].fillna(0)

# activity details to show what funds used for

chicago_cdbg_activities = joined[[
    "community", "GROUPING", "NAME", "ACTV_FUNDING_AMT", "COMPLETED_DT"
]].rename(columns={"community": "community_area"}).copy()
chicago_cdbg_activities["community_area"] = (
    chicago_cdbg_activities["community_area"].str.upper().str.strip()
)

acs["community_area"] = acs["community_area"].astype(str).str.upper().str.strip()
cdbg_by_ca["community_area_name"] = cdbg_by_ca["community_area_name"].astype(str).str.upper().str.strip()
chicago_ca_housing_investment = acs.merge(cdbg_by_ca, left_on="community_area", right_on="community_area_name", how="left")
chicago_ca_housing_investment["cdbg_dollars_last_3yrs"] = chicago_ca_housing_investment["cdbg_dollars_last_3yrs"].fillna(0)

# metric: are lower-income neighborhoods getting proportional investment?
chicago_ca_housing_investment["cdbg_dollars_per_pct_low_income"] = (
    chicago_ca_housing_investment["cdbg_dollars_last_3yrs"] / chicago_ca_housing_investment["pct_under_25k"].replace(0, pd.NA)
)
chicago_ca_housing_investment.to_csv(BASE_PATH  + "chicago_ca_housing_investment.csv", index=False)
chicago_cdbg_activities.to_csv(BASE_PATH  + "chicago_cdbg_activities.csv", index=False)
