"""StudentTwin360 | Step 26. Run alongside features.csv."""
from pathlib import Path
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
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
target = y.iloc[fit]
truth = y.iloc[val]
if min(target.nunique(),truth.nunique()) < 2:
    raise ValueError('Both outcomes must appear in each development split')
models = {
    'Logistic Regression': make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=1000)),
    'Random Forest': RandomForestClassifier(n_estimators=200,min_samples_leaf=15,class_weight='balanced',random_state=42,n_jobs=2),
    'Decision Tree': DecisionTreeClassifier(max_depth=6,min_samples_leaf=30,class_weight='balanced',random_state=42),
    'XGBoost': XGBClassifier(n_estimators=150,max_depth=3,learning_rate=0.05,
        scale_pos_weight=float((target==0).sum()/target.sum()),eval_metric='logloss',random_state=42,n_jobs=2)
}
rows=[]
for name,model in models.items():
    print('Training',name,flush=True)
    model.fit(X.iloc[fit],target)
    pred=model.predict(X.iloc[val])
    tn,fp,fn,tp=confusion_matrix(truth,pred,labels=[0,1]).ravel()
    rows.append(dict(Model=name,BalancedAcc=balanced_accuracy_score(truth,pred),
        Precision=precision_score(truth,pred,zero_division=0),Recall=recall_score(truth,pred),
        F1=f1_score(truth,pred,zero_division=0),Missed=fn,FalseAlerts=fp))
report=pd.DataFrame(rows)
report.to_csv(folder/'four_model_validation.csv',index=False)
print(report.to_string(index=False,float_format=lambda v:f'{v:.2%}'))
