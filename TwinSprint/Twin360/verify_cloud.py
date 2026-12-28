"""Compare an existing local submission with the cloud. No writes."""
from pathlib import Path
from getpass import getpass
import sqlite3,sys,psycopg
from contextlib import closing
from sync_academics import params
def check():
    path=Path(__file__).resolve().parent.parent/'portal.db'
    task=int(input('Assignment ID [4]: ') or 4)
    sid=input('Fictional student ID [1001]: ').strip() or '1001'
    sql="""SELECT a.body,a.grade,f.feedback FROM {}answers a LEFT JOIN {}published_feedback f
        ON f.answer_id=a.id WHERE a.student={} AND a.task={}"""
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        local=db.execute(sql.format('','','?','?'),(sid,task)).fetchone()
    if not local:sys.exit('No local submission yet. Submit the demo answer first.')
    cfg=params(input('Tokyo session pooler URI with password placeholder: '))
    with psycopg.connect(**cfg,password=getpass('Database password (hidden): ')) as db:
        db.read_only=True
        remote=db.execute(sql.format('portal_academics.','portal_academics.','%s','%s'),(sid,task)).fetchone()
    if remote!=local:sys.exit('Mismatch. Check the sync terminal. No records changed.')
    print('Submission matches.' if local[1] is None else 'Submission and grade match.')
    print('Feedback matches.' if local[2] else 'No feedback published yet.')
if __name__=='__main__':
    try:check()
    except Exception as e:sys.exit('Check local path, URI and connection. '+type(e).__name__)
