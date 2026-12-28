"""Run beside backup_lectures.py after the first successful manual backup."""
import re, sys, time, hashlib
from getpass import getpass
import backup_lectures as b

def sync(db, row):
    name=row['video']
    if not re.fullmatch('[a-f0-9]{32}[.]webm',name):
        raise ValueError('Unexpected filename')
    f=b.ROOT/'course_media'/name
    if f.is_symlink() or not 0<f.stat().st_size<=b.LIMIT:
        raise ValueError('Invalid file or above 50 MB')
    path=b.BUCKET+'/'+name
    data=f.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    fields=tuple(row[k] for k in ('id','course','title','starts','transcript'))
    old=db.execute('SELECT meeting_id,course,title,starts,transcript,sha256 FROM twin_backup.lectures WHERE object_path=%s',(path,)).fetchone()
    if old and (old[0]!=row['id'] or old[-1]!=digest):
        raise ValueError('Different meeting or checksum at destination')
    if b.rows(b.ROOT).get(row['id'])!=row:
        raise ValueError('Publication changed')
    if old:
        code,info=b.request('GET','bucket/'+b.BUCKET)
        if code!=200 or b.json.loads(info).get('public') is not False:
            raise ValueError('Cannot verify private bucket')
        code,remote=b.request('GET','object/authenticated/'+path)
        if code==200 and remote==data:
            if old[:-1]==fields:return 'Already verified'
        elif code in (400,404):
            b.backup(row,b.ROOT,b.request)
        else:raise ValueError('Remote file verification failed')
    else:
        b.backup(row,b.ROOT,b.request)
    if b.rows(b.ROOT).get(row['id'])!=row or f.read_bytes()!=data:
        raise ValueError('Source changed during transfer')
    result=db.execute("""INSERT INTO twin_backup.lectures
        (object_path,meeting_id,course,title,starts,transcript,sha256)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT(object_path) DO UPDATE SET course=excluded.course,title=excluded.title,
        starts=excluded.starts,transcript=excluded.transcript,verified_at=now()
        WHERE lectures.meeting_id=excluded.meeting_id AND lectures.sha256=excluded.sha256""",
        (path,*fields,digest))
    if result.rowcount!=1:raise ValueError('Metadata conflict')
    return 'Verified and saved'

def main():
    import psycopg
    if not sys.stdin.isatty():sys.exit('Use an interactive terminal')
    for i,r in b.rows(b.ROOT).items():print(i,r['course'],r['title'])
    uri=input('Tokyo Session pooler URI with [YOUR-DATABASE-PASSWORD] unchanged: ').strip()
    m=re.fullmatch(r'postgres(?:ql)?://postgres\.([a-z0-9]{20}):\[YOUR-(?:DATABASE-)?PASSWORD\]@(aws-[0-9]+-ap-northeast-1\.pooler\.supabase\.com):5432/postgres',uri)
    if not m:sys.exit('Check the Session pooler URI template.')
    b.ref,host=m.groups()
    print('Destination:',b.ref,b.BUCKET)
    print('All current and future published recordings, audio, transcripts and meeting details while running. Drafts excluded. Unpublishing keeps cloud copies.')
    if input('Only if authorized for all these backups, type WATCH: ')!='WATCH':return
    b.secret=getpass('Supabase secret key (hidden): ').strip()
    password=getpass('Database password (hidden): ')
    if not b.secret.startswith('sb_secret_') or not password:sys.exit('Missing credentials')
    seen={}
    print('Watching every 15 seconds. Ctrl+C stops.')
    while True:
        try:
            items=b.rows(b.ROOT)
            for i in set(seen)-set(items):del seen[i]
            for i,r in items.items():
                try:
                    if not re.fullmatch('[a-f0-9]{32}[.]webm',r['video']):raise ValueError('Unexpected filename')
                    st=(b.ROOT/'course_media'/r['video']).stat()
                    stamp=(r,st.st_size,st.st_mtime_ns)
                    if seen.get(i)==stamp:continue
                    with psycopg.connect(host=host,port=5432,user='postgres.'+b.ref,dbname='postgres',password=password,sslmode='require',connect_timeout=15,autocommit=True) as db:
                        print(i,sync(db,r),flush=True)
                    seen[i]=stamp
                except Exception as e:
                    print(i,type(e).__name__,str(e) if isinstance(e,ValueError) else '', 'Retry next scan',flush=True)
        except b.sqlite3.Error:print('Local database unavailable. Retrying.')
        time.sleep(15)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('Stopped.')
