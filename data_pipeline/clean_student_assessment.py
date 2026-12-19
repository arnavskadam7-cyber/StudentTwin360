import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

# Load dataset

df = pd.read_csv(
    raw_folder / "studentAssessment.csv",
    na_values=["?"]
)

print("Original records:", len(df))

# Convert scores into numeric values

df["score"] = pd.to_numeric(
    df["score"],
    errors="raise"
)

# Create missing score indicator

df["score_missing"] = df["score"].isna().astype(int)

# Identify invalid scores

invalid_scores = df[
    (df["score"] < 0) |
    (df["score"] > 100)
]

print("Missing scores:", df["score_missing"].sum())

print("Invalid scores:", len(invalid_scores))

# Validate primary key

keys = ["id_student", "id_assessment"]

if df.duplicated(subset=keys).any():
    raise ValueError("Duplicate assessment records found")

if df[keys].isna().any().any():
    raise ValueError("Missing assessment keys found")

if not invalid_scores.empty:
    raise ValueError("Scores outside valid range found")

# Save cleaned dataset

df.to_csv(
    processed_folder / "studentAssessment_cleaned.csv",
    index=False
)

print("Final records:", len(df))

print("Assessment cleaning completed successfully!")