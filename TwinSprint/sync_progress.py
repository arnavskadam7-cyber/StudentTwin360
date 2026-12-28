"""Run alongside sync_academics.py from TwinSprint. Fictional demo records only."""
import sqlite3, hashlib, json, time
from pathlib import Path
from getpass import getpass
from contextlib import closing
from sync_academics import params, Halt

ROOT = Path(__file__).resolve().parent
TABLES = {
    'practice360':'id bigint primary key,student text,course text,topic text,score bigint,total bigint,taken text',
    'twin_plan':'id bigint primary key,student text,course text,activity text,due text,minutes bigint,done bigint,remind bigint'
}
def cols(t):
    return ','.join(part.split()[0] for part in TABLES[t].split(','))

def snapshot(db,prefix=''):
    return {t:db.execute(f'SELECT {cols(t)} FROM {prefix}{t} ORDER BY id').fetchall() for t in TABLES}

def local(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        return snapshot(db)

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

def update(db,old,new,state,prefix='portal_academics.',mark='%s'):
    if old==new:return
    if any(old.values()) and (not state.exists() or state.read_text().strip()!=digest(old)):
        raise Halt('Cloud progress differs from the verified copy. Stopped without overwriting it.')
    for t in TABLES:
        previous={r[0]:r for r in old[t]}
        if previous.keys()-{r[0] for r in new[t]}:
            raise Halt('Missing local IDs. No records deleted.')
        names=cols(t).split(',')
        assignments=','.join(f'{n}=excluded.{n}' for n in names[1:])
        args=','.join([mark]*len(names))
        for row in new[t]:
            before=previous.get(row[0])
            if before==row:continue
            if before and (before[1]!=row[1] or t=='practice360'):
                raise Halt('Conflicting student or quiz record. Check local database.')
            db.execute(f'INSERT INTO {prefix}{t} ({cols(t)}) VALUES ({args}) ON CONFLICT(id) DO UPDATE SET {assignments}',row)
    if snapshot(db,prefix)!=new:raise Halt('Verification failed. Rolled back.')

def main():
    import psycopg
    path=ROOT/'portal.db'
    print('Demo only. Copies student IDs, courses, quiz prompts, scores, timestamps and study tasks including dates and reminder flags.')
    print('Source',path)
    print({t:len(v) for t,v in local(path).items()})
    cfg=params(input('Tokyo Session pooler URI (leave password placeholder unchanged): '))
    ref=cfg['user'].split('.')[1]
    print('Check destination project',ref)
    state=ROOT/'private_backups'/('progress-'+ref+'.sha256')
    state.parent.mkdir(exist_ok=True)
    if input('Type START to sync these and future fictional records: ').strip()!='START':return
    cfg['password']=getpass('Database password (hidden): ')
    if not cfg['password']:return
    last=None
    while True:
        data=local(path)
        current=digest(data)
        if current!=last:
            with psycopg.connect(**cfg) as db:
                db.execute("SET LOCAL lock_timeout='5s'")
                for t,ddl in TABLES.items():
                    name='portal_academics.'+t
                    db.execute(f'CREATE TABLE IF NOT EXISTS {name} ({ddl})')
                    db.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
                    db.execute(f'REVOKE ALL ON TABLE {name} FROM public, anon, authenticated')
                    db.execute(f'LOCK TABLE {name} IN SHARE ROW EXCLUSIVE MODE')
                update(db,snapshot(db,'portal_academics.'),data,state)
            tmp=state.with_suffix('.tmp')
            tmp.write_text(current)
            tmp.replace(state)
            last=current
            print('Verified | quizzes',len(data['practice360']),'| plans',len(data['twin_plan']),'| watching every 5 seconds',flush=True)
        time.sleep(5)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('Progress sync stopped.')
    except Halt as exc:raise SystemExit(str(exc))
    except Exception as exc:raise SystemExit(f'Sync stopped ({type(exc).__name__}, SQL state {getattr(exc,"sqlstate",None)}). Check portal.db, network, database credentials and permissions before restarting.')
