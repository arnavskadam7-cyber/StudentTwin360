"""StudentTwin360 supervisor. Install beside run_existing.py."""
from pathlib import Path
import os,sys,sqlite3,secrets,time,hmac,hashlib,re
from contextlib import closing
from getpass import getpass
from datetime import date
from fastapi import FastAPI,HTTPException,Header
from fastapi.responses import HTMLResponse
from pydantic import BaseModel,Field
from dotenv import dotenv_values
import httpx,uvicorn
root=Path(__file__).resolve().parent
folder=Path(os.environ['TWIN_DB']).parent if 'TWIN_DB' in os.environ else (root.parent if root.name.lower()=='twin360' else root)
dbfile=folder/'portal.db'
from database360 import cloud
if not cloud and not dbfile.is_file():sys.exit('Install beside twin.py and run the portal first.')
os.environ.update(TWIN_DB=str(dbfile),TWIN_ENV_PATH=str(folder.parent/'.env'),TWIN_MEDIA_PATH=str(folder/'course_media'))
from twin import monitor_rows,connect,derive
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
tokens={}
def setup():
    with closing(connect()) as c,c:
        c.executescript("""CREATE TABLE IF NOT EXISTS supervisor_login(id INTEGER PRIMARY KEY,salt BLOB,digest BLOB);
        CREATE TABLE IF NOT EXISTS supervisor_log(event INTEGER PRIMARY KEY,note TEXT,due TEXT,attendance REAL,average REAL,missing INTEGER);""")
        if '--reset' in sys.argv or not c.execute('select 1 from supervisor_login').fetchone():
            pw=getpass('Create local supervisor password (12-128 characters): ')
            if not 12<=len(pw)<=128 or pw!=getpass('Confirm: '):sys.exit('Password length or confirmation failed.')
            salt=secrets.token_bytes(16)
            c.execute('replace into supervisor_login values(1,?,?)',(salt,derive(pw,salt)))
@app.get('/')
def home():
    return HTMLResponse((root/'supervisor.html').read_text(encoding='utf8'))
class Login(BaseModel):
    password:str=Field(max_length=128)
@app.post('/login')
def login(x:Login):
    with closing(connect()) as c:
        salt,digest=c.execute('select salt,digest from supervisor_login where id=1').fetchone()
    if not hmac.compare_digest(derive(x.password,salt),digest):raise HTTPException(401,'Incorrect password')
    token=secrets.token_urlsafe(32)
    tokens[token]=time.time()+3600
    return token
def auth(key):
    if tokens.get(key,0)<=time.time():raise HTTPException(401,'Sign in again')
@app.post('/logout')
def logout(authorization:str=Header('')):
    tokens.pop(authorization,None)
@app.get('/rows')
def rows(authorization:str=Header('')):
    auth(authorization)
    with closing(connect()) as c:
        data=monitor_rows(c)
        for r in data:
            pair=(r['student'],r['course'])
            r['history']=[dict(x) for x in c.execute("""select updated,staff,status,note,due,attendance,average,missing from twin_support s left join supervisor_log l on l.event=s.id where student=? and course=? order by s.id desc""",pair)]
            r['practice']=[dict(x) for x in c.execute('select score,total from practice360 where student=? and course=? order by id desc limit 2',pair)]
        return data
class Case(BaseModel):
    student:str
    course:str
    status:str=''
    due:date|None=None
    note:str=Field(default='',max_length=800)
    ai:bool=False
@app.post('/review')
def review(x:Case,authorization:str=Header('')):
    auth(authorization)
    with closing(connect()) as c,c:
        pair=(x.student,x.course)
        r=next((v for v in monitor_rows(c) if (v['student'],v['course'])==pair),None)
        if not r:raise HTTPException(404,'Unknown enrolment')
        if x.status:
            if x.status not in ('Open','Contacted','Follow-up booked','Closed') or not x.note.strip() or (x.status=='Follow-up booked' and not x.due):
                raise HTTPException(422,'Add a note and a date for a booked follow-up.')
            eid=c.execute("insert into twin_support(student,course,status,staff) values(?,?,?,'supervisor')",(*pair,x.status)).lastrowid
            c.execute('insert into supervisor_log values(?,?,?,?,?,?)',(eid,x.note.strip(),str(x.due) if x.due else None,r['attendance'],r['average'],r['missing']))
            return 'Saved'
        steps=[r['reasons'],r['next_step']]
        if r['pending']:steps.append('Ask faculty to review pending submissions.')
        p=c.execute('select score,total from practice360 where student=? and course=? order by id desc limit 1',pair).fetchone()
        if p and p[1] and p[0]/p[1]<.6:steps.append('Offer a short practice quiz and review mistakes.')
        if c.execute('select 1 from twin_plan where student=? and course=? and done=0',pair).fetchone():steps.append('Check progress on the unfinished study plan.')
    result='Local review\n'+'\n'.join(steps)
    if not x.ai:return result
    cfg=dotenv_values(os.environ['TWIN_ENV_PATH'])
    key=os.getenv('GEMINI_API_KEY') or cfg.get('GEMINI_API_KEY')
    if not key:return result+'\nGemini unavailable. No API key configured.'
    model=cfg.get('GEMINI_MODEL') or 'gemini-3.1-flash-lite'
    if not re.fullmatch('[a-zA-Z0-9._-]+',model):return result+'\nCheck model name.'
    try:
        prompt='Draft a supportive two-sentence check-in and one measurable next step for a mentor. Use only these observations. No grading, diagnosis or final decisions. '+' '.join(steps)
        res=httpx.post('https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',headers={'x-goog-api-key':key},json={'contents':[{'parts':[{'text':prompt}]}]},timeout=20)
        res.raise_for_status()
        return result+'\n\nGemini draft for human review\n'+res.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception:return result+'\nGemini unavailable. Local recommendations retained.'
if __name__=='__main__':
    setup()
    uvicorn.run(app,host='127.0.0.1',port=8791)
