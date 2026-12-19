import pandas as pd
from pathlib import Path
report = []
folder = Path("data/raw")

for file in sorted(folder.glob("*.csv")):

    print("\n" + "=" * 60)

    print("Dataset:", file.name)

    total_rows = 0
    missing_values = None

    for chunk in pd.read_csv(
        file,
        chunksize=100000,
        na_values=["?"]
    ):

        total_rows += len(chunk)

        if missing_values is None:
            missing_values = chunk.isnull().sum()
        else:
            missing_values += chunk.isnull().sum()

    print("Total records:", total_rows)

    print("\nMissing values:")

    print(missing_values)

    print("\nMissing percentage:")

    if total_rows > 0:
        percentage = (missing_values / total_rows) * 100

        print(percentage.round(2))
        
        for column in missing_values.index:

            report.append({
                "Dataset": file.name,
                "Column": column,
                "Total_Rows": total_rows,
                "Missing_Count": missing_values[column],
                "Missing_Percentage": round(
                    percentage[column], 2
                )
            })
            
report_df = pd.DataFrame(report)

report_df.to_csv(
    "data_quality_report.csv",
    index=False
)

print("\nColumns containing missing values:")

print(
    report_df[
        report_df["Missing_Count"] > 0
    ].to_string(index=False)
)
        