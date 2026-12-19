import pandas as pd
from pathlib import Path

folder = Path("data/raw")

student_info = pd.read_csv(
    folder / "studentInfo.csv",
    na_values=["?"]
)

vle = pd.read_csv(
    folder / "vle.csv",
    na_values=["?"]
)

student_keys = [
    "id_student",
    "code_module",
    "code_presentation"
]

resource_keys = [
    "id_site",
    "code_module",
    "code_presentation"
]

total_records = 0
invalid_students = 0
invalid_resources = 0

for chunk in pd.read_csv(
    folder / "studentVle.csv",
    chunksize=100000,
    na_values=["?"]
):

    total_records += len(chunk)

    # Validate student enrolments

    student_check = chunk.merge(
        student_info[student_keys],
        on=student_keys,
        how="left",
        indicator=True,
        validate="many_to_one"
    )

    invalid_students += (
        student_check["_merge"] == "left_only"
    ).sum()

    # Validate learning resources

    resource_check = chunk.merge(
        vle[resource_keys],
        on=resource_keys,
        how="left",
        indicator=True,
        validate="many_to_one"
    )

    invalid_resources += (
        resource_check["_merge"] == "left_only"
    ).sum()

    print("Records checked:", total_records)

print("\nFINAL VALIDATION REPORT")

print("Total records:", total_records)

print("Invalid student references:", invalid_students)

print("Invalid resource references:", invalid_resources)