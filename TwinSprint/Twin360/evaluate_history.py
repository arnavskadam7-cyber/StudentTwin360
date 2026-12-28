"""Offline evaluation only. No student identifiers in the output."""
import sys,json
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.metrics import precision_score,recall_score,f1_score,roc_auc_score,mean_absolute_error,mean_squared_error
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

def evaluate(folder,clean):
    df=pd.read_csv(folder/'features.csv')
    keys=['id_student','code_module','code_presentation']
    if df.duplicated(keys).any() or df.id_student.isna().any() or not set(df.split)=={'train','test'} or df.groupby('id_student').split.nunique().max()>1:
        raise ValueError('Need unique enrolments and disjoint train/test student IDs.')
    if not df.final_result.isin(['Pass','Distinction','Fail','Withdrawn']).all():raise ValueError('Unexpected outcome')
    tr=df.split=='train'
    y=df.final_result.isin(['Fail','Withdrawn']).astype(int)
    metrics={'train_enrolments':int(tr.sum()),'test_enrolments':int((~tr).sum())}
    def score(p,threshold):
        pred=p>threshold
        return {**{fn.__name__:float(fn(y[~tr],pred,zero_division=0)) for fn in [precision_score,recall_score,f1_score]},'roc_auc':float(roc_auc_score(y[~tr],p)),'threshold':threshold}
    X=df[['num_of_prev_attempts','clicks','active_days']]
    base=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=1000)).fit(X[tr],y[tr])
    metrics['logistic_baseline']=score(base.predict_proba(X[~tr])[:,1],.5)
    if (folder/'risk_model.ubj').exists() and (folder/'risk_test_metrics.json').exists():
        from xgboost import XGBClassifier
        report=json.loads((folder/'risk_test_metrics.json').read_text())
        cols=report['features']
        if set(cols)&{'final_result','support_score','split','id_student'} or report['test_rows']!=metrics['test_enrolments'] or report['train_rows']!=metrics['train_enrolments']:
            raise ValueError('Check model inputs or split.')
        model=XGBClassifier()
        model.load_model(folder/'risk_model.ubj')
        metrics['saved_xgboost']=score(model.predict_proba(df.loc[~tr,cols])[:,1],float(report['cutoff']))
    if clean:
        a=pd.read_csv(clean/'assessments_cleaned.csv')
        s=pd.read_csv(clean/'studentAssessment_cleaned.csv')
        # Estimate the first scheduled TMA/CMA after day 27 among graded submissions.
        a=a[a.assessment_type.isin(['TMA','CMA']) & a.date.gt(27)].sort_values(['date','id_assessment']).drop_duplicates(keys[1:])
        t=s[(s.is_banked==0)&(s.date_submitted>27)&s.score.between(0,100)].merge(a,on='id_assessment',validate='m:1')
        z=df.merge(t[keys+['score']],on=keys,validate='1:1').dropna(subset=['mean_mark'])
        train=z.split=='train'
        if min(train.sum(),(~train).sum())<2:raise ValueError('Insufficient eligible assessment history.')
        Z=z[['mean_mark','submitted','late','active_days','clicks','num_of_prev_attempts']]
        pred=RandomForestRegressor(n_estimators=80,min_samples_leaf=5,random_state=42).fit(Z[train],z.score[train]).predict(Z[~train])
        metrics['next_assessment_test_rows']=int((~train).sum())
        for name,p in [('prior_average',z.mean_mark[~train]),('random_forest',pred)]:
            metrics[name]=dict(MAE=float(mean_absolute_error(z.score[~train],p)),RMSE=float(np.sqrt(mean_squared_error(z.score[~train],p))))
    return metrics
if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None),indent=2))
