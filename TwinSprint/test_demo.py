import os,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    os.environ['TWIN_DB']=tmp+'/test.db'
    from app import app,accounts
    from fastapi.testclient import TestClient
    c=TestClient(app)
    def call(u,a,**kw):
        tok=c.post('/login',json=dict(user=u,password=accounts[u])).json()['token']
        res=c.post('/api/'+a,headers={'Authorization':'Bearer '+tok},json=kw)
        if res.status_code!=200: return res.status_code
        return res.json()
    assert call('admin','notice',body='Retake Friday',kt=True)=={}
    assert not call('1001','view')['notes']
    assert 'Friday' in call('1002','ask',body='retake')['reply']
    assert call('faculty','task',body='Define key',rubric='unique,key')=={}
    assert call('1002','submit',body='unique key',item=1)=={}
    assert call('faculty','view')['answers'][0]['suggestion']==10
    assert call('1002','approve',item=1,grade=9)==403
    assert call('faculty','approve',item=1,grade=7)=={}
    assert call('1002','view')['answers'][0]['grade']==7
    assert not call('1001','view')['answers']
    print('Portal API passed')
    from build import build,K
    import pandas as pd
    def save(name,data):pd.DataFrame(data).to_csv(Path(tmp)/(name+'_cleaned.csv'),index=False)
    ids=list(range(40))
    common=dict(id_student=ids,code_module='AAA',code_presentation='2013B')
    save('studentInfo',dict(**common,num_of_prev_attempts=0,final_result=['Pass','Fail']*20))
    save('studentRegistration',dict(**common,date_registration=-1,date_unregistration=None))
    save('assessments',dict(id_assessment=[1],assessment_type='TMA',code_module='AAA',code_presentation='2013B',date=10,weight=30))
    save('studentAssessment',dict(id_student=ids,id_assessment=1,date_submitted=12,is_banked=0,score=80))
    save('studentVle',dict(**{k:v for k,v in common.items() if k!='id_student'},id_student=[0]*100002,date=[1]*100001+[28],sum_click=2))
    d,m=build(Path(tmp))
    assert d.iloc[0].active_days==1 and d.iloc[0].clicks==200002
    assert d.iloc[0].weighted_mark==80 and d.iloc[0].late==1
    assert len(d)==40
    print('Feature pipeline passed')
