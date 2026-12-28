"""StudentTwin360 54.4a. Run in TwinSprint. Without --apply, only check the two databases.
One-time academic snapshot. Does not change the portal's live database or login system.
"""
import sqlite3, argparse, os
from pathlib import Path
from contextlib import closing
from datetime import datetime
ROOT=Path(__file__).resolve().parent
SCHEMA="portal_academics"
# Fixed identifiers only. All values are bound parameters.
TABLES=[
("students","student_id text primary key",
 "SELECT DISTINCT student_id FROM roster ORDER BY student_id","student_id"),
("courses","course text primary key",
 "SELECT DISTINCT course FROM roster ORDER BY course","course"),
("roster","student_id text references students, course text references courses, attendance double precision check(attendance between 0 and 100), kt integer check(kt in (0,1)), submitted integer, total integer, primary key(student_id,course)",
 "SELECT student_id,course,attendance,kt,submitted,total FROM roster ORDER BY student_id,course","student_id,course"),
("tasks","id bigint primary key, course text references courses, title text, rubric text",
 "SELECT id,course,title,rubric FROM tasks ORDER BY id","id"),
("task_marking","task bigint primary key references tasks, maximum integer check(maximum>0), criteria text",
 "SELECT task,maximum,criteria FROM task_marking ORDER BY task","task"),
("answers","id bigint primary key, task bigint references tasks, student text references students, body text, suggestion integer, grade integer, unique(task,student)",
 "SELECT id,task,student,body,suggestion,grade FROM answers ORDER BY id","id"),
("published_feedback","answer_id bigint primary key references answers, feedback text, published_at text",
 "SELECT answer_id,feedback,published_at FROM published_feedback ORDER BY answer_id","answer_id"),
("notices","id bigint primary key,course text references courses,body text,kt integer",
 "SELECT id,course,body,kt FROM notices ORDER BY id","id"),
("practice360","id bigint primary key,student text,course text,topic text,score integer,total integer,taken text",
 "SELECT id,student,course,topic,score,total,taken FROM practice360 ORDER BY id","id"),
("sessions360","id bigint primary key,course text references courses,title text,starts text,url text,video text,transcript text,published integer",
 "SELECT id,course,title,starts,url,video,transcript,published FROM sessions360 ORDER BY id","id")]
class Halt(Exception):pass

def read_rows(db):
    if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise Halt("SQLite integrity check failed.")
    rows={}
    for name,ddl,query,key in TABLES:
        try: rows[name]=db.execute(query).fetchall()
        except sqlite3.Error:raise Halt("Check the portal version and source table for "+name)
    if not rows["students"] or any(not v or not v.strip() for v, in rows["students"]):
        raise Halt("Missing roster or empty student ID.")
    if db.execute("""SELECT 1 FROM answers a JOIN tasks t ON a.task=t.id
        LEFT JOIN roster r ON r.course=t.course AND r.student_id=a.student
        LEFT JOIN task_marking m ON m.task=t.id
        WHERE r.student_id IS NULL OR a.grade<0 OR a.grade>COALESCE(m.maximum,10) LIMIT 1""").fetchone():
        raise Halt("Submission enrolment or grade needs review.")
    return rows

def copy_rows(cur,rows,pg=True):
    for name,ddl,query,key in TABLES:
        cur.execute(f"CREATE TABLE {name} ({ddl})")
        data=rows[name]
        if data:
            args=','.join(['%s' if pg else '?']*len(data[0]))
            cur.executemany(f"INSERT INTO {name} VALUES ({args})",data)
        # Compare every value independently of database collation.
        result=cur.execute(f"SELECT * FROM {name} ORDER BY {key}").fetchall()
        if len(result)!=len(data) or set(result)!=set(data):
            raise Halt("Verification failed for "+name)
    cur.execute("""CREATE VIEW student_results AS
        SELECT a.student AS student_id,t.course,t.id AS assignment_id,t.title,
        a.grade AS approved_mark,COALESCE(m.maximum,10) AS maximum,f.feedback
        FROM answers a JOIN tasks t ON t.id=a.task
        LEFT JOIN task_marking m ON m.task=t.id
        LEFT JOIN published_feedback f ON f.answer_id=a.id""")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",help="Create and verify a new PostgreSQL schema")
    opt=parser.parse_args()
    path=Path(os.environ.get("TWIN_DB",str(ROOT/"portal.db"))).resolve(strict=True)
    print("Read-only source:",path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as src:
        src.execute("BEGIN")
        data=read_rows(src)
        with closing(sqlite3.connect(":memory:")) as test:
            test.execute("PRAGMA foreign_keys=ON")
            copy_rows(test.cursor(),data,False)
        for name,values in data.items():print(f"{name:24} {len(values):6}")
        import psycopg
        from dotenv import dotenv_values
        env=dotenv_values(ROOT.parent/".env")
        cfg={k:env.get("DB_"+v) for k,v in zip(["host","port","dbname","user","password"],["HOST","PORT","NAME","USER","PASSWORD"])}
        if not all(cfg.values()) or cfg["dbname"]!="studenttwin360":
            raise Halt("Check DB_HOST, DB_PORT, DB_NAME, DB_USER and DB_PASSWORD in StudentTwin360/.env.")
        with psycopg.connect(**cfg,connect_timeout=6) as con,con.cursor() as cur:
            if not opt.apply:cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL lock_timeout='5s'")
            cur.execute("SET LOCAL statement_timeout='60s'")
            dbname,risk,exists=cur.execute("""SELECT current_database(),to_regclass('public.student_risk_day28') IS NOT NULL,
               EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=%s)""",(SCHEMA,)).fetchone()
            if dbname!="studenttwin360" or not risk:raise Halt("Expected studenttwin360 and public.student_risk_day28. Check your connection.")
            if exists:
                raise Halt("portal_academics already exists. No existing tables were replaced. Check that schema in pgAdmin.")
            if not opt.apply:
                print("Preview passed. No tables created. Use --apply to import.")
                return
            folder=ROOT/"private_backups"
            folder.mkdir(exist_ok=True)
            (folder/".gitignore").touch(exist_ok=True)
            with (folder/".gitignore").open("a",encoding="utf8") as f:f.write("\n*\n")
            backup=folder/("portal-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".db")
            with closing(sqlite3.connect(backup)) as dest:
                src.backup(dest)
                if read_rows(dest)!=data:raise Halt("Backup verification failed.")
            print("Private SQLite backup:",backup)
            cur.execute("CREATE SCHEMA portal_academics")
            cur.execute("REVOKE ALL ON SCHEMA portal_academics FROM PUBLIC")
            cur.execute("SET LOCAL search_path = portal_academics, pg_temp")
            copy_rows(cur,data)
        print("Import committed and verified. Refresh Schemas > portal_academics in pgAdmin.")
        print("This is a snapshot. New portal activity still goes to SQLite.")

if __name__=="__main__":
    try:main()
    except Halt as e:raise SystemExit(str(e))
    except FileNotFoundError:raise SystemExit("Source missing. Put this file beside portal.db in TwinSprint.")
    except ImportError:raise SystemExit('Install dependencies with python -m pip install "psycopg[binary]" python-dotenv')
    except Exception as e:
        print("Import could not be confirmed:",type(e).__name__,getattr(e,"sqlstate",""))
        raise SystemExit("Check the database connection, permissions and schema. No existing PostgreSQL tables were overwritten.")
