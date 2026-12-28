"""Compare models on a student-grouped validation split inside training data."""
from pathlib import Path
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import balanced_accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

folder = Path(__file__).resolve().parent
data = pd.read_csv(folder / "features.csv")
features = ["num_of_prev_attempts", "clicks", "active_days", "week1", "week2", "week3", "week4"]
train = data.loc[data.split == "train"].copy()
test = data.loc[data.split == "test"]
if train.empty or test.empty or train.id_student.isin(test.id_student).any():
    raise ValueError("Check the train/test split in features.csv")
if not train.final_result.isin(["Pass","Distinction","Fail","Withdrawn"]).all():
    raise ValueError("Unexpected outcome in final_result")
X = train[features]
y = train.final_result.isin(["Fail","Withdrawn"]).astype(int)
splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=17)
fit, val = next(splitter.split(X, y, groups=train.id_student))
truth = y.iloc[val]
print("Training rows:", len(fit), "Validation rows:", len(val), "Reserved test rows:", len(test))
models = {
    "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced",max_iter=1000)),
    "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=15,
        class_weight="balanced", random_state=42, n_jobs=2)
}
results = []
for name, model in models.items():
    model.fit(X.iloc[fit], y.iloc[fit])
    pred = model.predict(X.iloc[val])
    tn, fp, fn, tp = confusion_matrix(truth, pred, labels=[0,1]).ravel()
    results.append(dict(Model=name, BalancedAcc=balanced_accuracy_score(truth,pred),
        Precision=precision_score(truth,pred,zero_division=0), Recall=recall_score(truth,pred,zero_division=0),
        F1=f1_score(truth,pred,zero_division=0), Missed=fn, FalseAlerts=fp))
report = pd.DataFrame(results)
report.to_csv(folder / "validation_results.csv", index=False)
print(report.to_string(index=False, float_format=lambda x: f"{x:.2%}"))
