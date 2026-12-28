"""Step 27. Tune two classifiers using student-grouped cross-validation."""
from pathlib import Path
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import balanced_accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from xgboost import XGBClassifier

folder = Path(__file__).resolve().parent
data = pd.read_csv(folder / 'features.csv')
train = data[data.split == 'train']
reserved = data[data.split == 'test']
if train.empty or reserved.empty or train.id_student.isin(reserved.id_student).any():
    raise ValueError('Check the student split in features.csv')
if not train.final_result.isin(['Pass','Distinction','Fail','Withdrawn']).all():
    raise ValueError('Unexpected final result')
features = ['num_of_prev_attempts','clicks','active_days','week1','week2','week3','week4']
X = train[features]
y = train.final_result.isin(['Fail','Withdrawn']).astype(int)
# Keep the same student groups and random seed as Step 25.
splitter = GroupShuffleSplit(n_splits=1,test_size=0.2,random_state=17)
fit,val = next(splitter.split(X,y,groups=train.id_student))
print('Training:',len(fit),'Validation:',len(val),'Reserved test:',len(reserved))
from sklearn.model_selection import StratifiedGroupKFold, ParameterGrid
from sklearn.base import clone
import json
import numpy as np

# Each fold reserves whole students. The scaler and class weights are fitted anew.
dev = X.iloc[fit]
labels = y.iloc[fit]
groups = train.id_student.iloc[fit]
cv = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42)
folds = list(cv.split(dev, labels, groups))
for a,b in folds:
    if set(groups.iloc[a]) & set(groups.iloc[b]):
        raise ValueError("Student overlap between folds")
    if min(labels.iloc[a].nunique(),labels.iloc[b].nunique()) != 2:
        raise ValueError("Each fold needs both outcome classes")

candidates = [
    ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(
        class_weight="balanced",max_iter=1000)),
        {"logisticregression__C":[0.01,0.1,1,10]}),
    ("XGBoost", XGBClassifier(eval_metric="logloss",n_jobs=2,random_state=42),
        {"max_depth":[2,3,5],"learning_rate":[0.05,0.1],"n_estimators":[100,150]})
]

def fit_one(base, params, rows, outcomes):
    estimator = clone(base).set_params(**params)
    if isinstance(estimator,XGBClassifier):
        estimator.set_params(scale_pos_weight=float((outcomes==0).sum()/outcomes.sum()))
    return estimator.fit(rows,outcomes)

history, summary = [], []
for name,base,grid in candidates:
    configs = list(ParameterGrid(grid))
    best = -1
    for i,params in enumerate(configs,1):
        scores = []
        for a,b in folds:
            clf = fit_one(base,params,dev.iloc[a],labels.iloc[a])
            pred = clf.predict(dev.iloc[b])
            scores.append(balanced_accuracy_score(labels.iloc[b],pred))
        mean = float(np.mean(scores))
        history.append(dict(Model=name,Settings=json.dumps(params),CV_mean=mean,
                            Fold1=scores[0],Fold2=scores[1],Fold3=scores[2]))
        print(f"{name} {i}/{len(configs)} | CV balanced accuracy {mean:.2%}",flush=True)
        if mean > best:
            best, chosen = mean, params
    final = fit_one(base,chosen,dev,labels)
    truth = y.iloc[val]
    pred = final.predict(X.iloc[val])
    tn,fp,fn,tp = confusion_matrix(truth,pred,labels=[0,1]).ravel()
    print("Selected settings:",chosen)
    summary.append(dict(Model=name,CV=best,BalancedAcc=balanced_accuracy_score(truth,pred),
        Precision=precision_score(truth,pred,zero_division=0),Recall=recall_score(truth,pred),
        F1=f1_score(truth,pred,zero_division=0),Missed=fn,FalseAlerts=fp,Settings=json.dumps(chosen)))
report = pd.DataFrame(summary)
pd.DataFrame(history).to_csv(folder/'tuning_trials.csv',index=False)
report.to_csv(folder/'tuned_validation.csv',index=False)
print("\nValidation results at the default decision threshold")
print(report.drop(columns="Settings").to_string(index=False,float_format=lambda v:f"{v:.2%}"))
