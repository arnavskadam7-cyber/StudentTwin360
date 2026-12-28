"""Step 28: compare alert thresholds on the Step 27 validation students."""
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
import json

settings = pd.read_csv(folder/'tuned_validation.csv').set_index('Model')
target = y.iloc[fit]
truth = y.iloc[val]
models = {
    'Logistic Regression': make_pipeline(StandardScaler(), LogisticRegression(class_weight='balanced',max_iter=1000)),
    'XGBoost': XGBClassifier(eval_metric='logloss', n_jobs=2, random_state=42,
        scale_pos_weight=float((target==0).sum()/target.sum()))
}
results = []
for name,model in models.items():
    model.set_params(**json.loads(settings.loc[name,'Settings']))
    model.fit(X.iloc[fit],target)
    scores = model.predict_proba(X.iloc[val])[:,1]
    for cutoff in (0.35,0.40,0.45,0.50,0.55,0.60):
        predictions = (scores > cutoff).astype(int)
        tn,fp,fn,tp = confusion_matrix(truth,predictions,labels=[0,1]).ravel()
        if cutoff == 0.50 and (fn != settings.loc[name,'Missed'] or fp != settings.loc[name,'FalseAlerts']):
            raise ValueError('Default results changed. Check features.csv and Step 27 settings.')
        results.append(dict(Model=name,Cutoff=cutoff,Alerts=int(tp+fp),Missed=fn,FalseAlerts=fp,
            Recall=recall_score(truth,predictions),Precision=precision_score(truth,predictions,zero_division=0),
            BalancedAcc=balanced_accuracy_score(truth,predictions)))
report=pd.DataFrame(results)
report.to_csv(folder/'threshold_results.csv',index=False)
print(report.to_string(index=False,formatters={k:'{:.2%}'.format for k in ['Recall','Precision','BalancedAcc']}))
