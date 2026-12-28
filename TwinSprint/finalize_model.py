"""Step 29. Freeze the validation choice before running this evaluation."""
from pathlib import Path
import json
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import balanced_accuracy_score, confusion_matrix, precision_score, recall_score, f1_score

folder = Path(__file__).resolve().parent
cutoff = 0.45
features = ['num_of_prev_attempts','clicks','active_days','week1','week2','week3','week4']
df = pd.read_csv(folder/'features.csv')
train = df[df.split=='train']
test = df[df.split=='test']
if train.empty or test.empty or train.id_student.isin(test.id_student).any():
    raise ValueError('Missing split or student overlap')
if not df.final_result.isin(['Pass','Distinction','Fail','Withdrawn']).all():
    raise ValueError('Unexpected outcome')
settings = pd.read_csv(folder/'tuned_validation.csv').set_index('Model')
params = json.loads(settings.loc['XGBoost','Settings'])
y = train.final_result.isin(['Fail','Withdrawn']).astype(int)
truth = test.final_result.isin(['Fail','Withdrawn']).astype(int)
model = XGBClassifier(**params, random_state=42, n_jobs=2, eval_metric='logloss',
                      scale_pos_weight=float((y==0).sum()/y.sum()))
model.fit(train[features],y)
model.get_booster().set_attr(alert_cutoff=str(cutoff),alert_rule='score > cutoff')
model.save_model(folder/'risk_model.ubj')
saved = XGBClassifier()
saved.load_model(folder/'risk_model.ubj')
pred = (saved.predict_proba(test[features])[:,1] > cutoff).astype(int)
tn,fp,fn,tp = confusion_matrix(truth,pred,labels=[0,1]).ravel().tolist()
report = dict(model='XGBoost',settings=params,features=features,cutoff=cutoff,
              rule='score > cutoff',train_rows=len(train),test_rows=len(test),
              balanced_accuracy=float(balanced_accuracy_score(truth,pred)),
              precision=float(precision_score(truth,pred,zero_division=0)),
              recall=float(recall_score(truth,pred)),f1=float(f1_score(truth,pred)),
              alerts=tp+fp,missed=fn,false_alerts=fp,confusion_matrix=[[tn,fp],[fn,tp]])
(folder/'risk_test_metrics.json').write_text(json.dumps(report,indent=2))
pd.DataFrame({'feature':features,'relative_gain':saved.feature_importances_}).sort_values(
    'relative_gain',ascending=False).to_csv(folder/'risk_importance.csv',index=False)
print('XGBoost | cutoff',cutoff,'| training',len(train),'| test',len(test))
for k in ['balanced_accuracy','precision','recall','f1']:
    print(k,format(report[k],'.2%'))
print('Alerts:',tp+fp,'Missed:',fn,'False alerts:',fp)
print('Confusion matrix:',report['confusion_matrix'])
