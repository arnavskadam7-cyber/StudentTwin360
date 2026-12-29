from contextlib import closing
from fastapi import Request, HTTPException
from pydantic import BaseModel,Field
from database360 import connect
import time

DDL="""
CREATE TABLE IF NOT EXISTS study_history(
 id INTEGER PRIMARY KEY,account TEXT NOT NULL,question TEXT NOT NULL,answer TEXT NOT NULL,saved_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS exam_marks(
 student TEXT, course TEXT, exam TEXT, marks REAL NOT NULL, maximum REAL NOT NULL,
 recorded_by TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(student,course,exam),
 CHECK(maximum>0 AND marks>=0 AND marks<=maximum));
CREATE TABLE IF NOT EXISTS meeting_attendance(
 visit TEXT PRIMARY KEY, meeting_id INTEGER NOT NULL REFERENCES sessions360(id),student TEXT NOT NULL,
 joined_at INTEGER NOT NULL,last_seen INTEGER NOT NULL,left_at INTEGER,reason TEXT);
CREATE INDEX IF NOT EXISTS attendance_student ON meeting_attendance(student,meeting_id);
CREATE TABLE IF NOT EXISTS recording_parts(
 recording TEXT, part INTEGER, meeting_id INTEGER NOT NULL REFERENCES sessions360(id),object_path TEXT NOT NULL,
 bytes INTEGER NOT NULL,sha256 TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(recording,part));
"""
with closing(connect()) as db,db:db.executescript(DDL)
class Exam(BaseModel):
    student:str=Field(pattern='^[0-9]{3,16}$')
    course:str=Field(max_length=50)
    exam:str=Field(min_length=1,max_length=100)
    marks:float=Field(ge=0,le=10000,allow_inf_nan=False)
    maximum:float=Field(gt=0,le=10000,allow_inf_nan=False)

class Exchange(BaseModel):
    question:str=Field(min_length=1,max_length=5000)
    answer:str=Field(min_length=1,max_length=100000)

def install_records(app):
    @app.post('/twin/history')
    def remember(x:Exchange,request:Request):
        with closing(connect()) as db,db:
            db.execute('INSERT INTO study_history(account,question,answer,saved_at) VALUES(?,?,?,?)',
                       (request.state.uid,x.question,x.answer,int(time.time())))
        return {'saved':True}
    @app.get('/twin/history')
    def history(request:Request):
        with closing(connect()) as db:
            return [dict(r) for r in db.execute('SELECT question,answer,saved_at FROM study_history WHERE account=? ORDER BY id DESC LIMIT 20',(request.state.uid,))]
    @app.post('/twin/history/clear')
    def clear(request:Request):
        with closing(connect()) as db,db:
            db.execute('DELETE FROM study_history WHERE account=?',(request.state.uid,))
        return {'ok':True}

    @app.post('/twin/exams')
    def save(x:Exam,request:Request):
        user=request.state.uid
        if user!='faculty':raise HTTPException(403,'Faculty only')
        if not x.exam.strip() or x.marks>x.maximum:raise HTTPException(422,'Check exam and marks')
        with closing(connect()) as db,db:
            if not db.execute('SELECT 1 FROM roster WHERE student_id=? AND course=?',(x.student,x.course)).fetchone():
                raise HTTPException(422,'Student is not enrolled')
            db.execute("""INSERT INTO exam_marks VALUES(?,?,?,?,?,?,?) ON CONFLICT(student,course,exam)
                DO UPDATE SET marks=excluded.marks,maximum=excluded.maximum,recorded_by=excluded.recorded_by,updated=excluded.updated""",
                (x.student,x.course,x.exam.strip(),x.marks,x.maximum,user,int(time.time())))
        return {'saved':True}
    @app.get('/twin/records')
    def records(request:Request):
        user=request.state.uid
        staff=user in ('faculty','admin')
        def read(q):
            return [dict(r) for r in db.execute(q+('' if staff else ' WHERE student=?')+' ORDER BY 1 DESC',() if staff else (user,))]
        with closing(connect()) as db:
            return dict(exams=read('SELECT updated,student,course,exam,marks,maximum FROM exam_marks'),
                visits=read('SELECT joined_at,student,course,title,meeting_id,last_seen,left_at,reason FROM meeting_attendance JOIN sessions360 ON meeting_id=id'))
