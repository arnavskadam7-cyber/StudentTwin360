import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    raw_folder / "studentRegistration.csv",
    na_values=["?"]
)

print("Original records:", len(df))

# Convert date columns

date_columns = [
    "date_registration",
    "date_unregistration"
]

for column in date_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="raise"
    ).astype("Int64")

# Create missing registration indicator

df["registration_date_missing"] = (
    df["date_registration"].isna().astype(int)
)

# Identify recorded withdrawals

df["has_withdrawal_date"] = (
    df["date_unregistration"].notna().astype(int)
)

# Validate composite primary key

keys = [
    "id_student",
    "code_module",
    "code_presentation"
]

if df.duplicated(subset=keys).any():
    raise ValueError("Duplicate registration records")

if df[keys].isna().any().any():
    raise ValueError("Missing registration keys")

# Check date consistency

invalid_dates = df[
    df["date_unregistration"] < df["date_registration"]
]

print("Invalid date sequences:", len(invalid_dates))

print("Missing registration dates:",
      df["registration_date_missing"].sum())

print("Recorded withdrawal dates:",
      df["has_withdrawal_date"].sum())

print("Without withdrawal dates:",
      df["date_unregistration"].isna().sum())

# Stop if dates require investigation

if not invalid_dates.empty:
    raise ValueError("Withdrawal before registration")

# Save cleaned data

df.to_csv(
    processed_folder / "studentRegistration_cleaned.csv",
    index=False
)

print("Final records:", len(df))

print("Registration cleaning completed successfully!")