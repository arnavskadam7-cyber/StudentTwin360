import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    raw_folder / "courses.csv",
    na_values=["?"]
)

print("Original records:", len(df))

print("Column names:", df.columns.tolist())

# Remove unnecessary spaces

for column in df.select_dtypes(include="object").columns:
    df[column] = df[column].str.strip()

# Validate composite primary key

keys = ["code_module", "code_presentation"]

if df.duplicated(subset=keys).any():
    raise ValueError("Duplicate courses found")

if df[keys].isna().any().any():
    raise ValueError("Missing course keys")

# Convert course duration into integer

df["module_presentation_length"] = pd.to_numeric(
    df["module_presentation_length"],
    errors="raise"
).astype("Int64")

# Validate course duration

duration = df["module_presentation_length"]

if duration.isna().any() or (duration <= 0).any():
    raise ValueError("Invalid course duration")

# Feature engineering

df["course_duration_weeks"] = (
    duration / 7
).round(2)

# Display statistics

print("Unique subjects:", df["code_module"].nunique())

print("Minimum duration:", duration.min())

print("Maximum duration:", duration.max())

print("Average duration:", round(duration.mean(), 2))

# Save cleaned dataset

df.to_csv(
    processed_folder / "courses_cleaned.csv",
    index=False
)

print("Final records:", len(df))

print("Course cleaning completed successfully!")