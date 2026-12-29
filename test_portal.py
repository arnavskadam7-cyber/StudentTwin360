import os,secrets,sys,re,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'hosted_demo'))
os.environ.update(TWIN_BACKEND='test-sqlite',OWNER_PASSWORD=secrets.token_hex(15),STUDENT_PASSWORD=secrets.token_hex(15))
import hosted,media360,database360
from fastapi.testclient import TestClient
with TestClient(hosted.app) as c:
 def call(path,u='',obj=None,status=200,raw=None):
    opts={'headers':auth[u] if u else {}}
    if raw is not None:opts['content']=raw
    if obj is not None:opts['json']=obj
    r=c.request('POST' if obj is not None or raw else 'GET',path,**opts)
    assert r.status_code==status,(path,r.status_code,r.text[:175])
    return r.json() if 'application/json' in r.headers.get('content-type','') else r.content
 auth={}
 html=call('/').decode()
 assert 'Records:records360' in html and 'upload360(' in html
 if __import__('shutil').which('node'):
    for code in re.findall(r'<script>(.*?)</script>',html,re.S):subprocess.run(['node','--check'],input=code.encode(),check=True)
 for uid in ['faculty','1001','admin']:
    pw=os.environ['STUDENT_PASSWORD' if uid=='1001' else 'OWNER_PASSWORD']
    auth[uid]={'Authorization':'Bearer '+call('/login',obj=dict(user=uid,password=pw))['token']}
 f,s='faculty','1001'
 call('/twin/records',status=401)
 call('/twin/history',s,dict(question='Test',answer='Private'))
 assert not call('/twin/history',f) and call('/twin/history',s)[0]['answer']=='Private'
 call('/twin/history/clear',s,{})
 assert not call('/twin/history',s)
 ex=dict(student=s,course='DBMS',exam='Midterm',marks=0,maximum=40)
 call('/twin/exams',s,ex,403)
 call('/twin/exams',f,dict(ex,marks=50),422)
 call('/twin/exams',f,ex)
 call('/twin/exams',f,dict(ex,marks=21))
 call('/twin/exams',f,dict(ex,student='1002'))
 rows=call('/twin/records',s)['exams']
 assert len(rows)==1 and rows[0]['marks']==21
 task=call('/api/task',f,dict(course='DBMS',body='Define key',maximum=10,criteria=[dict(label='Definition',points=10)]))['item']
 version=call('/api/view',s,{})['tasks'][0]['version']
 call('/api/submit',s,dict(item=task,course='DBMS',body='A unique identifier',version=version))
 aid=call('/api/view',f,{})['answers'][0]['id']
 call('/api/approve',f,dict(item=aid,grade=9,feedback='Good'))
 assert call('/api/view',s,{})['answers'][0]['grade']==9
 call('/twin/monitor',f)
 mid=call('/campus/new',f,dict(title='SQL',course='DBMS',starts='2027-01-01T12:30'))['id']
 room=f'/twin/room/{mid}'
 call(room,s,dict(action='join'),409)
 host=call(room,f,dict(action='join'))['key']
 for who in [s,f]:
    k=call(room,s,dict(action='join'))['key']
    for i in range(28):call(room,s,dict(action='poll',key=k))
    call(room,who,dict(action='leave',key=host if who==f else k))
 visits=call('/twin/records',s)['visits']
 assert len(visits)==2 and {r['reason'] for r in visits}=={'left','ended'}
 k=secrets.token_hex(16)
 blob=bytes.fromhex('1a45dfa3')+b'abc'
 url=f'/twin/part/{mid}/{k}/'
 call(url+'0?consent=true',s,status=403,raw=blob)
 call(url+'0',f,status=403,raw=blob)
 for i,b in [(0,blob),(0,blob),(1,b'xyz')]:call(url+str(i)+'?consent=true',f,raw=b)
 seal=dict(recording=k,count=2)
 call(f'/twin/seal/{mid}',f,dict(seal,count=3),409)
 call(f'/twin/seal/{mid}',f,seal)
 call(f'/campus/video/{mid}',s,status=404)
 call(f'/twin/transcript/{mid}',f,{},403)
 media360.caption=lambda parts:'test caption'
 call(f'/twin/transcript/{mid}?consent=true',f,{})
 assert call('/campus/list',f)[0]['transcript']=='test caption'
 assert call('/campus/list',s)[0]['transcript']==''
 call(f'/campus/caption/{mid}',f,dict(text='Hello',publish=True))
 assert call(f'/campus/video/{mid}',s)==blob+b'xyz'
 assert call('/campus/list',s)[0]['transcript']=='Hello'
 print('PASS: login, JS, marks, enrolment scope, grading, attendance, media, permissions, simulated transcript, playback')
