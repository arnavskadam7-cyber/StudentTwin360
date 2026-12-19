import pandas as pd
from pathlib import Path

folder = Path("data/raw")

primary_keys = {
    "courses": [
        "code_module", "code_presentation"
    ],

    "studentInfo": [
        "id_student", "code_module", "code_presentation"
    ],

    "studentRegistration": [
        "id_student", "code_module", "code_presentation"
    ],

    "assessments": [
        "id_assessment"
    ],

    "studentAssessment": [
        "id_student", "id_assessment"
    ],

    "vle": [
        "id_site"
    ]
}

for table, keys in primary_keys.items():

    df = pd.read_csv(
        folder / f"{table}.csv",
        na_values=["?"]
    )

    print("\n" + "=" * 50)

    print("Table:", table)

    print("Proposed Primary Key:", keys)

    print("Total Records:", len(df))

    print("Duplicate Keys:",
          df.duplicated(subset=keys).sum())

    print("Missing Key Values:",
          df[keys].isnull().sum().sum())
    