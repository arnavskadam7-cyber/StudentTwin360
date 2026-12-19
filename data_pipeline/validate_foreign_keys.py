import pandas as pd
from pathlib import Path

folder = Path("data/raw")

assessments = pd.read_csv(
    folder / "assessments.csv",
    na_values=["?"]
)

student_assessment = pd.read_csv(
    folder / "studentAssessment.csv",
    na_values=["?"]
)

student_info = pd.read_csv(
    folder / "studentInfo.csv",
    na_values=["?"]
)

# Validate assessment IDs

invalid_assessments = student_assessment[
    ~student_assessment["id_assessment"].isin(
        assessments["id_assessment"]
    )
]

# Validate student IDs exist

invalid_students = student_assessment[
    ~student_assessment["id_student"].isin(
        student_info["id_student"]
    )
]

print("Total assessment records:",
      len(student_assessment))

print("Invalid assessment references:",
      len(invalid_assessments))

print("Invalid student references:",
      len(invalid_students))

# Combine assessment details with student marks

merged_data = student_assessment.merge(
    assessments[
        ["id_assessment",
         "code_module",
         "code_presentation"]
    ],
    on="id_assessment",
    how="left",
    validate="many_to_one"
)

# Define composite key

keys = [
    "id_student",
    "code_module",
    "code_presentation"
]

# Validate student enrolment

validation = merged_data.merge(
    student_info[keys],
    on=keys,
    how="left",
    indicator=True,
    validate="many_to_one"
)

# Extract unmatched records

invalid_enrollments = validation[
    validation["_merge"] == "left_only"
]

print("\nTotal records checked:", len(validation))

print("Invalid enrollments:", len(invalid_enrollments))

print("Valid enrollments:",
      len(validation) - len(invalid_enrollments))