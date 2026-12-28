"""Manual, one-way backup. Run from TwinSprint. Never deletes or replaces videos."""
import sqlite3, re, hashlib, json, sys, http.client
from pathlib import Path
from getpass import getpass
from contextlib import closing
ROOT = Path(__file__).resolve().parent
BUCKET = 'lecture-recordings'
LIMIT = 50_000_000

def rows(root):
    db = (root/'portal.db').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(db, uri=True)) as con:
        con.row_factory = sqlite3.Row
        return {r['id']:dict(r) for r in con.execute(
            "SELECT id,course,title,starts,video,transcript FROM sessions360 WHERE published=1 AND video<>'' ORDER BY id")}

def request(method,path,data=None):
    headers={'apikey':secret}
    if data is not None:
        headers.update({'Content-Type':'video/webm','x-upsert':'false'})
    conn=http.client.HTTPSConnection(ref+'.supabase.co',timeout=180)
    try:
        conn.request(method,'/storage/v1/'+path,body=data,headers=headers)
        res=conn.getresponse()
        return res.status,res.read(LIMIT+1)
    finally:
        conn.close()

def backup(row,root,call):
    name=row['video']
    if not re.fullmatch('[a-f0-9]{32}[.]webm',name):
        raise ValueError('Unexpected recording name')
    f=root/'course_media'/name
    if f.is_symlink() or not 0<f.stat().st_size<=LIMIT:
        raise ValueError('Use a regular recording between 1 byte and 50 MB')
    data=f.read_bytes()
    if not data.startswith(b'\x1aE\xdf\xa3'):
        raise ValueError('Invalid WebM header')
    code,info=call('GET','bucket/'+BUCKET)
    if code!=200 or json.loads(info).get('public') is not False:
        raise ValueError('Check the project, key and private bucket. HTTP '+str(code))
    path=BUCKET+'/'+name
    code,_=call('POST','object/'+path,data)
    if code not in (200,201,400,409):
        raise ValueError('Upload failed. HTTP '+str(code))
    # Duplicate uploads can return 400 or 409. Only accept an exact match.
    status,copy=call('GET','object/authenticated/'+path)
    if status!=200 or copy!=data:
        raise ValueError(f'Verification failed. Upload HTTP {code}, download HTTP {status}. Check size limits and retry.')
    return path,hashlib.sha256(data).hexdigest()

def main():
    global secret,ref
    items=rows(ROOT)
    for i,r in items.items():
        print(i,r['course'],r['title'],r['starts'],r['video'])
    if not items:
        print('No published recordings found.');return
    choice=input('One published meeting ID to back up (Enter to exit): ').strip()
    if not choice:return
    if not choice.isdecimal() or int(choice) not in items:raise ValueError('Choose a listed ID')
    row=items[int(choice)]
    import psycopg
    uri=input('Tokyo Session pooler URI with [YOUR-DATABASE-PASSWORD] unchanged: ').strip()
    match=re.fullmatch(r'postgres(?:ql)?://postgres\.([a-z0-9]{20}):\[YOUR-(?:DATABASE-)?PASSWORD\]@(aws-[0-9]+-ap-northeast-1\.pooler\.supabase\.com):5432/postgres',uri)
    if not match:raise ValueError('Check the Session pooler template. Do not enter a real password in the URI.')
    ref,host=match.groups()
    print('Destination',ref,BUCKET,'| Video, audio, course, title, time, meeting ID and transcript.')
    if input('Only with permission for cloud storage, type BACKUP: ')!='BACKUP':return
    if not sys.stdin.isatty():raise ValueError('Use an interactive terminal')
    secret=getpass('Supabase sb_secret_ key (hidden): ').strip()
    if not secret.startswith('sb_secret_'):raise ValueError('Use a backend secret key')
    password=getpass('Database password (hidden): ')
    if not password:return
    with psycopg.connect(host=host,port=5432,user='postgres.'+ref,dbname='postgres',
                         password=password,sslmode='require',connect_timeout=15,autocommit=True) as db:
        db.execute('SELECT 1')
        if rows(ROOT).get(row['id'])!=row:raise ValueError('Meeting changed. Restart.')
        path,digest=backup(row,ROOT,request)
        with db.transaction():
            db.execute('CREATE SCHEMA IF NOT EXISTS twin_backup')
            db.execute("""CREATE TABLE IF NOT EXISTS twin_backup.lectures(
                object_path text PRIMARY KEY, meeting_id bigint, course text, title text,
                starts text, transcript text, sha256 text, verified_at timestamptz DEFAULT now())""")
            db.execute('REVOKE ALL ON twin_backup.lectures FROM PUBLIC, anon, authenticated')
            db.execute('ALTER TABLE twin_backup.lectures ENABLE ROW LEVEL SECURITY')
            db.execute("""INSERT INTO twin_backup.lectures
                (object_path,meeting_id,course,title,starts,transcript,sha256)
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(object_path) DO UPDATE SET
                meeting_id=excluded.meeting_id,course=excluded.course,title=excluded.title,
                starts=excluded.starts,transcript=excluded.transcript,sha256=excluded.sha256,verified_at=now()""",
                (path,row['id'],row['course'],row['title'],row['starts'],row['transcript'],digest))
        print('Verified video and saved metadata:',path)

if __name__=='__main__':
    try:main()
    except ValueError as e:sys.exit(str(e))
    except Exception as e:sys.exit('Stopped: '+type(e).__name__+'. Check setup and credentials. A private video may already exist. Retry the same ID.')
