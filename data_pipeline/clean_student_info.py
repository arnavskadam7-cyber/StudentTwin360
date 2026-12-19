import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

# Load dataset

df = pd.read_csv(
    raw_folder / "studentInfo.csv",
    na_values=["?"]
)

print("Original records:", len(df))

# Remove unnecessary spaces

for column in df.select_dtypes(include="object").columns:
    df[column] = df[column].str.strip()

# Standardize IMD categories

df["imd_band"] = df["imd_band"].replace({
    "10-20": "10-20%"
})

# Create missing value indicator

df["imd_missing"] = df["imd_band"].isna().astype(int)

# Validate composite key

keys = [
    "id_student",
    "code_module",
    "code_presentation"
]

if df.duplicated(subset=keys).any():
    raise ValueError("Duplicate enrolments found")

if df[keys].isna().any().any():
    raise ValueError("Missing enrolment keys found")

# Save cleaned dataset

df.to_csv(
    processed_folder / "studentInfo_cleaned.csv",
    index=False
)

print("Data cleaning completed successfully!")

print("Final records:", len(df))

print("Missing IMD values:", df["imd_missing"].sum())

print("\nUpdated IMD categories:")

print(df["imd_band"].value_counts(dropna=False))