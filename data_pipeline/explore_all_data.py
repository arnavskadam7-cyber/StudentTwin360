import pandas as pd

from pathlib import Path

folder = Path("data/raw")

for file in sorted(folder.glob("*.csv")):

    print("\n" + "=" * 60)

    print("Dataset:", file.name)

    df = pd.read_csv(file, nrows=5)

    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nNumber of columns:")
    print(len(df.columns))

    print("\nFirst 5 records:")
    print(df.to_string(index=False))