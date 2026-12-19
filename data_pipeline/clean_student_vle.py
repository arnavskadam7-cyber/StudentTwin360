import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")
processed_folder = Path("data/processed")

processed_folder.mkdir(parents=True, exist_ok=True)

input_file = raw_folder / "studentVle.csv"
output_file = processed_folder / "studentVle_cleaned.csv"
temp_file = processed_folder / "studentVle_cleaned.tmp"

total_rows = 0
total_clicks = 0
chunk_count = 0

for chunk in pd.read_csv(
    input_file,
    chunksize=100000,
    na_values=["?"]
):

    chunk_count += 1

    # Remove unnecessary spaces

    for column in ["code_module", "code_presentation"]:
        chunk[column] = chunk[column].str.strip()

    # Convert numeric columns

    numeric_columns = [
        "id_student",
        "id_site",
        "date",
        "sum_click"
    ]

    for column in numeric_columns:
        chunk[column] = pd.to_numeric(
            chunk[column],
            errors="raise"
        ).astype("Int64")

    # Validate missing values

    if chunk.isna().any().any():
        raise ValueError(
            f"Missing values in chunk {chunk_count}"
        )

    # Validate click counts

    if (chunk["sum_click"] < 0).any():
        raise ValueError(
            f"Negative clicks in chunk {chunk_count}"
        )

    # Feature engineering

    chunk["activity_week"] = (chunk["date"] // 7) + 1

    # Update statistics

    total_rows += len(chunk)
    total_clicks += chunk["sum_click"].sum()

    # Save each cleaned chunk

    chunk.to_csv(
        temp_file,
        mode="w" if chunk_count == 1 else "a",
        header=chunk_count == 1,
        index=False
    )

    print("Completed chunk:", chunk_count)

# Verify record count

if total_rows != 10655280:
    raise ValueError("Unexpected total record count")

# Publish completed file

temp_file.replace(output_file)

print("\nFINAL CLEANING REPORT")

print("Total chunks:", chunk_count)
print("Total records:", total_rows)
print("Total clicks:", total_clicks)

print("Student VLE cleaning completed successfully!")
