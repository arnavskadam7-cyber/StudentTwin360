import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    raw_folder / "assessments.csv",
    na_values=["?"]
)

print("Original records:", len(df))

# Remove unwanted spaces

for column in df.select_dtypes(include="object").columns:
    df[column] = df[column].str.strip()

# Convert assessment dates and weights

df["date"] = pd.to_numeric(
    df["date"], errors="raise"
).astype("Int64")

df["weight"] = pd.to_numeric(
    df["weight"], errors="raise"
)

# Create missing date indicator

df["date_missing"] = df["date"].isna().astype(int)

# Validate assessment weights

invalid_weights = df[
    (df["weight"] < 0) |
    (df["weight"] > 100)
]

# Validate primary key

if df["id_assessment"].duplicated().any():
    raise ValueError("Duplicate assessment IDs")

if df["id_assessment"].isna().any():
    raise ValueError("Missing assessment IDs")

if not invalid_weights.empty:
    raise ValueError("Invalid assessment weights")

# Display results

print("Missing dates:", df["date_missing"].sum())

print("Invalid weights:", len(invalid_weights))

print("\nAssessment types:")
print(df["assessment_type"].value_counts())

print("\nMissing dates by assessment type:")
print(df[df["date"].isna()]["assessment_type"].value_counts())

# Save cleaned dataset

df.to_csv(
    processed_folder / "assessments_cleaned.csv",
    index=False
)

print("Final records:", len(df))

print("Assessment cleaning completed successfully!")