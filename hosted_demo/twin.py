"""StudentTwin360 local capstone build. Run beside faculty_marks.py."""
import os,sys,sqlite3,hashlib,secrets,hmac,time,json,re,subprocess
from datetime import date,timedelta
from pathlib import Path
from contextlib import closing
from getpass import getpass
from fastapi import FastAPI,HTTPException,Header,Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel,Field
import jwt,uvicorn

ROOT=Path(__file__).resolve().parent
os.environ.setdefault("TWIN_ENV_PATH",str(ROOT/".env"))
source=Path(os.getenv('TWIN_DB',ROOT/'portal.db')).resolve()
if __name__=='__main__' and source.is_file():
    folder=source.parent/'private_backups'
    folder.mkdir(exist_ok=True)
    (folder/'.gitignore').write_text('*\n')
    backup=folder/f'before-twin-{time.time_ns()}.db'
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as s,closing(sqlite3.connect(backup)) as d:
        s.backup(d)
        if d.execute('pragma quick_check').fetchone()[0]!='ok':raise SystemExit('Check database backup.')
    print('Local backup:',backup)

import faculty_marks as base
from app import connect,secret,accounts
from starlette.concurrency import run_in_threadpool
accounts.clear()
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
with closing(connect()) as db,db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS twin_users(uid TEXT PRIMARY KEY,name TEXT,semester INTEGER,salt BLOB,digest BLOB,rev INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS twin_plan(id INTEGER PRIMARY KEY,student TEXT,course TEXT,activity TEXT,due TEXT,minutes INTEGER,done INTEGER DEFAULT 0,remind INTEGER);
    CREATE TABLE IF NOT EXISTS twin_events(id INTEGER PRIMARY KEY,course TEXT,semester INTEGER,kt INTEGER,kind TEXT,title TEXT,due TEXT,source TEXT,page INTEGER,version INTEGER,active INTEGER,UNIQUE(course,semester,kind,title,version));
    CREATE TABLE IF NOT EXISTS twin_delivery(event INTEGER,student TEXT,PRIMARY KEY(event,student));
    """)
    for uid in ['admin','faculty','1001']+[r[0] for r in db.execute('select distinct student_id from roster')]:
        db.execute("insert or ignore into twin_users(uid,name,semester) values(?,?,?)",(uid,uid,0))

def require(ok,message='Access denied',code=403):
    if not ok:raise HTTPException(code,message)
def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,maxmem=67108864)
def setpw(db,uid,pw):
    require(12<=len(pw)<=128,'Use 12 to 128 characters.',422)
    salt=secrets.token_bytes(16)
    require(db.execute('update twin_users set salt=?,digest=?,rev=rev+1 where uid=?',(salt,derive(pw,salt),uid)).rowcount,'Unknown account.',404)
def setup():
    with closing(connect()) as db,db:
        if db.execute("select digest from twin_users where uid='admin'").fetchone()[0] is None or '--reset-admin' in sys.argv:
            while True:
                pw=getpass('Choose a private admin password (12-128 characters): ')
                if 12<=len(pw)<=128 and pw==getpass('Confirm password: '):break
                print('Passwords must match and have 12-128 characters.')
            setpw(db,'admin',pw)
            print('Sign in as admin. Open Accounts to set faculty and student passwords.')
class Login(BaseModel):
    user:str=Field(max_length=64)
    password:str=Field(max_length=128)
@app.post('/login')
def login(x:Login):
    with closing(connect()) as db:
        r=db.execute('select * from twin_users where uid=?',(x.user,)).fetchone()
    ok=hmac.compare_digest(derive(x.password,r['salt'] if r and r['salt'] else bytes(16)),r['digest'] if r and r['digest'] else bytes(64))
    require(ok,'Check user ID and password or ask the admin to activate your account.',401)
    return {'token':jwt.encode(dict(sub=x.user,rev=r['rev'],exp=int(time.time())+7200),secret,algorithm='HS256')}

@app.middleware('http')
async def guard(req,call_next):
    if req.url.path not in ('/','/login','/favicon.ico'):
        try:
            claims=jwt.decode(req.headers.get('authorization','').removeprefix('Bearer '),secret,algorithms=['HS256'],options={'require':['sub','rev','exp']})
            def current():
                with closing(connect()) as db:
                    return bool(db.execute('select 1 from twin_users where uid=? and rev=?',(claims['sub'],claims['rev'])).fetchone())
            if not await run_in_threadpool(current):raise ValueError()
            req.state.uid=claims['sub']
        except (jwt.InvalidTokenError,ValueError):return JSONResponse({'detail':'Sign in again.'},401)
    res=await call_next(req)
    res.headers['Cache-Control']='no-store'
    return res

@app.get('/twin/users')
def users(request:Request):
    require(request.state.uid=='admin')
    with closing(connect()) as db:
        return [dict(r) for r in db.execute("select uid,name,semester,digest is not null as ready from twin_users order by uid")]

class Enrollment(BaseModel):
    uid:str=Field(pattern='^[0-9]{3,16}$')
    name:str=Field(min_length=1,max_length=60)
    course:str=Field(pattern='^[A-Za-z0-9][A-Za-z0-9 ._-]{0,48}$')
    semester:int=Field(ge=1,le=12)
    attendance:int=Field(ge=0,le=100)
    kt:bool
@app.post('/twin/enrol')
def enrol(x:Enrollment,request:Request):
    require(request.state.uid=='admin')
    require(x.name.strip() and x.course.strip()==x.course,'Check name and course.',422)
    with closing(connect()) as db,db:
        db.execute('insert into twin_users(uid,name,semester) values(?,?,?) on conflict(uid) do update set name=excluded.name,semester=excluded.semester',(x.uid,x.name.strip(),x.semester))
        db.execute('insert into roster values(?,?,?,?,0,0) on conflict(student_id,course) do update set attendance=excluded.attendance,kt=excluded.kt',(x.uid,x.course,x.attendance,int(x.kt)))
    return {'ok':True}
@app.post('/twin/password')
def change(x:Login,request:Request):
    require(request.state.uid=='admin' or request.state.uid==x.user)
    with closing(connect()) as db,db:setpw(db,x.user,x.password)
    return {'ok':True}

class Plan(BaseModel):
    id:int=0
    activity:str=Field(min_length=1,max_length=240)
    course:str
    due:date
    minutes:int=Field(ge=5,le=240)
    remind:bool=False
    done:bool=False
@app.post('/twin/plan')
def save_plan(x:Plan,request:Request):
    who=request.state.uid
    with closing(connect()) as db,db:
        require(db.execute('select 1 from roster where student_id=? and course=?',(who,x.course)).fetchone())
        args=(x.course,x.activity.strip(),x.due.isoformat(),x.minutes,int(x.remind),int(x.done),who)
        if x.id:require(db.execute('update twin_plan set course=?,activity=?,due=?,minutes=?,remind=?,done=? where student=? and id=?',args+(x.id,)).rowcount)
        else:db.execute('insert into twin_plan(course,activity,due,minutes,remind,done,student) values(?,?,?,?,?,?,?)',args)
    return {'ok':True}

class Event(BaseModel):
    course:str
    semester:int=Field(ge=0,le=12)
    kt:bool=False
    kind:str=Field(pattern='^(Exam|Syllabus|Assignment|Circular)$')
    title:str=Field(min_length=1,max_length=150)
    due:str
    source:str=Field(min_length=1,max_length=15000)
    page:int=Field(ge=1,le=150)
    preview:str=''
@app.post('/twin/events')
def publish(x:Event,request:Request):
    from datetime import datetime
    require(request.state.uid=='admin')
    try:datetime.strptime(x.due,'%Y-%m-%dT%H:%M')
    except ValueError:raise HTTPException(422,'Select a date and time.')
    require(x.title.strip() and x.source.strip(),'Review the schedule and source first.',422)
    with closing(connect()) as db,db:
        db.execute('BEGIN IMMEDIATE')
        people=[r[0] for r in db.execute('select uid from twin_users join roster on uid=student_id where course=? and (?=0 or semester=?) and kt>=? order by uid',(x.course,x.semester,x.semester,int(x.kt)))]
        key=(x.course,x.semester,x.kind,x.title.strip())
        old=db.execute('select * from twin_events where course=? and semester=? and kind=? and title=? order by version desc limit 1',key).fetchone()
        v=old['version'] if old else 0
        stamp=hashlib.sha256(json.dumps([x.model_dump(exclude={'preview'}),people,v,old['active'] if old else None]).encode()).hexdigest()
        if not x.preview:return dict(preview=stamp,people=people)
        require(stamp==x.preview and people,'Audience or details changed, or no eligible students. Preview again.',409)
        if old and old['active']:
            if (old['due'],old['source'],old['page'],old['kt'])==(x.due,x.source,x.page,x.kt):return {'status':'Already published'}
            db.execute('update twin_events set active=0 where id=?',(old['id'],))
        eid=db.execute('insert into twin_events(course,semester,kind,title,kt,due,source,page,version,active) values(?,?,?,?,?,?,?,?,?,1)',key+(x.kt,x.due,x.source,x.page,v+1)).lastrowid
        db.executemany('insert into twin_delivery values(?,?)',[(eid,i) for i in people])
        return {'status':f'Published version {v+1} to {len(people)} students'}
@app.post('/twin/cancel/{eid}')
def cancel(eid:int,request:Request):
    require(request.state.uid=='admin')
    with closing(connect()) as db,db:db.execute('update twin_events set active=0 where id=?',(eid,))
    return {}

@app.get('/twin/profile')
def profile(request:Request):
    who=request.state.uid
    with closing(connect()) as db:
        def rows(q,*args):return [dict(r) for r in db.execute(q,args)]
        info=rows('select uid,name,semester from twin_users where uid=?',who)[0]
        if who=='admin':
            info['events']=rows('select e.*,group_concat(d.student) audience from twin_events e join twin_delivery d on e.id=d.event group by e.id order by e.id desc')
        elif who=='faculty':
            info['events']=rows('select * from twin_events where active=1 order by due')
        else:
            info['events']=rows('select e.* from twin_events e join twin_delivery d on e.id=d.event join roster r on r.course=e.course and r.student_id=d.student where e.active=1 and d.student=? and r.kt>=e.kt and (e.semester=0 or e.semester=?) order by e.due',who,info['semester'])
        info['plan']=rows('select * from twin_plan where student=? order by done,due,id',who)
        info['practice']=rows('select * from practice360 where student=? order by id desc',who)
        if who in ('admin','faculty'):
            info['profiles']=rows('select uid,name,semester from twin_users where uid in (select student_id from roster)')
        return info

@app.post('/twin/pdf')
async def extract(request:Request):
    raw=bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>5*1024**2:raise HTTPException(413,'Use a PDF under 5 MB.')
        raw.extend(part)
    require(raw.startswith(b'%PDF-'),'Choose a PDF.',422)
    try:
        p=await run_in_threadpool(subprocess.run,[sys.executable,base.__file__,'--extract'],input=bytes(raw),capture_output=True,timeout=20)
    except subprocess.TimeoutExpired:raise HTTPException(422,'Extraction timed out.')
    require(not p.returncode,'Unreadable or encrypted PDF. Review manually and enter the text.',422)
    pages=json.loads(p.stdout)
    require(len('\n'.join(pages))<=15000,'Too long. Select a shorter PDF.',422)
    return {'pages':pages}

class Lookup(BaseModel):
    body:str=Field(max_length=300)
    course:str=''
@app.post('/api/ask')
def lookup(x:Lookup,request:Request,authorization:str=Header('')):
    who=request.state.uid
    q=x.body.lower()
    if who not in ('faculty','admin') and re.search(r'\b(grade|grades|mark|marks|attendance|kt|kts|feedback|result|results)\b',q):
        if any(i!=who for i in re.findall(r'\b[0-9]{3,16}\b',q)):
            raise HTTPException(403,'You can only view your own records.')
        data=base.portal.view(authorization)
        courses=[r['course'] for r in data['roster'] if re.search(r'\b'+re.escape(r['course'].lower())+r'\b',q)]
        result=[]
        for r in data['roster']:
            code=r['course']
            if courses and code not in courses:continue
            result.append(f"{code}: {r['attendance']}% attendance, KT "+('active' if r['kt'] else 'clear'))
            if re.search(r'grade|mark|feedback|result',q):
                for task in data['tasks']:
                    if task['course']!=code:continue
                    ans=next((row for row in data['answers'] if row['task']==task['id']),None)
                    label='Not submitted' if not ans else 'Pending' if ans['grade'] is None else f"{ans['grade']}/{task['maximum']} "+(ans.get('feedback') or '')
                    result.append(f"Task {task['id']}: {label}")
        return {'reply':'\n'.join(result) or 'No records yet.'}
    with closing(connect()) as db:
        events=profile(request)['events']
        words=set(re.findall(r'[a-z0-9]+',q))-set('when is the my of a what in and for on to time date'.split())
        def weight(e):
            return len(words.intersection(re.findall(r'[a-z0-9]+',' '.join((e['course'],e['kind'],e['title'])).lower())))
        hits=[e for e in events if e['active'] and weight(e)]
        if hits:
            return {'reply':'\n'.join(f"{e['course']} · {e['title']} · {e['due']} IST · version {e['version']}, page {e['page']}" for e in sorted(hits,key=weight,reverse=True)[:4])}
    from app import api,Input
    with closing(connect()) as db:
        available=base.allowed(db,who)
    return api('ask',Input(body=x.body,course=x.course or next(iter(available),'')),authorization)

with closing(connect()) as db,db:
    db.execute("""CREATE TABLE IF NOT EXISTS twin_support(
        id INTEGER PRIMARY KEY,student TEXT,course TEXT,status TEXT,staff TEXT,
        updated TEXT DEFAULT CURRENT_TIMESTAMP)""")

def monitor_rows(db):
    query="""SELECT r.student_id student,u.name,r.course,r.attendance,r.kt,
        count(a.grade) graded,avg(100.0*a.grade/coalesce(m.maximum,10)) average,
        count(t.id)-count(a.id) missing,count(a.id)-count(a.grade) pending,
        s.status,s.updated,s.staff
        FROM roster r LEFT JOIN twin_users u ON u.uid=r.student_id
        LEFT JOIN tasks t ON t.course=r.course
        LEFT JOIN task_marking m ON m.task=t.id
        LEFT JOIN answers a ON a.task=t.id AND a.student=r.student_id
        LEFT JOIN twin_support s ON s.id=(SELECT max(id) FROM twin_support
            WHERE student=r.student_id AND course=r.course)
        GROUP BY r.student_id,r.course ORDER BY r.course,r.student_id"""
    result=[]
    for row in db.execute(query):
        d=dict(row)
        reasons=[]
        actions=[]
        if d['attendance'] is not None and d['attendance']<75:
            reasons.append('Attendance below 75%')
            actions.append('Discuss attendance barriers')
        if d['kt']:
            reasons.append('Active KT')
            actions.append('Check the resit schedule and offer revision help')
        if d['average'] is not None:
            if d['average']<40:
                reasons.append('Approved average below 40%')
                actions.append('Review graded work together')
            d['average']=round(d['average'],2)
        if d['missing']:actions.append('Confirm submission dates')
        if not d['graded']:actions.append('Check again after grading')
        d.update(priority=['Low','Medium','High'][min(len(reasons),2)],
                 reasons=' / '.join(reasons) or 'No current flags',
                 next_step='. '.join(actions) or 'Continue routine review')
        result.append(d)
    return sorted(result,key=lambda d:['High','Medium','Low'].index(d['priority']))

@app.get('/twin/monitor')
def monitor(request:Request):
    require(request.state.uid in ('admin','faculty'))
    with closing(connect()) as db:return monitor_rows(db)

class FollowStatus(BaseModel):
    student:str
    course:str
    status:str

@app.post('/twin/support')
def support(request:Request,x:FollowStatus):
    require(request.state.uid in ('admin','faculty'))
    require(x.status in ('Open','Contacted','Follow-up booked','Closed'),'Invalid status',422)
    with closing(connect()) as db,db:
        require(db.execute('select 1 from roster where student_id=? and course=?',(x.student,x.course)).fetchone(),'Unknown enrolment',404)
        db.execute('insert into twin_support(student,course,status,staff) values(?,?,?,?)',(x.student,x.course,x.status,request.state.uid))
    return {'ok':True}

from media360 import install_media
install_media(app)
from records360 import install_records
install_records(app)
from classroom import install
install(app,connect,base.check_session)

def pages():
    page=base.portal.PAGE
    def patch(old,new):
        nonlocal page
        if old not in page:raise RuntimeError('Portal version mismatch: '+old[:28])
        page=page.replace(old,new,1)
    patch('temporary demo account','saved portal account')
    patch('Search notices and assignments','Search notices or ask about my records')
    patch('Closest match','Portal search')
    patch('Temporary password' ,'Account password')
    patch('Demo account','Portal account')
    patch("menu=['Overview'","profile360=await api('/twin/profile'); menu=['Overview'")
    patch("'Meetings',...(student?","'Meetings',...(student?['Progress']:[]),admin?'Accounts':'Profile',...(student?")
    patch('Risk:risk','Progress:progress360,Accounts:account360,Profile:account360,Risk:risk')
    patch("const paths={","const paths={Progress:'M3 20V4 M3 20H21 M6 14l5-6 4 3 6-8',Accounts:'M3 20a9 8 0 0 1 18 0 M8 6a4 4 0 1 1 8 0a4 4 0 1 1-8 0',Profile:'M3 20a9 8 0 0 1 18 0 M8 6a4 4 0 1 1 8 0a4 4 0 1 1-8 0',")
    patch("<h1>Notices</h1>","<h1>Notices</h1>${events360()}")
    patch("Or import a text file<input type=\"file\" accept=\".txt\" onchange=\"importText(this)\"","Import text or a typed PDF<input type=\"file\" accept=\".txt,.pdf\" onchange=\"import360(this)\"")
    patch('Use the credentials printed in the VS Code terminal for port 8773. They reset on restart.', 'First visit? Ask your administrator to activate your account.')
    patch("if(p==='Meetings')loadMeetings()", "if(p==='Overview')banner360();if(p==='Meetings')loadMeetings()")
    patch('<h1>Academic risk</h1>','<h1>Academic risk</h1><section class="panel stack" id="monitor360"></section>')
    patch("if(p==='Risk')loadRisk()", "if(p==='Risk'){monitor360();loadRisk()}")
    patch("if(x.url)find('a').href=x.url","if(x.url)find('a').href=x.url; classroomControls(el,x)")
    patch("async function refresh(p){","async function refresh(p){if(capturing)return toast('Finish your session first.')")
    patch("'Meetings',...(student?", "'Meetings','Records',...(student?")
    patch('Meetings:meetings,','Meetings:meetings,Records:records360,')
    patch("if(p==='Overview')banner360()", "if(p==='Records')loadRecords360();if(p==='Overview')banner360()")
    patch('const paths={',"const paths={Records:'M4 3H20V21H4Z M8 9H16 M8 14H16',")
    patch('</script></body>',(ROOT/'records360.js').read_text(encoding='utf8')+'\n'+(ROOT/'classroom.js').read_text(encoding='utf8')+'\n'+(ROOT/'monitor.js').read_text(encoding='utf8')+'\n'+(ROOT/'twin_ui.js').read_text(encoding='utf8')+'</script></body>')
    base.portal.PAGE=page.replace("Local demo · Fictional college records","Academic portal").replace("dimensions · SQLite","dimensions")
pages()
app.mount('/',base.app)
if __name__=='__main__':
    setup()
    print('StudentTwin360 | http://127.0.0.1:8790')
    uvicorn.run(app,host='127.0.0.1',port=8790)
