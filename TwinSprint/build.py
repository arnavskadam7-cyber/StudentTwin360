"""Run from TwinSprint. Data stays local. Days 0..27 are the observation window."""
from pathlib import Path
import json, sys
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import balanced_accuracy_score, confusion_matrix

K=['id_student','code_module','code_presentation']
C=K[1:]
def build(root):
    def read(name, **kw):
        return pd.read_csv(root/(name+'_cleaned.csv'),na_values=['?'],**kw)
    s=read('studentInfo')[K+['num_of_prev_attempts','final_result']]
    reg=read('studentRegistration')[K+['date_registration','date_unregistration']]
    s=s.merge(reg,on=K,validate='1:1',how='left',indicator=True)
    if not s._merge.eq('both').all(): raise ValueError('Missing registration')
    s=s[s.date_registration.le(27)&(s.date_unregistration.isna()|s.date_unregistration.gt(27))]
    s=s.drop(columns=['_merge','date_registration','date_unregistration'])
    a=read('assessments')
    a=a[a.assessment_type.isin(['TMA','CMA']) & a.date.between(0,27)]
    due=a.groupby(C).size().rename('due')
    t=read('studentAssessment').merge(a,on='id_assessment',validate='m:1')
    t=t[t.date_submitted.le(27)&t.is_banked.eq(0)].copy()
    t['late']=t.date_submitted.gt(t.date)
    t['points']=t.score*t.weight
    t['known_weight']=t.weight.where(t.score.notna())
    marks=t.groupby(K).agg(submitted=('id_assessment','nunique'),late=('late','sum'),
        mean_mark=('score','mean'),points=('points','sum'),weights=('known_weight','sum'))
    marks['weighted_mark']=marks.points/marks.weights.where(marks.weights.gt(0))
    parts=[]
    for x in read('studentVle',chunksize=100000,usecols=K+['date','sum_click']):
        x=x[x.date.between(0,27)]
        if len(x): parts.append(x.groupby(K+['date']).sum_click.sum())
    if not parts: raise ValueError('No activity in observation window')
    daily=pd.concat(parts).groupby(level=[0,1,2,3]).sum().reset_index()
    daily['week']=daily.date//7+1
    weekly=daily.groupby(K+['week']).sum_click.sum().unstack(fill_value=0).reindex(columns=[1,2,3,4],fill_value=0)
    weekly.columns=['week1','week2','week3','week4']
    activity=daily.groupby(K).agg(clicks=('sum_click','sum'),active_days=('date','size'))
    d=s.join(due,on=C).join(marks,on=K).join(activity,on=K).join(weekly,on=K)
    for col in ['due','submitted','late','clicks','active_days',*weekly.columns]:
        d[col]=d[col].fillna(0).astype(int)
    d['submission_pct']=100*d.submitted/d.due.where(d.due.gt(0))
    d=d.drop(columns=['points','weights'])
    features=['num_of_prev_attempts','clicks','active_days',*weekly.columns]
    X=d[features]
    y=d.final_result.isin(['Fail','Withdrawn']).astype(int)
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=42).split(X,y,d.id_student))
    model=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',max_iter=1000))
    model.fit(X.iloc[train],y.iloc[train])
    pred=model.predict(X.iloc[test])
    metrics=dict(rows=len(d),test_rows=len(test),balanced_accuracy=round(float(balanced_accuracy_score(y.iloc[test],pred)),4),
        confusion_matrix=confusion_matrix(y.iloc[test],pred,labels=[0,1]).tolist(),features=features)
    d['support_score']=model.predict_proba(X)[:,1].round(4)
    d['split']='train'
    d.loc[d.index[test],'split']='test'
    return d,metrics

if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../data/processed')
    d,m=build(root)
    d.to_csv('features.csv',index=False)
    Path('metrics.json').write_text(json.dumps(m,indent=2))
    print(m)
    if '--postgres' in sys.argv:
        import os, psycopg
        from dotenv import load_dotenv
        load_dotenv('../.env')
        with psycopg.connect(**{k:os.environ['DB_'+v] for k,v in zip(['host','port','dbname','user','password'],['HOST','PORT','NAME','USER','PASSWORD'])}) as db:
            db.execute('CREATE TABLE IF NOT EXISTS twin28 (student bigint, module text, session_code text, snapshot jsonb NOT NULL, PRIMARY KEY(student,module,session_code))')
            with db.cursor() as cur:
                cur.executemany('INSERT INTO twin28 VALUES (%s,%s,%s,%s) ON CONFLICT(student,module,session_code) DO UPDATE SET snapshot=excluded.snapshot',
                    [(r[K[0]],r[K[1]],r[K[2]],json.dumps(r)) for r in json.loads(d.to_json(orient='records'))])
        print('Snapshot upsert complete')
