"""PostgreSQL storage for the hosted portal. Never fall back on a connection error."""
import os,re,threading,sqlite3
from contextlib import closing
from pathlib import Path

mode=os.getenv('TWIN_BACKEND','postgres')
if mode not in ('postgres','test-sqlite'): raise RuntimeError('Choose postgres or test-sqlite')
cloud=mode=='postgres'
pool=None
slots=threading.BoundedSemaphore(6)
if cloud:
    import psycopg2
    from psycopg2.pool import ThreadedConnectionPool
    from psycopg2.extras import DictCursor
    from psycopg2.extensions import new_type, register_type
    register_type(new_type((17,), 'RAW_BYTES', lambda v,c: None if v is None else bytes(psycopg2.BINARY(v,c))))
    ref=os.environ['SUPABASE_REF'].strip()
    host=os.environ['POOLER_HOST'].strip()
    if not re.fullmatch('[a-z0-9]{20}',ref) or not re.fullmatch(r'aws-[0-9]+-[a-z0-9-]+\.pooler\.supabase\.com',host):
        raise RuntimeError('Check project reference and session pooler host')
    try:
        pool=ThreadedConnectionPool(1,6,user='twin_app.'+ref,password=os.environ['TWIN_DB_PASSWORD'],
            dbname='postgres',port=5432,host=host,connect_timeout=8,sslmode='require',
            keepalives=1,keepalives_idle=30,keepalives_interval=10,keepalives_count=3)
    except Exception: raise RuntimeError('Cannot connect to Supabase session pooler as twin_app') from None

def translate(q):
    q=q.strip().rstrip(';')
    if q.upper()=='BEGIN IMMEDIATE':return 'SELECT pg_advisory_xact_lock(360410)'
    if q.upper()=='PRAGMA QUERY_ONLY=ON':return 'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'
    if q.upper()=='BEGIN':return 'SELECT 1'
    if q.startswith("select 1 from sqlite_master"):return 'SELECT 1'
    if re.match('insert or ignore ',q,re.I):
        q=re.sub('insert or ignore ','INSERT ',q,flags=re.I)+' ON CONFLICT DO NOTHING'
    if re.match('insert or replace ',q,re.I):
        q=re.sub('insert or replace ','INSERT ',q,flags=re.I)
        if 'v54_study_selection' in q:q+=' ON CONFLICT(account) DO UPDATE SET source_id=excluded.source_id'
        elif 'v54_study_vectors' in q:q+=' ON CONFLICT(doc_id) DO UPDATE SET '+','.join(k+'=excluded.'+k for k in 'model fingerprint passages dimensions matrix checksum created_at'.split())
        else:raise ValueError('Unsupported upsert')
    q=q.replace('group_concat(d.student)',"string_agg(d.student,',')").replace('GROUP BY r.student_id,r.course ORDER','GROUP BY r.student_id,r.course,u.name,s.status,s.updated,s.staff ORDER')
    q=q.replace('avg(100.0*','avg(100.0::float8*')
    if re.match(r'insert into (tasks|sessions360|practice360|twin_events|twin_support)\b',q,re.I):q+=' RETURNING id'
    return q.replace('?','%s')

class Pg:
    def __init__(self):
        if not slots.acquire(timeout=6):raise RuntimeError('Database busy')
        try:
            self.conn=pool.getconn()
            try:self.conn.cursor().execute("SET LOCAL search_path TO pg_catalog,twin_live; SET LOCAL statement_timeout='15s'; SET LOCAL lock_timeout='5s'; SET LOCAL TIME ZONE 'UTC'")
            except Exception:
                pool.putconn(self.conn,close=True)
                self.conn=pool.getconn()
                self.conn.cursor().execute("SET LOCAL search_path TO pg_catalog,twin_live; SET LOCAL statement_timeout='15s'; SET LOCAL lock_timeout='5s'; SET LOCAL TIME ZONE 'UTC'")
        except Exception:
            if getattr(self,'conn',None) and not self.conn.closed:pool.putconn(self.conn,close=True)
            slots.release()
            raise
    def __enter__(self):return self
    def __exit__(self,t,v,b):
        if t:self.conn.rollback()
        else:self.conn.commit()
    def close(self):
        try:pool.putconn(self.conn,close=bool(self.conn.closed))
        finally:slots.release()
    def commit(self):self.conn.commit()
    def executescript(self,q):
        # All production DDL is provisioned in setup.sql, never by the web role.
        if not q.strip().upper().startswith('CREATE TABLE'):raise ValueError('Unexpected script')
    def execute(self,q,args=()):
        if q.strip().upper().startswith('CREATE TABLE'):return
        sql=translate(q)
        c=self.conn.cursor(cursor_factory=DictCursor)
        c.execute(sql,tuple(int(v) if type(v)==bool else v for v in args))
        if sql.endswith(' RETURNING id'):
            self.lastrowid=c.fetchone()[0]
            return self
        return c
    def executemany(self,q,rows):self.conn.cursor().executemany(translate(q),rows)

def connect():
    if cloud:return Pg()
    db=sqlite3.connect(os.environ['TWIN_DB'])
    db.row_factory=sqlite3.Row
    return db
