import pandas as pd
from pathlib import Path

folder = Path("data/raw")

def load_data(filename):
    return pd.read_csv(
        folder / f"{filename}.csv",
        na_values=["?"]
    )

courses = load_data("courses")
students = load_data("studentInfo")
assessments = load_data("assessments")
vle = load_data("vle")
registration = load_data("studentRegistration")

course_keys = [
    "code_module",
    "code_presentation"
]

student_keys = [
    "id_student",
    "code_module",
    "code_presentation"
]

def validate_relationship(child, parent, keys):

    result = child.merge(
        parent[keys],
        on=keys,
        how="left",
        indicator=True,
        validate="many_to_one"
    )

    return (result["_merge"] == "left_only").sum()


print("Invalid student courses:",
      validate_relationship(students, courses, course_keys))

print("Invalid assessment courses:",
      validate_relationship(assessments, courses, course_keys))

print("Invalid VLE courses:",
      validate_relationship(vle, courses, course_keys))

print("Invalid registrations:",
      validate_relationship(registration, students, student_keys))

print("Students without registration:",
      validate_relationship(students, registration, student_keys))