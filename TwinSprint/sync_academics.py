"""StudentTwin360 54.5.4. Run in a separate terminal with supabase_snapshot.py.
One-way demo sync, SQLite authoritative. No deletes. Ctrl+C to stop.
"""
from contextlib import closing
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time

from supabase_snapshot import TABLES, ROOT, read_rows, Halt

COLS = {
    'students':'student_id', 'courses':'course',
    'roster':'student_id,course,attendance,kt,submitted,total',
    'tasks':'id,course,title,rubric', 'task_marking':'task,maximum,criteria',
    'answers':'id,task,student,body,suggestion,grade',
    'published_feedback':'answer_id,feedback,published_at'
}

def read(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        return read_rows(db)

def digest(data):
    # PostgreSQL float8 and SQLite integer attendance must compare identically.
    rows = {k:sorted(v) for k,v in data.items()}
    rows['roster'] = [(s,c,None if a is None else float(a),*r)
                      for s,c,a,*r in rows['roster']]
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()

def fetch(cur):
    return {t:cur.execute(f'SELECT {cols} FROM portal_academics.{t}').fetchall()
            for t,cols in COLS.items()}

def changes(old,new):
    plan=[]
    for name,_,_,keys in TABLES:
        n=len(keys.split(','))
        before={r[:n]:r for r in old[name]}
        after={r[:n]:r for r in new[name]}
        if before.keys()-after.keys():
            raise Halt('Local rows missing in '+name+'. Deletions are disabled.')
        for key,row in after.items():
            if before.get(key)==row: continue
            if key in before and name=='answers' and before[key][1:3]!=row[1:3]:
                raise Halt('Submission identity changed. Check the local database.')
            plan.append((name,keys,row))
    return plan

def apply(cur,plan,new):
    for name,keys,row in plan:
        cols=COLS[name]
        args=','.join(['%s']*len(row))
        updates=','.join(f'{c}=excluded.{c}' for c in cols.split(',') if c not in keys.split(','))
        action='UPDATE SET '+updates if updates else 'NOTHING'
        cur.execute(f'INSERT INTO portal_academics.{name} ({cols}) VALUES ({args}) '
                    f'ON CONFLICT ({keys}) DO {action}',row)
    if digest(fetch(cur))!=digest(new):
        raise Halt('Cloud verification failed. The transaction will roll back.')

def params(uri):
    match=re.fullmatch(r'postgres(?:ql)?://postgres\.([a-z0-9]{20}):\[YOUR-(?:DATABASE-)?PASSWORD\]@(aws-[0-9]+-ap-northeast-1\.pooler\.supabase\.com):5432/postgres',uri.strip())
    if not match: raise Halt('Use the Tokyo Session pooler template with the password placeholder.')
    ref,host=match.groups()
    return dict(host=host,port=5432,user='postgres.'+ref,dbname='postgres',
                connect_timeout=8,sslmode='require',application_name='StudentTwin360_sync')

def check_baseline(state,cloud,local):
    if cloud==local: return
    if state.exists():
        if state.read_text().strip()==cloud: return
    else:
        for path in state.parent.glob('portal-*.db'):
            try:
                if digest(read(path))==cloud:return
            except (sqlite3.Error,Halt):continue
    raise Halt('Cloud data differs from the last verified copy. Sync stopped. Keep both databases and backups. Review changes before restarting.')

def sync(con,data,state,path=None):
    local=digest(data)
    with con.transaction(),con.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout='4s'")
        cur.execute("SET LOCAL statement_timeout='20s'")
        cur.execute("SET LOCAL search_path=pg_catalog")
        cur.execute('LOCK TABLE '+','.join('portal_academics.'+t for t in COLS)+' IN SHARE ROW EXCLUSIVE MODE')
        if path and digest(read(path))!=local: return False
        old=fetch(cur)
        check_baseline(state,digest(old),local)
        plan=changes(old,data)
        if plan: apply(cur,plan,data)
    tmp=state.with_suffix('.'+str(os.getpid())+'.tmp')
    tmp.write_text(local)
    tmp.replace(state)
    print(time.strftime('%H:%M:%S'), 'Verified. Rows copied:',len(plan),
          '| Approved grades:',sum(r[-1] is not None for r in data['answers']),flush=True)

    return True

def main():
    import psycopg
    path=Path(os.environ.get('TWIN_DB', ROOT/'portal.db')).resolve(strict=True)
    data=read(path)
    print('Local source:',path)
    print('Demo records only. Includes student IDs, enrolments, tasks, rubrics, answers, suggestions, marks and feedback.')
    cfg=params(input('Session pooler URI with [YOUR-DATABASE-PASSWORD] unchanged: '))
    ref=cfg['user'].split('.')[1]
    print('Check StudentTwin360 project ID:',ref)
    folder=ROOT/'private_backups'
    folder.mkdir(exist_ok=True)
    state=folder/('verified-'+ref+'.sha256')
    cfg['password']=getpass('Database password (hidden): ')
    if not cfg['password']:return
    with psycopg.connect(**cfg,autocommit=True) as con:
        with con.cursor() as cur:
            old=fetch(cur)
        check_baseline(state,digest(old),digest(data))
        print('Pending new or changed rows:',len(changes(old,data)))
    if input('Type START to sync these and future demo changes, or Enter to cancel: ').strip()!='START':return
    print('Checking SQLite every 5 seconds. Keep this terminal open. Ctrl+C stops sync.')
    last=None
    while True:
        try:
            data=read(path)
            current=digest(data)
            if current!=last:
                with psycopg.connect(**cfg,autocommit=True) as con:
                    if not sync(con,data,state,path):continue
                last=current
        except psycopg.OperationalError as exc:
            if (exc.sqlstate or '').startswith('28') or 'password authentication' in str(exc).lower():
                raise Halt('Authentication failed. Check your database password.')
            print('Cloud connection interrupted. Will recheck in 15 seconds.',flush=True)
            last=None
            time.sleep(15)
            continue
        time.sleep(5)

if __name__=='__main__':
    try: main()
    except (KeyboardInterrupt,EOFError):print('Stopped. Restart to check for unsynced changes.')
    except Halt as exc:raise SystemExit(str(exc))
    except Exception as exc:
        raise SystemExit('Sync stopped. Check source, credentials and cloud connection. Error: '+type(exc).__name__+' '+str(getattr(exc,'sqlstate','')))
