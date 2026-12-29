import csv,sqlite3,secrets,jwt,json,time,os,re
from pathlib import Path
from contextlib import closing
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer

base=Path(__file__).resolve().parent
app=FastAPI()
secret=secrets.token_hex(32)
accounts={name:secrets.token_urlsafe(7) for name in ['faculty','admin','1001','1002','1003']}
dbfile=os.getenv('TWIN_DB',str(base/'portal.db'))
from database360 import connect,cloud
with closing(connect()) as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS roster(student_id text,course text,attendance int,kt int,submitted int,total int,primary key(student_id,course));
    CREATE TABLE IF NOT EXISTS tasks(id integer primary key,course text,title text,rubric text);
    CREATE TABLE IF NOT EXISTS answers(id integer primary key,task int,student text,body text,suggestion int,grade int,unique(task,student));
    CREATE TABLE IF NOT EXISTS notices(id integer primary key,course text,body text,kt int);
    """)
    def sample(name):
        if cloud and os.getenv("TWIN_SEED_DEMO")!="yes":return []
        with (base/'sample'/name).open() as f:return list(csv.DictReader(f))
    teams={(r['student_id'],r['course_code']):(r['submitted'],r['total']) for r in sample('teams.csv')}
    for r in sample('erp.csv'):
        key=(r['student_id'],r['course_code'])
        db.execute('insert or ignore into roster values(?,?,?,?,?,?)',(*key,r['attendance_pct'],r['active_kt'],*teams.get(key,(None,None))))
    db.commit()

class Input(BaseModel):
    user:str=''
    password:str=''
    course:str='DBMS'
    body:str=Field('',max_length=15000)
    rubric:str=Field('',max_length=500)
    item:int=0
    grade:int=Field(0,ge=0,le=10)
    kt:bool=False

@app.get('/')
def home():return FileResponse(base/'index.html')
@app.post('/login')
def login(x:Input):
    if x.user not in accounts or not secrets.compare_digest(accounts[x.user].encode(),x.password.encode()):raise HTTPException(401,'Check terminal credentials')
    return {'token':jwt.encode({'sub':x.user,'exp':int(time.time())+3600},secret,algorithm='HS256')}

@app.post('/api/{action}')
def api(action:str,x:Input,authorization:str=Header('')):
    try:u=jwt.decode(authorization.removeprefix('Bearer '),secret,algorithms=['HS256'])['sub']
    except jwt.InvalidTokenError:raise HTTPException(401,'Sign in again')
    staff=u in ('faculty','admin')
    with closing(connect()) as db,db:
        def rows(sql,*args):return [dict(r) for r in db.execute(sql,args)]
        roster=rows('select * from roster') if staff else rows('select * from roster where student_id=?',u)
        courses={r['course'] for r in roster}
        tasks=[t for t in rows('select * from tasks order by id desc') if t['course'] in courses]
        notes=[n for n in rows('select * from notices order by id desc') if staff or any(r['course']==n['course'] and r['kt']>=n['kt'] for r in roster)]
        if action=='view':
            if not staff:
                for t in tasks:t.pop('rubric')
            answers=rows('select * from answers') if u=='faculty' else rows('select task,grade,body from answers where student=?',u)
            metrics=base/'metrics.json'
            return dict(user=u,roster=roster,tasks=tasks,notes=notes,answers=answers,metrics=json.loads(metrics.read_text()) if staff and metrics.exists() else None)
        if action=='approve' and u!='faculty':raise HTTPException(403,'Faculty only')
        if action=='approve' and u=='faculty':
            if db.execute('update answers set grade=? where id=? and grade is null',(x.grade,x.item)).rowcount!=1:raise HTTPException(409,'Already graded or missing')
            return {}
        if not x.body.strip() or x.course not in courses:raise HTTPException(400,'Enter text and select an accessible course')
        if action=='notice' and u=='admin':
            db.execute('insert into notices(course,body,kt) values(?,?,?)',(x.course,x.body,int(x.kt)))
        elif action=='task' and u=='faculty' and any(k.strip() for k in x.rubric.split(',')):
            db.execute('insert into tasks(course,title,rubric) values(?,?,?)',(x.course,x.body,x.rubric))
        elif action=='submit' and not staff:
            task=next((t for t in tasks if t['id']==x.item),None)
            if not task:raise HTTPException(403,'Unavailable task')
            terms={k.strip().lower() for k in task['rubric'].split(',') if k.strip()}
            score=round(10*sum(bool(re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',x.body.lower())) for k in terms)/len(terms))
            if not db.execute('insert or ignore into answers(task,student,body,suggestion) values(?,?,?,?)',(x.item,u,x.body,score)).rowcount:raise HTTPException(409,'Already submitted')
        elif action=='ask':
            docs=[n['course']+' notice #'+str(n['id'])+' • '+n['body'] for n in notes]+[t['course']+' assignment #'+str(t['id'])+' • '+t['title'] for t in tasks]
            if not docs:return {'reply':'No published materials yet.'}
            v=TfidfVectorizer(token_pattern=r'(?u)\b\w+\b').fit_transform(docs+[x.body])
            scores=(v[:-1]@v[-1].T).toarray().ravel()
            return {'reply':docs[scores.argmax()] if scores.max()>0 else 'No matching material.'}
        else:raise HTTPException(403,'Check role and required fields')
        return {}

if __name__=='__main__':
    import uvicorn
    print('Temporary demo logins (reset on restart)')
    for user,pw in accounts.items():print(user,pw)
    uvicorn.run(app,host='127.0.0.1',port=8765)
