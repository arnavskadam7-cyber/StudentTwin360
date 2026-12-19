import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    raw_folder / "vle.csv",
    na_values=["?"]
)

print("Original records:", len(df))

# Remove unnecessary spaces

for column in df.select_dtypes(include="object").columns:
    df[column] = df[column].str.strip()

# Standardize activity types

df["activity_type"] = df["activity_type"].str.lower()

# Convert week columns

for column in ["week_from", "week_to"]:

    df[column] = pd.to_numeric(
        df[column],
        errors="raise"
    ).astype("Int64")

# Validate primary key

if df["id_site"].duplicated().any():
    raise ValueError("Duplicate resource IDs")

if df["id_site"].isna().any():
    raise ValueError("Missing resource IDs")

# Check week consistency

invalid_weeks = df[
    df["week_from"] > df["week_to"]
]

print("Invalid week ranges:", len(invalid_weeks))

if not invalid_weeks.empty:
    raise ValueError("Invalid week ranges found")

# Feature engineering

df["has_week_schedule"] = (
    df["week_from"].notna() &
    df["week_to"].notna()
).astype(int)

# Display statistics

print("Unique activity types:",
      df["activity_type"].nunique())

print("\nActivity distribution:")

print(df["activity_type"].value_counts())

print("\nResources with complete schedules:",
      df["has_week_schedule"].sum())

# Save cleaned dataset

df.to_csv(
    processed_folder / "vle_cleaned.csv",
    index=False
)

print("Final records:", len(df))

print("VLE cleaning completed successfully!")