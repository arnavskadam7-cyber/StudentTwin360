import pandas as pd
from pathlib import Path

folder = Path("data/raw")

file = folder / "studentVle.csv"

chunk_size = 100000

total_rows = 0
total_clicks = 0
chunk_count = 0
missing_values = None

for chunk in pd.read_csv(
    file,
    chunksize=chunk_size,
    na_values=["?"]
):

    chunk_count += 1

    total_rows += len(chunk)

    total_clicks += chunk["sum_click"].sum()

    if missing_values is None:
        missing_values = chunk.isnull().sum()
    else:
        missing_values += chunk.isnull().sum()

    print("Processed chunk:", chunk_count)

print("\nTotal chunks:", chunk_count)

print("Total records:", total_rows)

print("Total clicks:", total_clicks)

print("\nMissing values:")
print(missing_values)