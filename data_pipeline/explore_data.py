import pandas as pd

student_info = pd.read_csv("data/raw/studentInfo.csv")

print("First 5 records:")
print(student_info.head())

print("Rows and columns:")
print(student_info.shape)

print("Column names:")
print(student_info.columns)

print("Dataset information:")
student_info.info()

print("Missing values:")
print(student_info.isnull().sum())

print("Duplicate records:")
print(student_info.duplicated().sum())

print("\nTotal records:")
print(len(student_info))

print("\nUnique students:")
print(student_info["id_student"].nunique())

print("\nUnique subjects:")
print(student_info["code_module"].unique())

print("\nAcademic sessions:")
print(student_info["code_presentation"].unique())

print("\nFinal result distribution:")
print(student_info["final_result"].value_counts())

print("\nPrevious attempts:")
print(student_info["num_of_prev_attempts"].value_counts())

print("\nIMD categories:")
print(student_info["imd_band"].value_counts(dropna=False))

print("\nTotal records:")
print(len(student_info))

print("\nUnique student IDs:")
print(student_info["id_student"].nunique())

print("\nRepeated student IDs:")
print(student_info.duplicated(
    subset=["id_student"]
).sum())

print("\nDuplicate composite keys:")
print(student_info.duplicated(
    subset=[
        "id_student",
        "code_module",
        "code_presentation"
    ]
).sum())

print("\nMissing key values:")
print(student_info[
    ["id_student", "code_module", "code_presentation"]
].isnull().sum())