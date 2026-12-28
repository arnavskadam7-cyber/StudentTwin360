"""End-to-end local tests using a throwaway DB and synthetic records."""
import os,sys,tempfile,secrets,subprocess
from pathlib import Path
from contextlib import closing
from fastapi.testclient import TestClient
tmp=tempfile.TemporaryDirectory()
os.environ['TWIN_DB']=str(Path(tmp.name)/'test.db')
import twin as t
import sync_academics as sync
pw=secrets.token_urlsafe(18)
with closing(t.connect()) as db,db:
    t.setpw(db,'admin',pw)
c=TestClient(t.app)
def post(path,auth=None,code=200,**kwargs):
    r=c.post(path,headers=auth or {},json=kwargs)
    assert r.status_code==code,(path,r.status_code,r.text[:130])
    return r.json()
def auth(user):
    return dict(Authorization='Bearer '+post('/login',user=user,password=pw)['token'])
def profile(h):
    return c.get('/twin/profile',headers=h).json()
assert 'saved portal account' in c.get('/').text
admin=auth('admin')
for uid in ['1001','1002','1003','faculty']:
    post('/twin/password',admin,user=uid,password=pw)
a,b,d,f=map(auth,['1001','1002','1003','faculty'])
student=dict(uid='1004',name='Student D',course='DBMS',semester=8,attendance=81,kt=False)
post('/twin/enrol',a,403,**student)
post('/twin/enrol',admin,**student)
post('/twin/password',admin,user='1004',password=pw)
assert profile(auth('1004'))['semester']==8
post('/twin/password',admin,user='1004',password=secrets.token_urlsafe(16))
post('/login',None,401,user='1004',password=pw)
assert c.get('/twin/users',headers=a).status_code==403
print('PASS | activation, enrolment, reset and account permissions')
for course,maximum,grade,who in [('DBMS',10,7,a),('CN',15,0,d)]:
    i=post('/api/task',f,course=course,body='Explain a concept.',maximum=maximum,criteria=[dict(label='Accuracy',points=maximum)])['item']
    task=next(y for y in post('/api/view',who)['tasks'] if y['id']==i)
    pdf=(Path(__file__).parent/'sample/Database_notes.pdf').read_bytes()
    text=c.post('/twin/pdf',headers=who,content=pdf).json()['pages']
    assert 'Normalization' in text[1]
    params=dict(course=course,body='\n'.join(text),item=i,version=task['version'])
    post('/api/submit',who,**params)
    post('/api/submit',who,409,**params)
    ans=next(y for y in post('/api/view',f)['answers'] if y['task']==i)
    assert ans['grade'] is None
    post('/api/approve',who,403,item=ans['id'],grade=grade,feedback='test')
    post('/api/approve',f,422,item=ans['id'],grade=maximum+1,feedback='test')
    post('/api/approve',f,item=ans['id'],grade=grade,feedback='Review examples.')
    visible=post('/api/view',who)['answers'][0]
    assert visible['grade']==grade and visible['feedback']=='Review examples.'
assert c.post('/twin/pdf',headers=a,content=b'bad').status_code==422
assert not post('/api/view',b)['answers']
assert c.get('/faculty/marks.csv',headers=a).status_code==403
assert 'Student D' in c.get('/faculty/marks.csv',headers=f).text
print('PASS | two subjects, typed PDF, duplicate prevention, approval limits, approved zero, feedback and CSV')
for score in [2,4]:post('/campus/attempt',a,score=score,total=5,topic='Keys',course='DBMS')
assert [r['score'] for r in profile(a)['practice']]==[4,2] and not profile(b)['practice']
plan=dict(activity='Review keys',course='DBMS',minutes=20,due='2027-01-01',remind=True)
post('/twin/plan',a,**plan)
pid=profile(a)['plan'][0]['id']
post('/twin/plan',b,403,id=pid,done=True,**plan)
post('/twin/plan',a,id=pid,done=True,**plan)
assert profile(a)['plan'][0]['done'] and not profile(b)['plan']
print('PASS | practice history, editable plan and owner isolation')
e=dict(course='DBMS',semester=0,kt=True,title='Resit',kind='Exam',due='2027-01-01T09:00',source='Exam room A',page=1)
for room in ['A','A','B']:
    e['source']='Exam room '+room
    p=post('/twin/events',admin,**e)
    assert p['people']==['1002']
    post('/twin/events',admin,preview=p['preview'],**e)
assert len(profile(admin)['events'])==2
assert not profile(a)['events'] and not profile(d)['events']
updates=profile(b)['events']
assert len(updates)==1 and updates[0]['version']==2
assert 'version 2' in post('/api/ask',b,body='When is the resit exam?')['reply']
assert 'version 2' not in post('/api/ask',a,body='When is the resit exam?')['reply']
assert '7/10' in post('/api/ask',a,body='my marks')['reply']
post('/api/ask',a,403,body='marks for 1002')
post('/twin/cancel/'+str(updates[0]['id']),admin)
assert not profile(b)['events']
print('PASS | targeted KT delivery, duplicate prevention, correction and cancellation')
data=sync.read(Path(os.environ['TWIN_DB']))
assert len(data['students'])==4 and [r[-1] for r in data['answers']]==[7,0] and len(data['published_feedback'])==2
subprocess.run([sys.executable,'-c',"""import twin,sys
from contextlib import closing
with closing(twin.connect()) as db:
 assert db.execute('select count(*) from answers where grade is not null').fetchone()[0]==2
 assert db.execute('select count(*) from twin_plan where done=1').fetchone()[0]==1
 assert twin.login(twin.Login(user='admin',password=sys.stdin.read()))['token']"""],cwd=Path(__file__).parent,input=pw,text=True,check=True)
print('PASS | restart persistence and sync input validation (local only)')
