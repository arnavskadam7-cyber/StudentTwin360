"""Start from TwinSprint/Twin360 with uvicorn hosted:app --workers 1."""
import os, tempfile, secrets, time, re, hashlib
from pathlib import Path
from contextlib import closing
from collections import deque
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse,HTMLResponse
root=Path(__file__).resolve().parent
temp=tempfile.TemporaryDirectory(prefix='student-demo-')
work=Path(temp.name)
owner=os.environ['OWNER_PASSWORD']
guest=os.environ['STUDENT_PASSWORD']
if min(len(owner),len(guest))<16 or max(len(owner),len(guest))>128 or owner==guest:
    raise RuntimeError('Use two different passwords of 16-128 characters')
key=os.environ.get('GEMINI_API_KEY','').strip()
model=os.environ.get('GEMINI_MODEL','gemini-3.1-flash-lite')
if not re.fullmatch('[a-zA-Z0-9._-]*',key) or not re.fullmatch('[a-zA-Z0-9._-]+',model):
    raise RuntimeError('Check Gemini settings')
cfg=work/'settings'
cfg.write_text(f'GEMINI_API_KEY={key}\nGEMINI_MODEL={model}\n')
os.environ.update(TWIN_ENV_PATH=str(cfg),TWIN_DB=str(work/'portal.db'),TWIN_MEDIA_PATH=str(work/'media'))
from database360 import cloud
if cloud:
    from media360 import check_bucket
    check_bucket()
import twin
with closing(twin.connect()) as c,c:
    for uid,pw in [('1001',guest),('admin',owner),('faculty',owner)]:
        if not c.execute('select digest from twin_users where uid=?',(uid,)).fetchone()[0]:
            twin.setpw(c,uid,pw)
import supervisor
os.environ['TWIN_ENV_PATH']=str(cfg)
if Path(supervisor.dbfile).resolve()!=work/'portal.db':raise RuntimeError('Wrong database')
with closing(twin.connect()) as c,c:
    c.execute('create table if not exists supervisor_login(id INTEGER PRIMARY KEY,salt BLOB,digest BLOB)')
    salt=secrets.token_bytes(16)
    c.execute('insert into supervisor_login values(1,?,?) on conflict(id) do nothing',(salt,twin.derive(owner,salt)))
supervisor.setup()
import asyncio,logging
from contextlib import asynccontextmanager,suppress
async def clean_rooms():
    while True:
        try:await asyncio.to_thread(twin.app.state.sweep)
        except Exception:logging.warning('Attendance cleanup delayed')
        await asyncio.sleep(10)
@asynccontextmanager
async def lifespan(app):
    job=asyncio.create_task(clean_rooms())
    try:yield
    finally:
        job.cancel()
        with suppress(asyncio.CancelledError):await job
app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None,lifespan=lifespan)
limits={}
@app.middleware('http')
async def protect(request:Request,call_next):
    path=request.url.path.rstrip('/')
    if request.method=='POST':
        if request.headers.get('sec-fetch-site')=='cross-site':return JSONResponse({'detail':'Access denied'},403)
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>8000000:
            return JSONResponse({'detail':'Demo upload limit is 8 MB.'},413)
        group='login' if path.endswith('/login') else 'actions'
        now=time.monotonic()
        realtime=path.startswith(('/twin/room/','/twin/part/'))
        if realtime:group='signals'
        window=limits.setdefault(group,deque())
        while window and window[0]<now-60:window.popleft()
        if len(window)>=(700 if realtime else 20 if group=='login' else 120):return JSONResponse({'detail':'Please wait one minute.'},429)
        window.append(now)
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex'})
    return response
@app.get('/health')
def health():
    with closing(twin.connect()) as c:c.execute('select 1 from sessions360 limit 1')
    return {'ok':True,'backend':'postgres' if cloud else 'test-sqlite'}
@app.get('/supervisor/')
def dashboard():
    return HTMLResponse((root/'supervisor.html').read_text(encoding='utf8').replace('fetch(url,',"fetch('/supervisor'+url,"))
app.mount('/supervisor',supervisor.app)
app.mount('/',twin.app)
